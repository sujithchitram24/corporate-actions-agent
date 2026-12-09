# Corporate Actions Agent

An AI agent that reads a corporate-action notice (cash dividend, stock split or consolidation, name change), checks it against a shareholder registry, works out what every holder is entitled to, and **waits for a human to approve** before drafting the notice to holders.

This is the kind of work a transfer agent does. Every number comes from plain Python, never from the LLM. Every result is validated, and anything the agent is unsure of goes to a person.

```mermaid
flowchart LR
    N[Notice text] --> P[parse_notice<br/>Claude or rules]
    P -- invalid, retry with feedback --> P
    P -- not a corporate action / 3 failures --> R[needs_review]
    P --> L[lookup_registry<br/>MCP tools]
    L -- unknown ticker --> R
    L --> C[compute entitlements<br/>+ self_check]
    C --> H{human_approval<br/>LangGraph interrupt}
    H -- reject --> X[rejected]
    H -- approve --> D[draft_communication]
```

## What's inside

| Part | Tech | What it does |
|---|---|---|
| `agent/ca_agent/graph.py` | **LangGraph** | Six-node agent with conditional routing, retries and a `interrupt()` approval step; state checkpointed per run |
| `agent/ca_agent/parsing.py` | **Claude** (`claude-opus-5-5`, structured outputs) + regex baseline | Extracts the notice into a Pydantic schema; validation errors are fed back on retry |
| `mcp-server/` | **TypeScript, Node.js, MCP SDK**, `pg` | MCP server exposing `list_securities`, `get_security`, `get_holders` over stdio |
| `agent/ca_agent/entitlements.py` | Python `Decimal` | Cash per holder (banker's rounding), split shares with cash-in-lieu flags, an independent self-check |
| `api/app.py` | **FastAPI** | `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/decision` |
| `web/` | **React + TypeScript (Vite)** | Paste a notice, see each step, the extracted fields, flagged problems and entitlements; approve or reject |
| `db/` | **PostgreSQL** | Registry schema and a seeded sample (5 securities, 200 holders) |
| `evals/` | Python | 30 golden notices; field accuracy, task completion, consistency |
| `.github/workflows/ci.yml` | **GitHub Actions** | Lint, type-check, all test suites, evals, Playwright; on every push and PR |

Logging is structured JSON (**structlog**) with a `run_id` bound to every line of a run.

## Tests

| Suite | Tool | Count |
|---|---|---|
| Agent, parsers, entitlements, API, MCP integration | **pytest** | 51 tests, 95% line coverage |
| MCP server registry queries | **Vitest** | 13 tests |
| Review screen | **Vitest + React Testing Library** | 6 tests |
| Full review flow in a browser | **Playwright** | 3 tests |

Includes edge and negative cases: half-cent rounding, fractional shares, a consolidation leaving a holder with zero whole shares, SQL-injection-shaped tickers, impossible dates, a payment date before the record date, an issuer that does not match the ticker, tampered totals, retry with feedback, deciding a run twice, and oversized or empty payloads.

## Evals

`python evals/run_evals.py` runs the agent on 30 hand-written notices: different phrasings and date formats, a US-dollar dividend, consolidations, name changes, and eight notices that **must** be sent to a person (unknown ticker, no record date, payment before record date, press releases that are not corporate actions).

Baseline with the offline rule parser (`evals/results_rules.md`):

| Metric | Score |
|---|---|
| Field accuracy | 72/115 (62.6%) |
| Task completion | 22/30 (73.3%) |
| Consistency (3 runs) | 30/30 (100%) |

The rule parser misses phrasings it has no pattern for ("three-for-one", "one (1) new share for every five (5)", "rename the company"). Those are the cases the Claude parser is there for. Run `python evals/run_evals.py --parser claude` with an API key to measure it. (That run costs a small amount of API credit.)

## Run it

Requirements: Python 3.12, Node 22, PostgreSQL 16.

```bash
# 1. Python
python -m venv .venv && .venv/bin/pip install -e ".[dev]"

# 2. Database
createdb corporate_actions && .venv/bin/python db/seed.py

# 3. MCP server
cd mcp-server && npm ci && npm run build && cd ..

# 4. API (rule parser, no API key needed)
PYTHONPATH=agent .venv/bin/uvicorn --factory api.app:create_app --port 8000

# 5. Web UI (another terminal)
cd web && npm ci && npm run dev   # http://localhost:5173
```

To use Claude for parsing, set `CA_PARSER=claude` and authenticate with `ant auth login` or `ANTHROPIC_API_KEY`.

No Postgres? `CA_REGISTRY=memory` runs the API against a small built-in registry.

Docker: `docker compose up --build`

Tests: `.venv/bin/pytest`, `cd mcp-server && npm test`, `cd web && npm test && npm run e2e`

## Design decisions

- **The LLM extracts, code calculates.** Claude only turns text into fields. Entitlement maths uses `Decimal` with banker's rounding, so totals are exact and repeatable.
- **Validate, then retry with the error.** Pydantic rejects inconsistent extractions (a dividend without an amount, a 2-for-2 split, a payment before the record date). The agent retries with that error as feedback, up to three times. Text that is not a corporate action is not retried.
- **Independent self-check.** Totals are recomputed a second way, and the notice's issuer is compared with the registry. Problems are shown to the reviewer instead of being hidden.
- **Human in the loop by design.** The graph stops at `interrupt()` and nothing is drafted until a named reviewer approves.
- **Tools behind MCP.** The agent never touches the database directly. It calls read-only MCP tools, and the server validates tickers and dates and uses parameterised SQL.
