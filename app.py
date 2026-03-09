"""
app.py
------
Streamlit frontend for the Multi-Agent Code Review System.

Features:
  - Sidebar: OpenAI API key input, repo path / code text input, guidelines upload
  - Real-time progress display using st.status() as agents complete
  - Final Markdown report rendered via st.markdown()
  - Expandable sections showing raw JSON drafts and critic feedback

Run with:
    streamlit run app.py
"""

import json
import time
import streamlit as st
import requests

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Code Review Agent",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FASTAPI_BASE_URL = "http://localhost:8000"
REVIEW_ENDPOINT = f"{FASTAPI_BASE_URL}/api/review"
HEALTH_ENDPOINT = f"{FASTAPI_BASE_URL}/health"

# ---------------------------------------------------------------------------
# Agent display metadata (name → emoji + description)
# ---------------------------------------------------------------------------
AGENT_META = {
    "Rule_Synthesizer": {
        "emoji": "📏",
        "label": "Rule Synthesizer",
        "desc": "Merging your guidelines with industry best practices…",
    },
    "Code_Scout": {
        "emoji": "🔎",
        "label": "Code Scout",
        "desc": "Analyzing repository structure and identifying dependencies…",
    },
    "Primary_Reviewer": {
        "emoji": "📝",
        "label": "Primary Reviewer",
        "desc": "Drafting line-by-line code review comments…",
    },
    "Internal_Critic": {
        "emoji": "🧐",
        "label": "Internal Critic",
        "desc": "Evaluating review quality, filtering hallucinations…",
    },
    "Aggregation_Agent": {
        "emoji": "📊",
        "label": "Aggregation Agent",
        "desc": "Compiling final review report…",
    },
}


