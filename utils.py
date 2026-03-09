"""
utils.py
--------
Utility functions for the Multi-Agent Code Review System.
Handles local repository scanning, file reading, tree generation,
and code-chunking logic.
"""

import os
import logging
from pathlib import Path
from typing import List, Dict, Optional

from config import (
    SUPPORTED_EXTENSIONS,
    IGNORED_DIRS,
    MAX_FILE_SIZE_KB,
)

logger = logging.getLogger("code_review_agent.utils")

# ---------------------------------------------------------------------------
# 1. Repository tree generation
# ---------------------------------------------------------------------------

def generate_repo_tree(root_path: str, max_depth: int = 4) -> str:
    """
    Walk the local repository at *root_path* and return a human-readable
    directory-tree string (like the `tree` command).

    Parameters
    ----------
    root_path : str
        Absolute or relative path to the repository root.
    max_depth : int
        Maximum directory depth to traverse (avoids huge trees).

    Returns
    -------
    str
        A textual representation of the repo tree.
    """
    root = Path(root_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Provided path is not a directory: {root}")

    lines: List[str] = [root.name + "/"]
    _walk_tree(root, "", lines, current_depth=0, max_depth=max_depth)
    return "\n".join(lines)


def _walk_tree(
    directory: Path,
    prefix: str,
    lines: List[str],
    current_depth: int,
    max_depth: int,
) -> None:
    """Recursive helper for generate_repo_tree."""
    if current_depth >= max_depth:
        return

    entries = sorted(directory.iterdir(), key=lambda e: (e.is_file(), e.name.lower()))
    # Filter out ignored directories
    entries = [
        e for e in entries
        if not (e.is_dir() and e.name in IGNORED_DIRS)
    ]

    for idx, entry in enumerate(entries):
        connector = "├── " if idx < len(entries) - 1 else "└── "
        if entry.is_dir():
            lines.append(f"{prefix}{connector}{entry.name}/")
            extension = "│   " if idx < len(entries) - 1 else "    "
            _walk_tree(entry, prefix + extension, lines, current_depth + 1, max_depth)
        else:
            lines.append(f"{prefix}{connector}{entry.name}")


# ---------------------------------------------------------------------------
# 2. Collect code files from a local repo
# ---------------------------------------------------------------------------

def collect_code_files(root_path: str) -> List[Dict[str, str]]:
    """
    Recursively collect all source-code files from *root_path* that match
    SUPPORTED_EXTENSIONS and are under MAX_FILE_SIZE_KB.

    Returns a list of dicts:
        [{"path": "relative/path/to/file.py", "content": "..."}]
    """
    root = Path(root_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Provided path is not a directory: {root}")

    results: List[Dict[str, str]] = []

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune ignored directories in-place so os.walk skips them
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]

        for fname in filenames:
            fpath = Path(dirpath) / fname
            # Check extension
            if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            # Check size
            try:
                size_kb = fpath.stat().st_size / 1024
            except OSError:
                continue
            if size_kb > MAX_FILE_SIZE_KB:
                logger.debug("Skipping large file (%d KB): %s", int(size_kb), fpath)
                continue
            # Read content
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except Exception as exc:
                logger.warning("Could not read %s: %s", fpath, exc)
                continue

            rel = fpath.relative_to(root).as_posix()
            results.append({"path": rel, "content": content})

    return results


# ---------------------------------------------------------------------------
# 3. Build a single code-chunk string from collected files
# ---------------------------------------------------------------------------

def build_code_chunk(files: List[Dict[str, str]], max_chars: int = 120_000) -> str:
    """
    Concatenate collected files into a single labelled code-chunk string
    that can be fed to the LLM.  Truncates if the total exceeds *max_chars*
    to stay within context limits.

    Format per file:
        === FILE: relative/path/to/file.py ===
        <content>

    """
    parts: List[str] = []
    running = 0

    for f in files:
        header = f"=== FILE: {f['path']} ===\n"
        block = header + f["content"] + "\n\n"
        if running + len(block) > max_chars:
            parts.append(
                f"\n... [TRUNCATED — {len(files) - len(parts)} remaining files omitted "
                f"to fit context window] ...\n"
            )
            break
        parts.append(block)
        running += len(block)

    return "".join(parts)


# ---------------------------------------------------------------------------
# 4. Read specific files by path (used by Code Scout for context fetching)
# ---------------------------------------------------------------------------

def read_files_by_paths(
    root_path: str, file_paths: List[str]
) -> Dict[str, str]:
    """
    Given a repo root and a list of relative file paths, read and return
    their contents as a dict of {path: content}.
    """
    root = Path(root_path).resolve()
    result: Dict[str, str] = {}

    for rel in file_paths:
        fpath = root / rel
        if not fpath.exists():
            result[rel] = f"[FILE NOT FOUND: {rel}]"
            continue
        try:
            result[rel] = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            result[rel] = f"[ERROR READING FILE: {exc}]"

    return result


# ---------------------------------------------------------------------------
# 5. Detect languages and frameworks (lightweight heuristic)
# ---------------------------------------------------------------------------

_LANG_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "React (JSX)",
    ".tsx": "React (TSX)",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".cpp": "C++",
    ".c": "C",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".sh": "Shell/Bash",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".vue": "Vue.js",
    ".svelte": "Svelte",
    ".tf": "Terraform",
    ".proto": "Protobuf",
    ".graphql": "GraphQL",
}

