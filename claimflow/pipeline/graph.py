"""Wires the ClaimFlow pipeline stages into a LangGraph StateGraph.

Flow (PLAN.md §5):

    START -> ingest --(duplicate?)--> END
                     \\--> decompose -> classify --(intent?)--> handle_non_claim -> END
                                                             \\-> extract -> validate
                                                                  -> completeness
                                                                  -> route_acknowledge
                                                                  -> build_staging_record -> END

The two conditional edges encode the load-bearing rules: duplicates never
create a second claim, and only *new claims* incur the expensive extraction
call (Stage 2 is the cost gate).
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .deps import PipelineDeps
from .nodes import PipelineNodes
from .state import ClaimState


def build_graph(deps: PipelineDeps | None = None):
    """Build and compile the pipeline graph.

    Pass a `PipelineDeps` with concrete adapters for a real run; the default
    (no deps) compiles a structurally-complete graph for inspection/testing.
    """
    deps = deps or PipelineDeps()
    nodes = PipelineNodes(deps)

    builder = StateGraph(ClaimState)

    builder.add_node("ingest", nodes.ingest)
    builder.add_node("decompose", nodes.decompose)
    builder.add_node("classify", nodes.classify)
    builder.add_node("extract", nodes.extract)
    builder.add_node("validate", nodes.validate)
    builder.add_node("completeness", nodes.completeness)
    builder.add_node("route_acknowledge", nodes.route_acknowledge)
    builder.add_node("build_staging_record", nodes.build_staging_record)
    builder.add_node("handle_non_claim", nodes.handle_non_claim)

    builder.add_edge(START, "ingest")
    builder.add_conditional_edges(
        "ingest",
        nodes.route_after_ingest,
        {"decompose": "decompose", "end": END},
    )
    builder.add_edge("decompose", "classify")
    builder.add_conditional_edges(
        "classify",
        nodes.route_after_classify,
        {"extract": "extract", "handle_non_claim": "handle_non_claim"},
    )
    builder.add_edge("extract", "validate")
    builder.add_edge("validate", "completeness")
    builder.add_edge("completeness", "route_acknowledge")
    builder.add_edge("route_acknowledge", "build_staging_record")
    builder.add_edge("build_staging_record", END)
    builder.add_edge("handle_non_claim", END)

    return builder.compile()