# ---------------------------------------------------------------------------
# Sidebar — inputs
# ---------------------------------------------------------------------------
def render_sidebar():
    """Render all user inputs in the sidebar and return a config dict."""
    st.sidebar.title("🔍 Code Review Agent")
    st.sidebar.markdown("---")

    # API key
    api_key = st.sidebar.text_input(
        "🔑 OpenAI API Key",
        type="password",
        placeholder="sk-…",
        help="Your OpenAI API key. It is sent to the backend and never stored.",
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("📂 Code Input")

    input_mode = st.sidebar.radio(
        "Choose input method:",
        ["Local Folder Path", "Paste Code"],
        horizontal=True,
    )

    repo_path = ""
    code_text = ""

    if input_mode == "Local Folder Path":
        repo_path = st.sidebar.text_input(
            "Repository / Folder Path",
            placeholder=r"C:\Projects\my-app  or  /home/user/my-app",
            help="Absolute path to the local repository you want reviewed.",
        )
    else:
        code_text = st.sidebar.text_area(
            "Paste your code here",
            height=250,
            placeholder="Paste one or more source files here…",
        )

    st.sidebar.markdown("---")
    st.sidebar.subheader("📋 Review Guidelines")

    guidelines_mode = st.sidebar.radio(
        "How to provide guidelines?",
        ["Type / Paste", "Upload File"],
        horizontal=True,
    )

    guidelines_text = ""
    if guidelines_mode == "Type / Paste":
        guidelines_text = st.sidebar.text_area(
            "Custom Guidelines",
            height=150,
            placeholder="e.g., All functions must have docstrings.  No global variables…",
        )
    else:
        uploaded = st.sidebar.file_uploader(
            "Upload guideline file (.txt / .md)",
            type=["txt", "md"],
        )
        if uploaded:
            guidelines_text = uploaded.read().decode("utf-8")

    st.sidebar.markdown("---")
    st.sidebar.subheader("⚙️ Settings")

    max_retries = st.sidebar.slider(
        "Max Critic ↔ Reviewer iterations",
        min_value=1,
        max_value=5,
        value=3,
        help="Hard cap on the reflection loop between the Critic and Reviewer.",
    )

    return {
        "api_key": api_key,
        "repo_path": repo_path,
        "code_text": code_text,
        "guidelines_text": guidelines_text,
        "max_retries": max_retries,
    }


# ---------------------------------------------------------------------------
# Health check helper
# ---------------------------------------------------------------------------
def backend_is_healthy() -> bool:
    """Return True if the FastAPI backend responds."""
    try:
        r = requests.get(HEALTH_ENDPOINT, timeout=3)
        return r.status_code == 200
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Stream the review from the FastAPI SSE endpoint
# ---------------------------------------------------------------------------
def stream_review(config: dict):
    """
    Call the streaming /api/review endpoint and render real-time progress
    in the Streamlit UI.
    """
    payload = {
        "openai_api_key": config["api_key"],
        "repo_path": config["repo_path"] or None,
        "code_text": config["code_text"] or None,
        "guidelines_text": config["guidelines_text"] or None,
        "max_retries": config["max_retries"],
    }

    # Initialize session-state collectors
    st.session_state["progress_events"] = []
    st.session_state["final_report"] = ""
    st.session_state["draft_review"] = []
    st.session_state["cost_summary"] = {}

    # Master progress container
    progress_container = st.container()

    try:
        with requests.post(
            REVIEW_ENDPOINT,
            json=payload,
            stream=True,
            timeout=600,
        ) as resp:
            if resp.status_code != 200:
                st.error(f"Backend error ({resp.status_code}): {resp.text}")
                return

            completed_agents = []

            # Use a status widget for live updates
            with progress_container:
                status_widget = st.status("🚀 **Review in progress…**", expanded=True)

                for line in resp.iter_lines(decode_unicode=True):
                    if not line:
                        continue
                    # SSE lines start with "data: "
                    if line.startswith("data: "):
                        data_str = line[6:]
                        try:
                            event = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue

                        node = event.get("node", "")

                        # Stream-complete sentinel
                        if node == "__DONE__":
                            break

                        st.session_state["progress_events"].append(event)

                        # Display progress
                        meta = AGENT_META.get(node, {"emoji": "⚙️", "label": node, "desc": ""})
                        iteration = event.get("iteration_count", 0)
                        critic_status = event.get("critic_status", "")

                        # Build display line
                        display = f"{meta['emoji']} **{meta['label']}** — completed"
                        if node == "Primary_Reviewer" and iteration:
                            display += f" (iteration {iteration})"
                        if node == "Internal_Critic" and critic_status:
                            verdict_icon = "✅" if critic_status == "APPROVED" else "🔄"
                            display += f"  →  {verdict_icon} {critic_status}"

                        completed_agents.append(display)

                        # Update the status widget
                        status_widget.update(
                            label=f"⏳ Running: **{meta['label']}** — {meta['desc']}",
                            state="running",
                        )
                        for ca in completed_agents:
                            status_widget.write(ca)

                        # Capture final data from Aggregation_Agent
                        if node == "Aggregation_Agent":
                            st.session_state["final_report"] = event.get("final_report", "")
                            st.session_state["draft_review"] = event.get("draft_review", [])
                            st.session_state["cost_summary"] = event.get("cost_summary", {})

                # Mark complete
                status_widget.update(label="✅ **Review Complete!**", state="complete")

    except requests.ConnectionError:
        st.error(
            "❌ Could not connect to the backend.  "
            "Make sure the FastAPI server is running:  `uvicorn main:app --reload`"
        )
        return
    except requests.Timeout:
        st.error("❌ The review timed out.  Try reviewing a smaller codebase or increasing the timeout.")
        return

    # ---- Render final results ----
    render_results()


# ---------------------------------------------------------------------------
# Render final results
# ---------------------------------------------------------------------------
def render_results():
    """Display the final report, raw drafts, and cost info."""
    report = st.session_state.get("final_report", "")
    draft = st.session_state.get("draft_review", [])
    cost = st.session_state.get("cost_summary", {})
    events = st.session_state.get("progress_events", [])

    if not report:
        st.warning("No report was generated.")
        return

    st.markdown("---")
    st.header("📄 Code Review Report")
    st.markdown(report)

    # Expandable: raw JSON draft
    st.markdown("---")
    with st.expander("🔬 Raw Draft Review (JSON)", expanded=False):
        st.json(draft)

    # Expandable: critic feedback history
    critic_events = [e for e in events if e.get("node") == "Internal_Critic"]
    if critic_events:
        with st.expander("🧐 Critic Feedback History", expanded=False):
            for idx, ce in enumerate(critic_events, 1):
                st.markdown(f"**Iteration {idx}:** {ce.get('critic_status', 'N/A')}")
                fb = ce.get("critic_feedback", "")
                if fb:
                    st.markdown(f"> {fb}")
                st.markdown("---")

    # Expandable: cost summary
    if cost:
        with st.expander("💰 Token Usage & Cost Summary", expanded=False):
            col1, col2, col3 = st.columns(3)
            col1.metric("Prompt Tokens", f"{cost.get('total_prompt_tokens', 0):,}")
            col2.metric("Completion Tokens", f"{cost.get('total_completion_tokens', 0):,}")
            col3.metric("Est. Cost (USD)", f"${cost.get('total_cost_usd', 0):.4f}")

            per_agent = cost.get("per_agent", {})
            if per_agent:
                st.markdown("**Per-Agent Breakdown:**")
                for agent, stats in per_agent.items():
                    st.markdown(
                        f"- **{agent}**: "
                        f"prompt={stats.get('prompt_tokens', 0):,},  "
                        f"completion={stats.get('completion_tokens', 0):,},  "
                        f"cost=${stats.get('cost', 0):.4f}"
                    )

    # Expandable: full event log
    with st.expander("📜 Full Progress Event Log", expanded=False):
        st.json(events)


# ---------------------------------------------------------------------------
# Main page
# ---------------------------------------------------------------------------
def main():
    config = render_sidebar()

    # Main area header
    st.title("🔍 Multi-Agent Code Review System")
    st.caption(
        "Powered by **LangGraph** + **GPT-4o**  |  "
        "Automated rule synthesis → review → critique → report"
    )

    # Check backend health
    if not backend_is_healthy():
        st.warning(
            "⚠️ Backend server not reachable at `localhost:8000`.  "
            "Start it with:  `uvicorn main:app --host 0.0.0.0 --port 8000 --reload`"
        )

    st.markdown("---")

    # Validation
    can_run = True
    if not config["api_key"]:
        st.info("👈 Enter your **OpenAI API Key** in the sidebar to get started.")
        can_run = False
    if not config["repo_path"] and not config["code_text"]:
        st.info("👈 Provide a **repository path** or **paste code** in the sidebar.")
        can_run = False

    # Launch button
    if can_run:
        col_btn, col_info = st.columns([1, 3])
        with col_btn:
            run_clicked = st.button("🚀 Run Code Review", type="primary", use_container_width=True)
        with col_info:
            if config["repo_path"]:
                st.caption(f"Target: `{config['repo_path']}`")
            else:
                char_count = len(config["code_text"])
                st.caption(f"Target: pasted code ({char_count:,} chars)")

        if run_clicked:
            stream_review(config)

    # If we have previous results in session state, re-render them
    elif st.session_state.get("final_report"):
        render_results()


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    main()
