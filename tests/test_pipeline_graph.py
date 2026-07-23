"""Structural tests for the pipeline graph: it compiles, and the two
conditional edges route as PLAN.md requires (duplicates short-circuit; only
new claims reach extraction)."""

from claimflow.adapters import dev_deps
from claimflow.models.envelope import RawMessage
from claimflow.pipeline import build_graph
from claimflow.pipeline.nodes import PipelineNodes
from claimflow.pipeline.state import INTENT_QUERY


def _msg(message_id: str = "m1", thread_id: str = "t1") -> RawMessage:
    return RawMessage(
        message_id=message_id,
        thread_id=thread_id,
        # motor content so classify (now real) returns new_claim / motor
        body_text="My vehicle had an accident. Policy claim, repair estimate attached.",
        raw_bytes=f"raw-{message_id}".encode(),
    )


def test_graph_compiles_with_no_deps():
    graph = build_graph()
    node_names = set(graph.get_graph().nodes)
    for stage in ("ingest", "decompose", "classify", "extract", "validate",
                  "completeness", "route_acknowledge", "build_staging_record",
                  "handle_non_claim"):
        assert stage in node_names


def test_new_claim_runs_the_full_extraction_path():
    msg = _msg()
    graph = build_graph(dev_deps([msg]))
    result = graph.invoke({"message_id": msg.message_id, "thread_id": msg.thread_id})
    notes = " ".join(result["notes"])
    # extraction path reached the terminal staging stage
    assert "stage3 extract" in notes
    assert "stage7 staging" in notes
    assert "non-claim" not in notes


def test_duplicate_short_circuits_before_decompose():
    assert PipelineNodes.route_after_ingest({"is_duplicate": True}) == "end"
    assert PipelineNodes.route_after_ingest({"is_duplicate": False}) == "decompose"


def test_non_claim_skips_extraction():
    # a non-new-claim intent must branch away from the expensive extract stage
    assert PipelineNodes.route_after_classify({"intent": INTENT_QUERY}) == "handle_non_claim"
