# Interview notes: Corporate Actions Agent

Short answers to questions an interviewer is likely to ask. Each answer points to the file that shows it.

**1. Walk me through the agent.**
A LangGraph `StateGraph` with six nodes (`agent/ca_agent/graph.py`):
- `parse_notice` → `lookup_registry` → `self_check` → `human_approval` → `draft_communication`
- plus `needs_review`, where anything it can't handle goes.

Routing uses conditional edges. Each run has a `thread_id`, and the checkpointer saves state so the graph can pause at `interrupt()` and resume later with `Command(resume=...)`.

**2. How do retries work?**
- If parsing fails validation, the node stores the error.
- `after_parse` sends it back to `parse_notice`, and the error becomes feedback in the next prompt.
- After 3 attempts it goes to `needs_review`.
- `UnsupportedNotice` (for example, a CFO appointment) has `retryable = False`, so it goes straight to review without wasting calls.
- Test: `tests/test_graph.py::test_retry_passes_validation_feedback_and_recovers`

**3. Why MCP instead of querying the database from Python?**
- It separates the agent from the data. The agent sees three read-only tools with clear schemas.
- The server validates input and uses parameterised SQL.
- Any MCP client, such as Claude Desktop or another agent, could use the same tools.
- Files: `mcp-server/src/index.ts` (tool definitions), `registry.ts` (queries), `agent/ca_agent/registry.py` (Python MCP client over stdio).

**4. How do you stop the LLM from getting numbers wrong?**
- It never calculates anything. It only extracts fields into a Pydantic schema using structured outputs.
- `entitlements.py` does the maths with `Decimal` and banker's rounding.
- `self_check` recomputes totals another way, with a tolerance of half a cent per holder.

**5. How do you evaluate it?**
- `evals/run_evals.py` runs 30 golden notices and measures three things:
  - field accuracy: is each extracted field exactly right;
  - task completion: does each notice end in the right status, including the 8 that *should* go to a human;
  - consistency: is the result identical across 3 runs.
- The rule baseline scores 62.6% field accuracy and 73.3% task completion. The misses show exactly what the LLM parser has to handle.

**6. How did you use AI coding assistants, and how did you check their output?**
- I built it with Claude Code, then reviewed every change and backed it with tests.
- Bugs the tests caught:
  - a regex that cut "Ltd." off company names;
  - a US-dollar dividend that wasn't recognised;
  - a wrong expected total that I had worked out by hand (4,008 × 0.425 = 1,703.40).
- Lint (ruff), types (mypy) and all test suites run in CI on every push.

**7. What would you do next?**
- Use a Postgres checkpointer so paused runs survive restarts.
- Run the Claude eval and compare it with the baseline.
- Add stock dividends and rights offerings.
- Add auth and an audit log on the decision endpoint.
- Write drafts with an LLM, checked against the computed figures.