_FRAMEWORK_INDICATORS = {
    "requirements.txt": "Python (pip)",
    "setup.py": "Python (setuptools)",
    "pyproject.toml": "Python (modern packaging)",
    "Pipfile": "Python (Pipenv)",
    "package.json": "Node.js / JavaScript",
    "tsconfig.json": "TypeScript",
    "Cargo.toml": "Rust (Cargo)",
    "go.mod": "Go Modules",
    "pom.xml": "Java (Maven)",
    "build.gradle": "Java/Kotlin (Gradle)",
    "Gemfile": "Ruby (Bundler)",
    "composer.json": "PHP (Composer)",
    "Dockerfile": "Docker",
    "docker-compose.yml": "Docker Compose",
    "terraform.tf": "Terraform",
    ".github/workflows": "GitHub Actions",
}


def detect_languages_and_frameworks(root_path: str) -> str:
    """
    Quickly scan the repo to produce a short summary of languages and
    frameworks detected.  Returns a human-readable string.
    """
    root = Path(root_path).resolve()
    lang_counts: Dict[str, int] = {}
    frameworks_found: List[str] = []

    # Check for framework indicator files at root level
    for indicator, framework in _FRAMEWORK_INDICATORS.items():
        if (root / indicator).exists():
            frameworks_found.append(framework)

    # Walk and count language extensions
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for fname in filenames:
            ext = Path(fname).suffix.lower()
            lang = _LANG_MAP.get(ext)
            if lang:
                lang_counts[lang] = lang_counts.get(lang, 0) + 1

    # Sort by file count descending
    sorted_langs = sorted(lang_counts.items(), key=lambda x: -x[1])

    lines = ["**Detected Languages:**"]
    for lang, count in sorted_langs[:10]:
        lines.append(f"  - {lang}: {count} file(s)")

    if frameworks_found:
        lines.append("\n**Detected Frameworks / Build Systems:**")
        for fw in frameworks_found:
            lines.append(f"  - {fw}")

    return "\n".join(lines) if sorted_langs else "No recognized source files found."


# ---------------------------------------------------------------------------
# 6. Load guidelines from uploaded text or a local file path
# ---------------------------------------------------------------------------

def load_guidelines_text(text: Optional[str] = None, file_path: Optional[str] = None) -> str:
    """
    Return guideline text.  Accepts either raw text or a file path.
    If both are provided, raw text wins.
    """
    if text and text.strip():
        return text.strip()
    if file_path:
        p = Path(file_path)
        if p.exists():
            return p.read_text(encoding="utf-8").strip()
    return "(No custom guidelines provided.)"
