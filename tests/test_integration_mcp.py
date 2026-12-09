"""End-to-end through the real TypeScript MCP server and Postgres. Skipped if either is unavailable."""

import os
from datetime import date

import psycopg
import pytest
from ca_agent.graph import Command, build_graph
from ca_agent.parsing import RuleParser
from ca_agent.registry import DEFAULT_SERVER, McpRegistry

from tests.conftest import DIVIDEND

DB = os.environ.get("TEST_DATABASE_URL", "postgresql://localhost/corporate_actions_test")
pytestmark = pytest.mark.integration


def _db_ready() -> bool:
    try:
        with psycopg.connect(DB, connect_timeout=2) as conn:
            return conn.execute("SELECT count(*) FROM securities").fetchone()[0] > 0
    except Exception:
        return False


requires_stack = pytest.mark.skipif(
    not (DEFAULT_SERVER.exists() and _db_ready()), reason="needs built MCP server and seeded test database"
)


@requires_stack
async def test_mcp_registry_matches_database():
    async with McpRegistry(database_url=DB) as reg:
        security = await reg.get_security("mapl")
        holders = await reg.get_holders("MAPL", date(2027, 1, 15))
        missing = await reg.get_security("ZZZZ")
    with psycopg.connect(DB) as conn:
        expected = conn.execute(
            "SELECT count(*), sum(shares) FROM positions p "
            "JOIN securities s ON s.id = p.security_id WHERE ticker = 'MAPL'"
        ).fetchone()
    assert security is not None and security.issuer_name == "Maple Leaf Rail Corp."
    assert missing is None
    assert (len(holders), sum(h.shares for h in holders)) == (expected[0], expected[1])


@requires_stack
async def test_agent_end_to_end_over_mcp():
    async with McpRegistry(database_url=DB) as reg:
        graph = build_graph(RuleParser(), reg)
        cfg = {"configurable": {"thread_id": "it"}}
        paused = await graph.ainvoke({"notice_text": DIVIDEND}, cfg)
        assert paused["__interrupt__"][0].value["problems"] == []
        done = await graph.ainvoke(Command(resume={"approved": True, "reviewer": "it"}), cfg)
    assert done["status"] == "approved" and "Maple Leaf Rail Corp." in done["communication"]
