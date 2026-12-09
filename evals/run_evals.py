"""Benchmark the agent on the golden notices.

Metrics
* field accuracy   - share of expected fields extracted exactly
* task completion  - share of notices that end in the expected status
                     (awaiting_approval for valid notices, needs_review for the rest)
* consistency      - share of notices whose outcome is identical across --runs repeats

Usage:
  python evals/run_evals.py                       # rule parser, in-memory registry (free, offline)
  python evals/run_evals.py --parser claude       # Claude parser (needs ANTHROPIC_API_KEY; costs money)
  python evals/run_evals.py --registry mcp        # real MCP server + Postgres
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from contextlib import AsyncExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from ca_agent import configure_logging  # noqa: E402
from ca_agent.graph import build_graph  # noqa: E402
from ca_agent.parsing import make_parser  # noqa: E402
from ca_agent.registry import InMemoryRegistry, McpRegistry  # noqa: E402

FIELDS = [
    "action_type",
    "ticker",
    "record_date",
    "payment_date",
    "amount_per_share",
    "currency",
    "ratio_new",
    "ratio_old",
    "new_name",
]


def normalise(value):
    if value is None:
        return None
    text = str(value)
    try:
        return (
            format(float(text), "g") if any(c.isdigit() for c in text) and text.replace(".", "", 1).isdigit() else text
        )
    except ValueError:
        return text


async def run_once(graph, case: dict, run_no: int) -> dict:
    cfg = {"configurable": {"thread_id": f"{case['id']}-{run_no}"}}
    out = await graph.ainvoke({"notice_text": case["text"]}, cfg)
    status = "awaiting_approval" if "__interrupt__" in out else out.get("status")
    notice = out.get("notice")
    fields = notice.model_dump(mode="json") if notice else {}
    return {
        "status": status,
        "fields": {k: normalise(fields.get(k)) for k in FIELDS},
        "problems": out.get("problems", []),
    }


async def main(args) -> int:
    configure_logging(json=True)
    import logging

    import structlog

    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.ERROR))
    cases = [json.loads(line) for line in (ROOT / "evals" / "golden_notices.jsonl").read_text().splitlines()]
    async with AsyncExitStack() as stack:
        registry = InMemoryRegistry() if args.registry == "memory" else await stack.enter_async_context(McpRegistry())
        graph = build_graph(make_parser(args.parser), registry)
        field_hits = field_total = completed = consistent = 0
        failures = []
        for case in cases:
            runs = [await run_once(graph, case, i) for i in range(args.runs)]
            first = runs[0]
            if all(r["status"] == first["status"] and r["fields"] == first["fields"] for r in runs):
                consistent += 1
            if first["status"] == case["expected_status"]:
                completed += 1
            else:
                failures.append(
                    (case["id"], f"status {first['status']} != {case['expected_status']}", first["problems"])
                )
            if case["expected_status"] == "awaiting_approval":
                for k, v in case["expected"].items():
                    field_total += 1
                    if first["fields"].get(k) == normalise(v):
                        field_hits += 1
                    else:
                        failures.append((case["id"], f"{k}: got {first['fields'].get(k)!r}, want {v!r}", []))

    n = len(cases)
    rows = [
        ("Field accuracy", f"{field_hits}/{field_total}", f"{100 * field_hits / field_total:.1f}%"),
        ("Task completion", f"{completed}/{n}", f"{100 * completed / n:.1f}%"),
        (f"Consistency ({args.runs} runs)", f"{consistent}/{n}", f"{100 * consistent / n:.1f}%"),
    ]
    report = [
        f"## Eval results - parser: {args.parser}, registry: {args.registry}, notices: {n}",
        "",
        "| Metric | Score | % |",
        "|---|---|---|",
    ]
    report += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    if failures:
        report += ["", "### Misses", ""] + [f"- `{cid}` {msg}" for cid, msg, _ in failures]
    text = "\n".join(report) + "\n"
    print(text)
    if args.out:
        Path(args.out).write_text(text)
    return 0 if completed / n >= args.min_completion else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--parser", choices=["rules", "claude"], default="rules")
    p.add_argument("--registry", choices=["memory", "mcp"], default="memory")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--out", help="write the markdown report here")
    p.add_argument("--min-completion", type=float, default=0.0, help="exit 1 if task completion is below this")
    sys.exit(asyncio.run(main(p.parse_args())))
