# AI & Agentic Testing Framework

A reusable framework for testing AI and agentic applications **as black boxes over HTTP**:
RAG quality, agent behavior, cost and latency, without importing any application code.

> Work in progress, built step by step and documented in the LinkedIn series
> *"Building an AI & Agentic Testing Framework"*.

## How it works

```
Test Data → Execution → Run Record → Evaluation → Reporting / CI Quality Gates
```

- **Execution** calls the application and records what happened. It never judges quality.
- **Run Record** is the saved contract between execution and evaluation.
- **Evaluation** scores saved Run Records. It never re-runs the application.
- **Evaluator validation** checks LLM judges against human labels before trusting them.

## Applications under test

| Suite | Application | Status |
|---|---|---|
| `suites/vivaprep/` | VivaPrep AI: RAG study tutor with a Claude-powered agent | In progress |

The framework contains no application-specific code. Each application gets its own suite:
adapter, configuration and test data.

## Setup

Requires Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in real values
pytest -v                   # runs the framework's own tests
```

## Status

- ✅ Architecture and design principles defined (see `CLAUDE.md`)
- ✅ VivaPrep golden set versioned: 25 cases, read-only and fingerprinted (`suites/vivaprep/`)
- ✅ Run Record designed, implemented (Pydantic) and tested: 10 passing tests (`framework/`, `tests/`)
- ⏭️ Next: Execution, calling VivaPrep over HTTP and saving Run Records

Design first, then code: see `docs/run-record-design.md` and `docs/DECISIONS.md`.
