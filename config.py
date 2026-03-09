"""
config.py
---------
Central configuration for the Multi-Agent Code Review System.
Holds constants, model settings, and file-path helpers.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = BASE_DIR / "prompts"

# ---------------------------------------------------------------------------
# LLM defaults
# ---------------------------------------------------------------------------
DEFAULT_MODEL = "gpt-4o"           # OpenAI model used by every agent
DEFAULT_TEMPERATURE = 0.2          # Low temperature for deterministic reviews
MAX_TOKENS = 4096                  # Max completion tokens per agent call

# ---------------------------------------------------------------------------
# Workflow constants
# ---------------------------------------------------------------------------
MAX_CRITIC_RETRIES = 3             # Hard cap on Critic ↔ Reviewer loop

# ---------------------------------------------------------------------------
# File-scanning limits (to avoid blowing context windows)
# ---------------------------------------------------------------------------
MAX_FILE_SIZE_KB = 200             # Skip files larger than this
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".cpp", ".c", ".h", ".hpp", ".cs", ".rb", ".php", ".swift",
    ".kt", ".kts", ".scala", ".sh", ".bash", ".yml", ".yaml",
    ".json", ".toml", ".cfg", ".ini", ".sql", ".html", ".css",
    ".scss", ".less", ".vue", ".svelte", ".tf", ".hcl",
    ".dockerfile", ".md", ".txt", ".xml", ".proto", ".graphql",
}

# Directories universally skipped when scanning local repos
IGNORED_DIRS = {
    "__pycache__", ".git", ".svn", ".hg", "node_modules", ".venv",
    "venv", "env", ".env", ".tox", ".mypy_cache", ".pytest_cache",
    "dist", "build", ".next", ".nuxt", "target", "bin", "obj",
    ".idea", ".vscode", ".DS_Store", "coverage", "htmlcov",
    ".terraform", ".serverless",
}

# ---------------------------------------------------------------------------
# FastAPI settings
# ---------------------------------------------------------------------------
API_HOST = "0.0.0.0"
API_PORT = 8000

# ---------------------------------------------------------------------------
# Helper: load a prompt template from the prompts/ directory
# ---------------------------------------------------------------------------
def load_prompt(filename: str) -> str:
    """Read and return the full text of a prompt file."""
    path = PROMPTS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8")
