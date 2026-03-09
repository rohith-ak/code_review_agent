# code_review_agent
# 🔍 Code Review Agent

An **Agentic AI-powered code review system** built with a multi-agent architecture using LangGraph. The system automates code review by orchestrating a pipeline of specialized AI agents, each responsible for a distinct phase of the review process — from understanding the codebase to generating professional, actionable feedback.

---

## 🏗️ Architecture

The system follows a **multi-agent graph-based architecture** powered by [LangGraph](https://github.com/langchain-ai/langgraph). Each agent has a single responsibility, and they communicate through a shared state as the review flows through the graph.

### Agent Pipeline

```
┌─────────────────────┐
│  Rule Synthesizer   │  ← Merges user guidelines + industry best practices
│       Agent         │     into a definitive rulebook
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│    Code Scout       │  ← Analyzes repo structure & identifies dependencies
│       Agent         │     needed for full review context
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Primary Reviewer   │  ← Generates line-by-line review comments
│       Agent         │     strictly based on the synthesized rules
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Internal Critic    │  ← Validates reviewer output, filters hallucinations
│       Agent         │     and nitpicks. Returns APPROVED / REJECTED
└────────┬────────────┘
         │
    ┌────┴────┐
    │REJECTED │──────► (Loop back to Primary Reviewer with feedback)
    └────┬────┘
         │ APPROVED
         ▼
┌─────────────────────┐
│   Aggregation       │  ← Compiles approved comments into a clean,
│       Agent         │     professional Markdown report
└─────────────────────┘
```

### Agent Details

| Agent | Role | Input | Output |
|-------|------|-------|--------|
| **Rule Synthesizer** | Merges user-defined coding guidelines with industry standards (PEP8, SOLID, security checks) into a numbered rulebook | User guidelines, repository context | `synthesized_rules` (JSON) |
| **Code Scout** | Navigates the repo tree to identify external dependencies, imports, and files needed for context | Target diff, repo tree | `files_to_fetch` (JSON list) |
| **Primary Reviewer** | Performs strict, rule-based code review generating actionable, line-specific comments | Synthesized rules, code chunk, context files | `draft_review` (JSON list of review items) |
| **Internal Critic** | Quality gate — validates the review for hallucinations, false positives, and excessive nitpicking | Code chunk, synthesized rules, draft review | `status` (APPROVED/REJECTED) + `critic_feedback` |
| **Aggregation Agent** | Formats approved review comments into a professional, grouped Markdown report | Approved review items | Markdown report |

### Project Structure

```
code_review_agent/
├── app.py                # Streamlit / web application entry point
├── main.py               # CLI entry point
├── graph.py              # LangGraph workflow definition (agent orchestration)
├── config.py             # Configuration & environment variable loading
├── callbacks.py          # LangGraph callback handlers
├── utils.py              # Shared utility functions
├── requirements.txt      # Python dependencies
├── .env.example          # Environment variable template
├── prompts/              # System prompts for each agent
│   ├── Rule_Synthesizer_Agent.txt
│   ├── Code_Scout_Agent.txt
│   ├── Primary_Reviewer_Agent.txt
│   ├── Internal_Critic_Agent.txt
│   └── Aggregation_Agent.txt
└── test_code_base/       # Sample repository used for testing reviews
    ├── main.py
    ├── api/
    ├── models/
    ├── services/
    ├── src/
    ├── tests/
    └── utils/
```

---

## ⚙️ Prerequisites

- **Python 3.10+**
- An **OpenAI API key** (or another LLM provider key, depending on your `config.py` setup)

---

## 🚀 Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/rohith-ak/code_review_agent.git
cd code_review_agent
```

### 2. Create a virtual environment

```bash
python -m venv venv

# On Windows
venv\Scripts\activate

# On macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

Copy the example `.env` file and fill in your API keys:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
OPENAI_API_KEY=your_openai_api_key_here
# Add any other keys referenced in .env.example
```

### 5. Run the application

#### Option A: Run via CLI

```bash
python main.py
```

#### Option B: Run via Streamlit Web UI

```bash
streamlit run app.py
```

---

## 🧪 Testing with the Sample Codebase

The `test_code_base/` directory contains a sample Python project (with API routes, models, services, and tests) that you can use to test the review agent's capabilities out of the box.

---

## 🔄 Review Flow (How It Works)

1. **You provide** the target code (diff or file) and optionally your team's coding guidelines.
2. **Rule Synthesizer Agent** creates a comprehensive rulebook combining your guidelines with language-specific best practices.
3. **Code Scout Agent** scans the repository tree and identifies any additional files needed for context.
4. **Primary Reviewer Agent** reviews the code line-by-line against the rulebook, producing a structured draft.
5. **Internal Critic Agent** validates the draft — if it finds hallucinations or nitpicks, it **rejects** and loops back to the Primary Reviewer with feedback.
6. Once **approved**, the **Aggregation Agent** compiles everything into a clean Markdown report grouped by severity (Critical Bugs → Architecture → Style).

---

## 📄 License

This project is open-source. See the [LICENSE](LICENSE) file for details.