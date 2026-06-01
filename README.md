# 🤖 Autonomous Agentic PR Reviewer

An asynchronous, distributed, event-driven code analysis engine that automates GitHub Pull Request reviews using a multi-agent LLM orchestration pipeline with self-correction routing.

---

## 🏗️ Architecture Overview

```
GitHub Webhook
      │
      ▼
┌─────────────┐     ┌───────────────┐     ┌──────────────────────────────────────────┐
│   FastAPI   │────▶│  Redis + Arq  │────▶│              LangGraph Pipeline          │
│  (Ingestion)│     │  (Task Queue) │     │                                          │
└─────────────┘     └───────────────┘     │  ┌─────────────┐  ┌───────────────────┐ │
      │                                   │  │Security Agent│  │Architecture Agent │ │
  200 OK                                  │  └──────┬──────┘  └────────┬──────────┘ │
  (instant)                               │         └────────┬──────────┘            │
                                          │                  ▼                        │
                                          │          ┌──────────────┐                │
                                          │          │ Chief Editor │                │
                                          │          └──────┬───────┘                │
                                          │                 ▼                        │
                                          │       ┌──────────────────┐              │
                                          │       │ Conditional Router│              │
                                          │       └──────────────────┘              │
                                          └──────────────────────────────────────────┘
                                                           │
                                                           ▼
                                                  ┌─────────────────┐
                                                  │  GitHub REST API │
                                                  │  (PR Comment)    │
                                                  └─────────────────┘
```

---

## 🚀 Features

- **Non-Blocking Webhook Gateway** — Instantly acknowledges GitHub webhooks and offloads analysis to a background queue, preventing timeout errors.
- **Distributed Task Processing** — Redis + Arq worker architecture decouples HTTP handling from intensive LLM workloads.
- **Parallel Multi-Agent Analysis** — Security and Architecture agents run concurrently to reduce total review latency.
- **Self-Correcting Review Loop** — A conditional router re-invokes agents with tighter constraints if critical issues are detected, up to a configurable max iteration count.
- **Automated PR Comments** — Final markdown report cards are posted directly to the GitHub PR timeline via the REST API.

---

## 🧠 Agent Responsibilities

| Agent | Role |
|---|---|
| **Security Agent** | Evaluates diffs against OWASP Top 10 — checks for injection flaws, hardcoded credentials, and unsafe function usage |
| **Architecture & Performance Agent** | Analyzes structural integrity, SRP violations, and efficiency bottlenecks (e.g., N+1 query patterns) |
| **Chief Editor Agent** | Consolidates parallel agent findings into a unified, clean markdown report card |
| **Conditional Router** | Routes to finalization or loops back to agents with updated constraints if critical issues remain unresolved |

---

## ⚙️ Tech Stack

| Layer | Technology |
|---|---|
| API / Ingestion | [FastAPI](https://fastapi.tiangolo.com/) |
| Task Queue | [Redis](https://redis.io/) + [Arq](https://arq-docs.helpmanual.io/) |
| LLM Orchestration | [LangGraph](https://langchain-ai.github.io/langgraph/) |
| LLM Model | Google Gemini 2.5 Flash |
| GitHub Integration | GitHub REST API (via `httpx.AsyncClient`) |

---

## 📋 Prerequisites

- Python 3.11+
- A running Redis instance (local or remote)
- Google Gemini API key
- GitHub Personal Access Token (fine-grained, with **Read & Write** on Issues and Pull Requests)

---

## 🔐 Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_google_gemini_api_key
GITHUB_TOKEN=your_fine_grained_github_pat
REDIS_SETTINGS=redis://localhost:6379
```

| Variable | Description |
|---|---|
| `GEMINI_API_KEY` | Authentication key for the `gemini-2.5-flash` model |
| `GITHUB_TOKEN` | Fine-grained PAT with Read/Write access to Issues and Pull Requests |
| `REDIS_SETTINGS` | Redis connection URL |

---

## ▶️ Running the Application

You need two processes running simultaneously: the FastAPI server and the Arq worker.

**Terminal 1 — Start the API server:**
```bash
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Start the Arq background worker:**
```bash
arq tasks.WorkerSettings
```

---

## 🔄 Core Data Flow

```
1. POST /webhook
   └── FastAPI extracts { repository, pr_number, diff }
   └── Enqueues task to Redis
   └── Returns 200 OK immediately

2. Arq Worker
   └── Consumes task from Redis
   └── Initializes ReviewState

3. LangGraph Execution
   ├── Security Agent ──┐
   │                    ├──▶ Chief Editor ──▶ Conditional Router
   └── Arch Agent ──────┘          │                   │
                                   │          Critical issues?
                                   │          ├── YES (iter < max): loop back to agents
                                   │          └── NO / max reached: finalize

4. Worker Callback
   └── POST to GitHub REST API
   └── Markdown report posted as PR comment
```

---

## 🧩 Development Guidelines

1. **Maintain Asynchrony** — Never use the `requests` library inside workers or routes. Always use `httpx.AsyncClient` or async wrappers.
2. **State-Driven Design** — Any new agent node must accept `ReviewState`, append findings to its designated state keys, and return the modified state.
3. **Decoupled Logic** — Keep API entrypoints (`main.py`), worker hooks (`tasks.py`), and agent prompts strictly isolated.
