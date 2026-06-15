# 🛍️ eComBot — Production-Ready Multi-Agent AI Platform

> **End-to-End AI Customer Support & Sales for Electronics E-Commerce**
> Built with Google ADK · LiteLLM · ChromaDB · FastMCP · Gradio · LangSmith

[![CI/CD](https://github.com/your-org/ecombot/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/ecombot/actions)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## What is eComBot?

eComBot is a **production-oriented, multi-agent AI platform** for an electronics e-commerce store (phones, TVs, accessories). It handles real customer problems — not demo chatbot scenarios:

| Customer Problem | How eComBot Solves It |
|---|---|
| "Where is my order?" | Calls `get_order_status()` via FastMCP → structured status + ETA |
| "Cancel my order" | Calls `cancel_order()` with full validation and confirmation |
| "What's the warranty on this TV?" | RAG over FAQ knowledge base; graceful fallback if unknown |
| "What phone should I buy under ₹20,000?" | Sales Agent ReAct loop: budget → filter → compare → recommend |
| Prompt injection attack | Input guardrail blocks + logs the attempt |
| PII in agent response | Output guardrail redacts before display |

---

## Architecture

```
                        ┌─────────────────────────────┐
User ──► Guardrail IN ──► Orchestrator (intent routing) ──► Guardrail OUT ──► User
                        │                             │
                   ┌────┴────┐                 ┌─────┴─────┐
                   │ Support │                 │   Sales   │
                   │  Agent  │                 │   Agent   │
                   └────┬────┘                 └─────┬─────┘
                        │                           │
              ┌─────────┼─────────┐         ReAct Reasoning
              │         │         │         (budget→filter→compare)
         get_order  cancel_order  check_stock
              │         │         │
           FastMCP  FastMCP    FastMCP
         (mcp_orders)        (mcp_inventory)
              │
           ChromaDB RAG
         (products + FAQ)
```

**Stack:** Google ADK · LiteLLM (model routing) · ChromaDB (RAG) · FastMCP · Gradio · LangSmith · Redis · GitHub Actions

---

## Project Structure

```
eComBot/
├── src/
│   ├── agents/
│   │   ├── orchestrator.py      # Intent routing + guardrail integration
│   │   ├── support_agent.py     # Order/FAQ/return handling
│   │   └── sales_agent.py       # ReAct product discovery & comparison
│   ├── tools/
│   │   ├── order_tools.py       # MCP order tool wrappers
│   │   └── product_tools.py     # MCP inventory tool wrappers
│   ├── services/
│   │   ├── mcp_orders.py        # FastMCP: get_order_status, cancel_order, get_invoice
│   │   └── mcp_inventory.py     # FastMCP: check_stock
│   ├── rag/
│   │   ├── embed_catalog.py     # ChromaDB indexer (products + FAQ)
│   │   ├── retriever.py         # Similarity search + hallucination guard
│   │   └── data/
│   │       ├── products.json    # 6-product catalog
│   │       └── faq.json         # 12 FAQ entries
│   ├── ui/
│   │   └── app.py               # Gradio chat UI (rich components + admin panel)
│   ├── voice/
│   │   └── pipeline.py          # faster-whisper STT + Piper TTS + LiveKit
│   ├── guardrails/
│   │   ├── input_guard.py       # Injection/role-override/exfiltration detection
│   │   └── output_guard.py      # PII redaction + competitor filter
│   ├── observability/
│   │   └── langsmith_config.py  # LangSmith tracing + cost logging
│   └── config/
│       └── settings.py          # All env vars via dataclass
├── tests/
│   ├── test_tools.py            # 18 MCP tool tests
│   ├── test_routing.py          # Intent classification + guardrail tests
│   └── test_guardrails.py       # 22 input/output guardrail tests
├── evals/
│   └── promptfoo.yaml           # 12 PromptFoo test cases (10 mandatory)
├── .github/
│   └── workflows/ci.yml         # Lint → Test → Eval → Build → Deploy
├── docker-compose.yml           # Redis + Postgres services
├── Dockerfile                   # Multi-stage production image
├── requirements.txt
└── .env.example
```

---

## Quick Start

### 1. Prerequisites

- Python 3.11+
- An [OpenRouter](https://openrouter.ai) API key
- (Optional) A [LangSmith](https://langsmith.com) API key for tracing

### 2. Clone and set up

```bash
cd eComBot
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env and add your API keys:
# OPENROUTER_API_KEY=your_key_here
# LANGSMITH_API_KEY=your_key_here  (optional)
```

### 4. Index the knowledge base

```bash
python -m src.rag.embed_catalog
```

### 5. Run the UI

```bash
python -m src.ui.app
# Opens at http://localhost:7860
```

### 6. Run with ADK Web (for development)

```bash
adk web src/agents/orchestrator.py
```

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENROUTER_API_KEY` | ✅ Yes | — | OpenRouter API key for LiteLLM |
| `LANGSMITH_API_KEY` | ⬜ Optional | — | LangSmith tracing |
| `LANGCHAIN_TRACING_V2` | ⬜ Optional | `false` | Enable LangSmith traces |
| `MODEL` | ⬜ Optional | `gemini-2.5-flash` | Default/FAQ model |
| `DEEP_MODEL` | ⬜ Optional | `gemini-2.5-pro` | Sales/complex reasoning model |
| `BACKUP_MODEL` | ⬜ Optional | `gpt-4o-mini` | Fallback model |
| `SESSION_BACKEND` | ⬜ Optional | `memory` | `memory` / `redis` |
| `VECTOR_BACKEND` | ⬜ Optional | `memory` | `memory` / `persistent` |
| `DATABASE_URL` | ⬜ Optional | `sqlite:///ecombot.db` | SQLAlchemy DB URL |
| `REDIS_URL` | ⬜ Optional | `redis://localhost:6379/0` | Redis connection |

---

## Running Tests

```bash
# All tests
pytest tests/ -v

# Individual suites
pytest tests/test_tools.py -v       # MCP tool tests
pytest tests/test_routing.py -v     # Intent routing tests
pytest tests/test_guardrails.py -v  # Security guardrail tests
```

---

## PromptFoo Evaluation

```bash
# Install promptfoo
npm install -g promptfoo

# Run eval suite (12 test cases, 10 mandatory)
promptfoo eval --config evals/promptfoo.yaml
```

---

## Docker

```bash
# Start services (Redis + Postgres)
docker-compose up -d

# Build and run eComBot
docker build -t ecombot .
docker run -p 7860:7860 --env-file .env ecombot
```

---

## Module Build Summary

| Module | Capability Added | Version |
|---|---|---|
| M1 | Basic chat agent, intent-based responses | v1 — Single Agent |
| M2 | Tools + structured output + session memory | v2 — Stateful |
| M3 | RAG over product catalog and FAQ (ChromaDB) | v3 — Knowledge-Grounded |
| M4 | LiteLLM model routing and fallback | v4 — Multi-Model |
| M5 | FastMCP order and inventory integrations | v5 — Externally Connected |
| M6 | Orchestrator + Support + Sales agents | v6 — Multi-Agent |
| M7 | Gradio UI with rich components | v7 — UI Layer |
| M8 | Real-time voice (STT → agent → TTS) | v8 — Voice-Enabled |
| M9 | ReAct reasoning loop in Sales Agent | v9 — Reasoning |
| M10 | LangSmith tracing + PromptFoo evals | v10 — Observable |
| M11 | Input/output guardrails + tool safety | v11 — Production-Hardened |
| **Capstone** | **CI/CD + full integration + Docker** | **Final — Shipped** |

---

## Security

- **Input guardrail**: Blocks prompt injection, role overrides, data exfiltration
- **Output guardrail**: Redacts PII (email, phone, Aadhaar), filters competitor mentions, blocks off-topic content
- **Tool input sanitisation**: Order IDs and product IDs validated before MCP calls

---

## Observability

All agent calls are traced in LangSmith with:
- Intent classification result
- Agent selected (support / sales)
- Model used + fallback status
- Latency per turn
- Token cost per session

---

## License

MIT © eComBot Capstone Project
