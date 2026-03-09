"""
graph.py
--------
LangGraph StateGraph definition for the Multi-Agent Code Review System.

Nodes:
  1. Rule_Synthesizer   — merges user guidelines + industry best practices
  2. Code_Scout         — identifies additional files needed for context
  3. Primary_Reviewer   — drafts line-by-line review comments
  4. Internal_Critic    — validates / rejects the draft
  5. Aggregation_Agent  — compiles the final Markdown report

Edges:
  START → Rule_Synthesizer → Code_Scout → Primary_Reviewer → Internal_Critic
  Internal_Critic →  (REJECTED & retries left) → Primary_Reviewer   (loop)
  Internal_Critic →  (APPROVED | max retries)  → Aggregation_Agent → END
"""

import json
import logging
from typing import Any, Dict, List, TypedDict

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END

from config import (
    DEFAULT_MODEL,
    DEFAULT_TEMPERATURE,
    MAX_TOKENS,
    MAX_CRITIC_RETRIES,
    load_prompt,
)
from callbacks import AgentLoggingCallback, CumulativeCostTracker
from utils import read_files_by_paths

logger = logging.getLogger("code_review_agent.graph")

# ═══════════════════════════════════════════════════════════════════════════
# 1. Shared State Definition
# ═══════════════════════════════════════════════════════════════════════════

class ReviewState(TypedDict, total=False):
    """Shared mutable state passed through the LangGraph."""

    # --- Inputs (populated before the graph runs) ---
    openai_api_key: str              # User-provided API key
    user_guidelines: str             # Raw custom guideline text
    repo_context: str                # Language / framework summary
    repo_tree: str                   # Directory tree string
    repo_root: str                   # Absolute path to local repo
    code_chunk: str                  # Concatenated source files for review

    # --- Intermediate (populated by agents) ---
    synthesized_rules: str           # Output of Rule Synthesizer
    files_to_fetch: list             # Output of Code Scout
    context_files: str               # Fetched additional file contents
    draft_review: list               # Output of Primary Reviewer (list of dicts)
    critic_status: str               # "APPROVED" or "REJECTED"
    critic_feedback: str             # Critic's explanation when rejected

    # --- Outputs ---
    final_report: str                # Aggregated Markdown report

    # --- Control ---
    iteration_count: int             # Tracks Critic ↔ Reviewer loops
    max_retries: int                 # Hard cap (defaults to MAX_CRITIC_RETRIES)
    cost_tracker: Any                # CumulativeCostTracker instance
    progress_log: list               # List of {"agent": ..., "status": ...} dicts


# ═══════════════════════════════════════════════════════════════════════════
# 2. Helper — create an LLM instance with a logging callback
# ═══════════════════════════════════════════════════════════════════════════

def _make_llm(
    agent_name: str,
    api_key: str,
    model: str = DEFAULT_MODEL,
    temperature: float = DEFAULT_TEMPERATURE,
) -> tuple:
    """
    Return (ChatOpenAI, AgentLoggingCallback) pair for a given agent.
    """
    cb = AgentLoggingCallback(agent_name=agent_name, model=model)
    llm = ChatOpenAI(
        model=model,
        temperature=temperature,
        max_tokens=MAX_TOKENS,
        openai_api_key=api_key,
        callbacks=[cb],
    )
    return llm, cb


# ═══════════════════════════════════════════════════════════════════════════
# 3. Node functions
# ═══════════════════════════════════════════════════════════════════════════

# ---- 3a. Rule Synthesizer ------------------------------------------------

