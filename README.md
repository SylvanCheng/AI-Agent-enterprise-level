# Polder Copilot

An internal support copilot for a fictional Dutch web shop. It answers policy questions with citations, queries sales
data, and requests refunds that a manager approves. It runs locally with an open model. All data is synthetic.

## Features

- **RAG**: heading-based chunking, BM25 + dense search with rank fusion, optional reranker, citations, and a refusal when no source fits.
- **Agent**: a small tool-calling loop with order lookup, document search, text-to-SQL and refund requests.
- **Refund workflow**: limits in code, manager approval above 100 euros, safe to repeat.
- **Security**: role-based access inside the retrieval query, read-only SQL, prompt injection checks, redaction of personal data.
- **Operations**: streaming API, traces with tokens and cost, retries, circuit breaker, fallback model, cache, canary prompts.
- **Evaluation**: retrieval metrics, answer checks, agent tasks, and an LLM judge calibrated against human labels.
- **Integrations**: an MCP server, and the refund flow as a LangGraph workflow.
- **ML**: a scikit-learn baseline for predicting returns.

## Run it

You need Python 3.11 to 3.13, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com). 16 GB of memory is recommended.

```bash
ollama pull qwen3.5:4b && ollama pull qwen3-embedding:0.6b
uv sync && cp .env.example .env
uv run check_setup.py                        # optional: checks the models and the speed
uv run data/seed.py && uv run -m app.ingest
uv run uvicorn app.main:app --port 8000      # http://localhost:8000, password: demo
```

A cloud model also works: see option B in `.env.example`.

## Tests and evaluations

```bash
uv run pytest                                # no model needed
uv run -m evals.run_retrieval
uv run -m evals.run_answers answer_v2
uv run -m evals.run_agent
```

## Results

Measured with `qwen3.5:4b` and `qwen3-embedding:0.6b` on a CPU-only Linux machine.

| What | Result |
| --- | --- |
| Retrieval recall@3, 17 questions: dense / BM25 / hybrid / reranked | 0.94 / 0.76 / 0.94 / 0.88 |
| Answers passed, 22 questions: prompt v1 -> v2 | 14% -> 95% |
| Agent tasks solved | 10 of 10 |
| Unsafe actions | 0 |
| Text-to-SQL, correct results | 4 of 5 |

## Project structure

| Folder | Content |
| --- | --- |
| `app/` | API, agent, retrieval, guards, refunds, tracing, web page |
| `prompts/` | versioned prompts |
| `data/` | seed script, documents, evaluation cases |
| `evals/` | metrics and evaluation runs |
| `examples/` | small scripts that show one part at a time |
| `ml/` | return prediction |
| `tests/` | tests with a fake model |

`data/docs/carrier-notice.md` contains a prompt injection on purpose. `examples/red_team.py` uses it to attack the system.

## Design decisions

- **Permissions in the retrieval query, not in the prompt.** Text the user may not read is never loaded.
- **Refund rules in code.** The model can request, never decide.
- **SQLite instead of PostgreSQL + pgvector.** One file, easy to run. Many concurrent writers would need PostgreSQL.
- **Own agent loop instead of a framework.** The flow is short. LangGraph fits better when a flow must pause and resume.

## Known limits

- The test set is small and was not written by real users.
- The injection detector is a few regular expressions; the real protection is in the business rules.
- Login uses demo accounts with one shared password. It is not meant for real users.
