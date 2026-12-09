import itertools

from ca_agent.graph import Command, build_graph
from ca_agent.parsing import ParseError, RuleParser

from tests.conftest import DIVIDEND, SPLIT


def cfg(thread="t"):
    return {"configurable": {"thread_id": thread}}


async def test_happy_path_pauses_for_approval_then_drafts(parser, registry):
    graph = build_graph(parser, registry)
    paused = await graph.ainvoke({"notice_text": DIVIDEND}, cfg())
    assert paused["__interrupt__"][0].value["summary"]["holders"] == 5
    assert "communication" not in paused  # nothing is drafted before a human approves

    done = await graph.ainvoke(Command(resume={"approved": True, "reviewer": "ops"}), cfg())
    assert done["status"] == "approved"
    assert done["steps"] == ["parse_notice", "lookup_registry", "self_check", "human_approval", "draft_communication"]
    assert "0.425 per share" in done["communication"]


async def test_rejection_stops_without_drafting(parser, registry):
    graph = build_graph(parser, registry)
    await graph.ainvoke({"notice_text": SPLIT}, cfg())
    done = await graph.ainvoke(Command(resume={"approved": False, "reviewer": "ops", "comment": "wrong ratio"}), cfg())
    assert done["status"] == "rejected" and done.get("communication") is None
    assert done["review_comment"] == "wrong ratio"


async def test_unknown_ticker_routes_to_needs_review(parser, registry):
    graph = build_graph(parser, registry)
    out = await graph.ainvoke({"notice_text": DIVIDEND.replace("TSX: MAPL", "TSX: ZZZZ")}, cfg())
    assert out["status"] == "needs_review"
    assert out["problems"] == ["Ticker ZZZZ is not in the registry"]
    assert ("get_holders", "ZZZZ") not in registry.calls


async def test_non_corporate_action_goes_to_review_without_retrying(registry):
    class CountingParser(RuleParser):
        calls = 0

        def parse(self, text, feedback=None):
            CountingParser.calls += 1
            return super().parse(text, feedback)

    graph = build_graph(CountingParser(), registry)
    out = await graph.ainvoke(
        {"notice_text": "Maple Leaf Rail Corp. (TSX: MAPL) appointed a new CFO on record date of March 1, 2027."}, cfg()
    )
    assert CountingParser.calls == 1
    assert out["status"] == "needs_review"


async def test_unparseable_notice_is_retried_then_sent_to_review(registry):
    class CountingParser(RuleParser):
        calls = 0

        def parse(self, text, feedback=None):
            CountingParser.calls += 1
            return super().parse(text, feedback)

    graph = build_graph(CountingParser(), registry)
    out = await graph.ainvoke({"notice_text": "A press release with no corporate action in it at all."}, cfg())
    assert CountingParser.calls == 3
    assert out["status"] == "needs_review"
    assert "after 3 attempt(s)" in out["problems"][0]


async def test_retry_passes_validation_feedback_and_recovers(registry):
    feedback_seen = []
    attempts = itertools.count(1)

    class FlakyParser:
        name = "flaky"

        def parse(self, text, feedback=None):
            feedback_seen.append(feedback)
            if next(attempts) == 1:
                raise ParseError("record_date missing")
            return RuleParser().parse(text)

    graph = build_graph(FlakyParser(), registry)
    out = await graph.ainvoke({"notice_text": DIVIDEND}, cfg())
    assert feedback_seen == [None, "record_date missing"]
    assert out["parse_attempts"] == 2 and "__interrupt__" in out


async def test_self_check_problems_are_shown_to_the_reviewer(parser, registry):
    graph = build_graph(parser, registry)
    text = DIVIDEND.replace("Maple Leaf Rail Corp.", "Glacier Bank of Canada")  # issuer does not match MAPL
    paused = await graph.ainvoke({"notice_text": text}, cfg())
    problems = paused["__interrupt__"][0].value["problems"]
    assert any("does not match registry" in p for p in problems)


async def test_runs_are_isolated_by_thread(parser, registry):
    graph = build_graph(parser, registry)
    await graph.ainvoke({"notice_text": DIVIDEND}, cfg("a"))
    await graph.ainvoke({"notice_text": SPLIT}, cfg("b"))
    a = await graph.ainvoke(Command(resume={"approved": True, "reviewer": "x"}), cfg("a"))
    assert a["notice"].ticker == "MAPL"