def rule_synthesizer_node(state: ReviewState) -> dict:
    """
    Reads user_guidelines + repo_context → produces synthesized_rules.
    """
    logger.info("▶ Running Rule_Synthesizer …")
    system_prompt = load_prompt("Rule_Synthesizer_Agent.txt")

    user_payload = (
        "<user_guidelines>\n"
        f"{state['user_guidelines']}\n"
        "</user_guidelines>\n\n"
        "<repository_context>\n"
        f"{state['repo_context']}\n"
        "</repository_context>"
    )

    llm, cb = _make_llm("Rule_Synthesizer", state["openai_api_key"])
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_payload),
    ])

    # Attempt to parse JSON; fall back to raw text
    rules_text = response.content.strip()
    try:
        parsed = json.loads(rules_text)
        rules_text = parsed.get("synthesized_rules", rules_text)
    except json.JSONDecodeError:
        pass  # keep raw text

    # Record cost
    tracker: CumulativeCostTracker = state.get("cost_tracker") or CumulativeCostTracker()
    tracker.record(cb)

    progress = list(state.get("progress_log", []))
    progress.append({"agent": "Rule_Synthesizer", "status": "completed"})

    logger.info("✔ Rule_Synthesizer complete.  Rules length: %d chars", len(rules_text))
    return {
        "synthesized_rules": rules_text,
        "cost_tracker": tracker,
        "progress_log": progress,
    }


# ---- 3b. Code Scout ------------------------------------------------------

def code_scout_node(state: ReviewState) -> dict:
    """
    Reads target_diff (code_chunk) + repo_tree → outputs files_to_fetch,
    then reads those files and stores them as context_files.
    """
    logger.info("▶ Running Code_Scout …")
    system_prompt = load_prompt("Code_Scout_Agent.txt")

    user_payload = (
        "<target_diff>\n"
        f"{state['code_chunk'][:30000]}\n"       # trim to avoid blowing context
        "</target_diff>\n\n"
        "<repo_tree>\n"
        f"{state.get('repo_tree', '(not available)')}\n"
        "</repo_tree>"
    )

    llm, cb = _make_llm("Code_Scout", state["openai_api_key"])
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_payload),
    ])

    # Parse the JSON list of files
    files_to_fetch: list = []
    try:
        parsed = json.loads(response.content.strip())
        files_to_fetch = parsed.get("files_to_fetch", [])
    except json.JSONDecodeError:
        logger.warning("Code_Scout did not return valid JSON; continuing with no extra context.")

    # Actually fetch those files from the local repo
    context_str = ""
    repo_root = state.get("repo_root", "")
    if repo_root and files_to_fetch:
        fetched = read_files_by_paths(repo_root, files_to_fetch)
        parts = []
        for fpath, content in fetched.items():
            parts.append(f"=== CONTEXT FILE: {fpath} ===\n{content}\n")
        context_str = "\n".join(parts)

    tracker: CumulativeCostTracker = state.get("cost_tracker") or CumulativeCostTracker()
    tracker.record(cb)

    progress = list(state.get("progress_log", []))
    progress.append({"agent": "Code_Scout", "status": "completed"})

    logger.info("✔ Code_Scout complete.  Files to fetch: %s", files_to_fetch)
    return {
        "files_to_fetch": files_to_fetch,
        "context_files": context_str,
        "cost_tracker": tracker,
        "progress_log": progress,
    }


# ---- 3c. Primary Reviewer ------------------------------------------------

