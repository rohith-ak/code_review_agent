"""
main.py
-------
FastAPI backend for the Multi-Agent Code Review System.

Endpoints:
  POST /api/review          — kick off a full review (streaming SSE)
  POST /api/review/sync     — kick off a full review (blocking JSON)
  GET  /health              — health-check

Run with:
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from config import API_HOST, API_PORT, MAX_CRITIC_RETRIES
from callbacks import CumulativeCostTracker
from graph import ReviewState, run_review
from utils import (
    generate_repo_tree,
    collect_code_files,
    build_code_chunk,
    detect_languages_and_frameworks,
    load_guidelines_text,
)

# ---------------------------------------------------------------------------
# Logging configuration — verbose terminal output
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-35s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("code_review_agent.api")

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Multi-Agent Code Review System",
    description="Automated code review powered by LangGraph + GPT-4o",
    version="1.0.0",
)

# Allow Streamlit (typically on :8501) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ReviewRequest(BaseModel):
    """Payload accepted by /api/review."""

    openai_api_key: str = Field(..., description="OpenAI API key")

    # --- Option A: provide a local folder path ---
    repo_path: Optional[str] = Field(
        None,
        description="Absolute path to a local repository folder to review.",
    )

    # --- Option B: paste code directly ---
    code_text: Optional[str] = Field(
        None,
        description="Raw code text to review (if not providing a repo path).",
    )

    # --- Guidelines ---
    guidelines_text: Optional[str] = Field(
        None,
        description="Custom review guidelines as plain text.",
    )

    max_retries: int = Field(
        MAX_CRITIC_RETRIES,
        description="Max Critic ↔ Reviewer iterations.",
    )


class ReviewResult(BaseModel):
    """Final payload returned by the sync endpoint."""

    final_report: str
    draft_review: list
    critic_status: str
    iteration_count: int
    progress_log: list
    cost_summary: dict


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_initial_state(req: ReviewRequest) -> ReviewState:
    """
    Transform the incoming API request into the ReviewState dict
    that the LangGraph expects.
    """
    # Determine code chunk and repo context
    code_chunk = ""
    repo_context = ""
    repo_tree = ""
    repo_root = ""

    if req.repo_path:
        rp = Path(req.repo_path).resolve()
        if not rp.is_dir():
            raise HTTPException(
                status_code=400,
                detail=f"Provided repo_path is not a valid directory: {req.repo_path}",
            )
        logger.info("Scanning local repository: %s", rp)

        repo_root = str(rp)
        repo_tree = generate_repo_tree(repo_root)
        repo_context = detect_languages_and_frameworks(repo_root)

        files = collect_code_files(repo_root)
        code_chunk = build_code_chunk(files)

        logger.info(
            "Collected %d files (%d chars) from %s",
            len(files),
            len(code_chunk),
            repo_root,
        )
    elif req.code_text:
        code_chunk = req.code_text
        repo_context = "(Repository context not available — raw code provided.)"
    else:
        raise HTTPException(
            status_code=400,
            detail="You must provide either 'repo_path' or 'code_text'.",
        )

    guidelines = load_guidelines_text(text=req.guidelines_text)

    state: ReviewState = {
        "openai_api_key": req.openai_api_key,
        "user_guidelines": guidelines,
        "repo_context": repo_context,
        "repo_tree": repo_tree,
        "repo_root": repo_root,
        "code_chunk": code_chunk,
        "synthesized_rules": "",
        "files_to_fetch": [],
        "context_files": "",
        "draft_review": [],
        "critic_status": "",
        "critic_feedback": "",
        "final_report": "",
        "iteration_count": 0,
        "max_retries": req.max_retries,
        "progress_log": [],
        "cost_tracker": CumulativeCostTracker(),
    }
    return state


# ---------------------------------------------------------------------------
# Streaming SSE endpoint
# ---------------------------------------------------------------------------

@app.post("/api/review")
async def review_streaming(req: ReviewRequest):
    """
    Execute the full LangGraph review pipeline and stream node-completion
    events back as Server-Sent Events (SSE).

    Each event is a JSON line:
        {"node": "Rule_Synthesizer", "status": "completed", ...}
    """
    state = _build_initial_state(req)

    def event_generator():
        final_state = {}
        for event in run_review(state):
            node = event["node"]
            update = event["state_update"]

            # Accumulate into final_state for the last yield
            final_state.update(update)

            # Build a slim progress event (avoid sending huge payloads mid-stream)
            progress_event = {
                "node": node,
                "status": "completed",
                "iteration_count": update.get("iteration_count", final_state.get("iteration_count", 0)),
                "critic_status": update.get("critic_status", ""),
                "critic_feedback": update.get("critic_feedback", ""),
            }

            # If this is the Aggregation_Agent, include the full report
            if node == "Aggregation_Agent":
                progress_event["final_report"] = update.get("final_report", "")
                progress_event["draft_review"] = final_state.get("draft_review", [])

                # Cost summary
                tracker = final_state.get("cost_tracker")
                if tracker and isinstance(tracker, CumulativeCostTracker):
                    progress_event["cost_summary"] = {
                        "total_prompt_tokens": tracker.total_prompt_tokens,
                        "total_completion_tokens": tracker.total_completion_tokens,
                        "total_cost_usd": round(tracker.total_cost, 6),
                        "per_agent": tracker.per_agent,
                    }

            yield f"data: {json.dumps(progress_event)}\n\n"

        # Final "done" sentinel
        yield "data: {\"node\": \"__DONE__\", \"status\": \"stream_complete\"}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Synchronous (blocking) endpoint — simpler for testing
# ---------------------------------------------------------------------------

@app.post("/api/review/sync", response_model=ReviewResult)
async def review_sync(req: ReviewRequest):
    """
    Execute the full review pipeline and return the complete result as JSON.
    Useful for quick testing; the streaming endpoint is preferred for the UI.
    """
    state = _build_initial_state(req)

    final_state: dict = {}
    for event in run_review(state):
        final_state.update(event["state_update"])

    tracker = final_state.get("cost_tracker")
    cost_dict = {}
    if tracker and isinstance(tracker, CumulativeCostTracker):
        cost_dict = {
            "total_prompt_tokens": tracker.total_prompt_tokens,
            "total_completion_tokens": tracker.total_completion_tokens,
            "total_cost_usd": round(tracker.total_cost, 6),
            "per_agent": tracker.per_agent,
        }

    return ReviewResult(
        final_report=final_state.get("final_report", ""),
        draft_review=final_state.get("draft_review", []),
        critic_status=final_state.get("critic_status", ""),
        iteration_count=final_state.get("iteration_count", 0),
        progress_log=final_state.get("progress_log", []),
        cost_summary=cost_dict,
    )


# ---------------------------------------------------------------------------
# Health-check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "code-review-agent"}


# ---------------------------------------------------------------------------
# Entry-point for `python main.py`
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    logger.info("Starting FastAPI server on %s:%s …", API_HOST, API_PORT)
    uvicorn.run(
        "main:app",
        host=API_HOST,
        port=API_PORT,
        reload=True,
        log_level="info",
    )
