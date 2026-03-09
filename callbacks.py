"""
callbacks.py
------------
Custom LangChain callback handlers for detailed terminal logging.
Tracks token usage, cost, latency, and payload flow between agents.
"""

import time
import logging
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

logger = logging.getLogger("code_review_agent.callbacks")

# ---------------------------------------------------------------------------
# Pricing per 1 K tokens (GPT-4o as of 2025 — update if pricing changes)
# ---------------------------------------------------------------------------
MODEL_PRICING = {
    "gpt-4o": {"prompt": 0.0025, "completion": 0.0100},          # $2.50 / $10.00 per 1M
    "gpt-4o-mini": {"prompt": 0.00015, "completion": 0.0006},
}


class AgentLoggingCallback(BaseCallbackHandler):
    """
    A LangChain callback handler that logs:
      - The agent/node name currently executing
      - Prompt & completion token counts
      - Estimated cost per call
      - Wall-clock latency per LLM invocation
      - The first N characters of prompt and response for debugging
    """

    def __init__(self, agent_name: str = "unknown", model: str = "gpt-4o"):
        super().__init__()
        self.agent_name = agent_name
        self.model = model
        self._start_time: Optional[float] = None
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.cost = 0.0

    # ----- LLM start -----
    def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        self._start_time = time.time()
        prompt_preview = prompts[0][:300] if prompts else "(empty)"
        logger.info(
            "\n╔══════════════════════════════════════════════════════════╗\n"
            "║  🚀  AGENT [%s] — LLM Call Started\n"
            "╠══════════════════════════════════════════════════════════╣\n"
            "║  Prompt preview:\n%s\n"
            "╚══════════════════════════════════════════════════════════╝",
            self.agent_name,
            prompt_preview,
        )

    # ----- Chat model start (ChatOpenAI uses this path) -----
    def on_chat_model_start(
        self,
        serialized: Dict[str, Any],
        messages: List[List[Any]],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        self._start_time = time.time()
        # Preview: take the last message content (usually the user/human message)
        try:
            last_msg = messages[0][-1]
            content = getattr(last_msg, "content", str(last_msg))
            preview = content[:400]
        except Exception:
            preview = "(unable to preview)"

        logger.info(
            "\n╔══════════════════════════════════════════════════════════╗\n"
            "║  🚀  AGENT [%s] — Chat Model Call Started\n"
            "╠══════════════════════════════════════════════════════════╣\n"
            "║  Last message preview:\n%s\n"
            "╚══════════════════════════════════════════════════════════╝",
            self.agent_name,
            preview,
        )

    # ----- LLM end -----
    def on_llm_end(
        self,
        response: Any,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        elapsed = time.time() - self._start_time if self._start_time else 0.0

        # Extract token usage from the response
        token_usage = {}
        if hasattr(response, "llm_output") and response.llm_output:
            token_usage = response.llm_output.get("token_usage", {})
        self.prompt_tokens = token_usage.get("prompt_tokens", 0)
        self.completion_tokens = token_usage.get("completion_tokens", 0)
        self.total_tokens = token_usage.get("total_tokens", 0)

        # Estimate cost
        pricing = MODEL_PRICING.get(self.model, MODEL_PRICING["gpt-4o"])
        self.cost = (
            (self.prompt_tokens / 1000) * pricing["prompt"]
            + (self.completion_tokens / 1000) * pricing["completion"]
        )

        # Preview response
        try:
            gen = response.generations[0][0]
            resp_preview = gen.text[:500] if hasattr(gen, "text") else str(gen)[:500]
        except Exception:
            resp_preview = "(unable to preview)"

        logger.info(
            "\n╔══════════════════════════════════════════════════════════╗\n"
            "║  ✅  AGENT [%s] — LLM Call Completed\n"
            "╠══════════════════════════════════════════════════════════╣\n"
            "║  ⏱  Latency       : %.2f s\n"
            "║  📊 Prompt tokens : %d\n"
            "║  📊 Completion    : %d\n"
            "║  📊 Total tokens  : %d\n"
            "║  💰 Estimated cost: $%.6f\n"
            "╠══════════════════════════════════════════════════════════╣\n"
            "║  Response preview:\n%s\n"
            "╚══════════════════════════════════════════════════════════╝",
            self.agent_name,
            elapsed,
            self.prompt_tokens,
            self.completion_tokens,
            self.total_tokens,
            self.cost,
            resp_preview,
        )

    # ----- LLM error -----
    def on_llm_error(
        self,
        error: Union[Exception, KeyboardInterrupt],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        logger.error(
            "\n❌  AGENT [%s] — LLM Error: %s",
            self.agent_name,
            error,
        )


class CumulativeCostTracker:
    """
    Aggregates cost across all agent invocations for a single review run.
    Thread-safe enough for sequential LangGraph execution.
    """

    def __init__(self):
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_cost = 0.0
        self.per_agent: Dict[str, Dict[str, Any]] = {}

    def record(self, callback: AgentLoggingCallback) -> None:
        """Record stats from a completed callback."""
        self.total_prompt_tokens += callback.prompt_tokens
        self.total_completion_tokens += callback.completion_tokens
        self.total_cost += callback.cost
        self.per_agent[callback.agent_name] = {
            "prompt_tokens": callback.prompt_tokens,
            "completion_tokens": callback.completion_tokens,
            "cost": callback.cost,
        }

    def summary(self) -> str:
        lines = [
            "\n═══════════════════  COST SUMMARY  ═══════════════════",
            f"  Total prompt tokens    : {self.total_prompt_tokens}",
            f"  Total completion tokens : {self.total_completion_tokens}",
            f"  Total estimated cost   : ${self.total_cost:.6f}",
            "  Per-agent breakdown:",
        ]
        for agent, stats in self.per_agent.items():
            lines.append(
                f"    • {agent}: prompt={stats['prompt_tokens']}, "
                f"completion={stats['completion_tokens']}, cost=${stats['cost']:.6f}"
            )
        lines.append("═════════════════════════════════════════════════════\n")
        return "\n".join(lines)