def primary_reviewer_node(state: ReviewState) -> dict:
    """
    Reads synthesized_rules + code_chunk + context_files → draft_review.
    If this is a re-run after critic rejection, includes critic_feedback.
    """
    iteration = state.get("iteration_count", 0) + 1
    logger.info("▶ Running Primary_Reviewer (iteration %d) …", iteration)

    system_prompt = load_prompt("Primary_Reviewer_Agent.txt")

    # Build user message
    sections = [
        "<synthesized_rules>\n" + state.get("synthesized_rules", "") + "\n</synthesized_rules>",
        "<code_chunk>\n" + state.get("code_chunk", "") + "\n</code_chunk>",
    ]
    if state.get("context_files"):
        sections.append(
            "<context_files>\n" + state["context_files"] + "\n</context_files>"
        )
    # If the critic rejected, append feedback so the reviewer can improve
    if state.get("critic_status") == "REJECTED" and state.get("critic_feedback"):
        sections.append(
            "<critic_feedback>\n"
            "The Internal Critic rejected your previous draft. "
            "Please revise your review based on the following feedback:\n"
            f"{state['critic_feedback']}\n"
            "</critic_feedback>"
        )

    user_payload = "\n\n".join(sections)

    llm, cb = _make_llm("Primary_Reviewer", state["openai_api_key"])
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_payload),
    ])

    # Parse draft_review JSON
    draft: list = []
    raw = response.content.strip()
    try:
        parsed = json.loads(raw)
        draft = parsed.get("draft_review", [])
    except json.JSONDecodeError:
        # If the model wrapped it in markdown code fences, strip them
        cleaned = raw.strip("`").strip()
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
        try:
            parsed = json.loads(cleaned)
            draft = parsed.get("draft_review", [])
        except json.JSONDecodeError:
            logger.warning("Primary_Reviewer did not return valid JSON.  Storing raw text.")
            draft = [{"line_number": "general", "rule_violated": "N/A", "comment": raw}]

    tracker: CumulativeCostTracker = state.get("cost_tracker") or CumulativeCostTracker()
    tracker.record(cb)

    progress = list(state.get("progress_log", []))
    progress.append({
        "agent": "Primary_Reviewer",
        "status": "completed",
        "iteration": iteration,
    })

    logger.info("✔ Primary_Reviewer complete.  %d review items drafted.", len(draft))
    return {
        "draft_review": draft,
        "iteration_count": iteration,
        "cost_tracker": tracker,
        "progress_log": progress,
    }


# ---- 3d. Internal Critic -------------------------------------------------

def internal_critic_node(state: ReviewState) -> dict:
    """
    Reads code_chunk + synthesized_rules + draft_review →
    critic_status (APPROVED / REJECTED) + critic_feedback.
    """
    iteration = state.get("iteration_count", 0)
    logger.info("▶ Running Internal_Critic (after reviewer iteration %d) …", iteration)

    system_prompt = load_prompt("Internal_Critic_Agent.txt")

    user_payload = (
        "<code_chunk>\n" + state.get("code_chunk", "") + "\n</code_chunk>\n\n"
        "<synthesized_rules>\n" + state.get("synthesized_rules", "") + "\n</synthesized_rules>\n\n"
        "<draft_review>\n" + json.dumps(state.get("draft_review", []), indent=2) + "\n</draft_review>"
    )

    llm, cb = _make_llm("Internal_Critic", state["openai_api_key"])
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_payload),
    ])

    # Parse critic output
    status = "APPROVED"
    feedback = ""
    raw = response.content.strip()
    try:
        parsed = json.loads(raw)
        status = parsed.get("status", "APPROVED").upper()
        feedback = parsed.get("critic_feedback", "")
    except json.JSONDecodeError:
        cleaned = raw.strip("`").strip()
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
        try:
            parsed = json.loads(cleaned)
            status = parsed.get("status", "APPROVED").upper()
            feedback = parsed.get("critic_feedback", "")
        except json.JSONDecodeError:
            logger.warning("Internal_Critic did not return valid JSON.  Defaulting to APPROVED.")

    tracker: CumulativeCostTracker = state.get("cost_tracker") or CumulativeCostTracker()
    tracker.record(cb)

    progress = list(state.get("progress_log", []))
    progress.append({
        "agent": "Internal_Critic",
        "status": "completed",
        "verdict": status,
        "iteration": iteration,
    })

    logger.info("✔ Internal_Critic complete.  Verdict: %s", status)
    return {
        "critic_status": status,
        "critic_feedback": feedback,
        "cost_tracker": tracker,
        "progress_log": progress,
    }


# ---- 3e. Aggregation Agent -----------------------------------------------

def aggregation_agent_node(state: ReviewState) -> dict:
    """
    Reads the approved draft_review → outputs a polished Markdown final_report.
    """
    logger.info("▶ Running Aggregation_Agent …")
    system_prompt = load_prompt("Aggregation_Agent.txt")

    user_payload = (
        "<approved_reviews>\n"
        + json.dumps(state.get("draft_review", []), indent=2)
        + "\n</approved_reviews>"
    )

    llm, cb = _make_llm("Aggregation_Agent", state["openai_api_key"])
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_payload),
    ])

    report = response.content.strip()

    tracker: CumulativeCostTracker = state.get("cost_tracker") or CumulativeCostTracker()
    tracker.record(cb)

    progress = list(state.get("progress_log", []))
    progress.append({"agent": "Aggregation_Agent", "status": "completed"})

    # Print cumulative cost summary
    logger.info(tracker.summary())
    logger.info("✔ Aggregation_Agent complete.  Final report length: %d chars", len(report))

    return {
        "final_report": report,
        "cost_tracker": tracker,
        "progress_log": progress,
    }


# ═══════════════════════════════════════════════════════════════════════════
# 4. Conditional routing function
# ═══════════════════════════════════════════════════════════════════════════

def critic_routing(state: ReviewState) -> str:
    """
    Determines next node after Internal_Critic:
      - REJECTED + retries remaining → loop back to Primary_Reviewer
      - APPROVED or max retries hit  → proceed to Aggregation_Agent
    """
    max_retries = state.get("max_retries", MAX_CRITIC_RETRIES)
    iteration = state.get("iteration_count", 0)
    status = state.get("critic_status", "APPROVED")

    if status == "REJECTED" and iteration < max_retries:
        logger.info(
            "🔄 Critic REJECTED draft (iteration %d/%d) — routing back to Primary_Reviewer.",
            iteration,
            max_retries,
        )
        return "Primary_Reviewer"
    else:
        if status == "REJECTED":
            logger.warning(
                "⚠ Critic still REJECTED but max retries (%d) reached — moving to Aggregation.",
                max_retries,
            )
        else:
            logger.info("✅ Critic APPROVED the draft — proceeding to Aggregation_Agent.")
        return "Aggregation_Agent"


# ═══════════════════════════════════════════════════════════════════════════
# 5. Build the compiled LangGraph
# ═══════════════════════════════════════════════════════════════════════════

def build_review_graph() -> Any:
    """
    Construct and compile the LangGraph StateGraph.

    Returns
    -------
    CompiledGraph
        Ready to be invoked with `.invoke(state)` or `.stream(state)`.
    """
    graph = StateGraph(ReviewState)

    # Register nodes
    graph.add_node("Rule_Synthesizer", rule_synthesizer_node)
    graph.add_node("Code_Scout", code_scout_node)
    graph.add_node("Primary_Reviewer", primary_reviewer_node)
    graph.add_node("Internal_Critic", internal_critic_node)
    graph.add_node("Aggregation_Agent", aggregation_agent_node)

    # Linear edges
    graph.set_entry_point("Rule_Synthesizer")
    graph.add_edge("Rule_Synthesizer", "Code_Scout")
    graph.add_edge("Code_Scout", "Primary_Reviewer")
    graph.add_edge("Primary_Reviewer", "Internal_Critic")

    # Conditional edge from Internal_Critic
    graph.add_conditional_edges(
        "Internal_Critic",
        critic_routing,
        {
            "Primary_Reviewer": "Primary_Reviewer",
            "Aggregation_Agent": "Aggregation_Agent",
        },
    )

    # Terminal edge
    graph.add_edge("Aggregation_Agent", END)

    compiled = graph.compile()
    logger.info("LangGraph compiled successfully.")
    return compiled


# ═══════════════════════════════════════════════════════════════════════════
# 6. Convenience runner (used by FastAPI)
# ═══════════════════════════════════════════════════════════════════════════

def run_review(initial_state: ReviewState):
    """
    Generator that streams node-completion events from the graph.

    Yields dicts like:
        {"node": "Rule_Synthesizer", "state_update": {...}}
    """
    graph = build_review_graph()

    # Ensure defaults
    initial_state.setdefault("iteration_count", 0)
    initial_state.setdefault("max_retries", MAX_CRITIC_RETRIES)
    initial_state.setdefault("progress_log", [])
    initial_state.setdefault("cost_tracker", CumulativeCostTracker())

    # Use LangGraph's stream to yield after each node execution
    for event in graph.stream(initial_state, stream_mode="updates"):
        # event is a dict {node_name: state_update}
        for node_name, state_update in event.items():
            logger.info("📨 Node [%s] yielded state update.", node_name)
            yield {"node": node_name, "state_update": state_update}
