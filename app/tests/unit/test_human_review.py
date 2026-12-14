import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command

from app.generation.agents.human_review import human_review_node
from app.generation.graph import build_graph, route_after_human_review
from app.generation.state import NarrativeState


async def review(resume: dict):
    """Run human_review_node in a minimal graph, resume it with `resume`, and return the final state and
    the texts the stub lorekeeper received."""
    indexed = []

    async def stub_lorekeeper(state):
        indexed.append(state["final_chapter"])
        return {}

    workflow = StateGraph(NarrativeState)
    workflow.add_node("human_review", human_review_node)
    workflow.add_node("lorekeeper", stub_lorekeeper)
    workflow.set_entry_point("human_review")
    workflow.add_conditional_edges(
        "human_review", route_after_human_review, ["lorekeeper", END]
    )
    workflow.add_edge("lorekeeper", END)
    app = workflow.compile(checkpointer=InMemorySaver())

    config = {"configurable": {"thread_id": "test"}}
    await app.ainvoke(
        {
            "chapter_number": 1,
            "final_chapter": "DRAFT",
            "quality_score": 8.0,
            "chapter_summary": "",
        },
        config,
    )
    result = await app.ainvoke(Command(resume=resume), config)
    return result, indexed


# 16: approving without edits must keep the draft, not save NULL


@pytest.mark.asyncio
@pytest.mark.parametrize("text", [None, ""])
async def test_approve_without_edits_keeps_the_draft(text):
    result, indexed = await review({"approved": True, "revised_chapter_text": text})
    assert result["final_chapter"] == "DRAFT"
    assert indexed == ["DRAFT"]


@pytest.mark.asyncio
async def test_approve_with_edits_uses_the_edited_text():
    result, indexed = await review({"approved": True, "revised_chapter_text": "EDITED"})
    assert result["final_chapter"] == "EDITED"
    assert indexed == ["EDITED"]


# 17: a rejected chapter must not be indexed into the lore graph


@pytest.mark.asyncio
async def test_rejected_chapter_is_not_indexed():
    result, indexed = await review({"approved": False, "revised_chapter_text": "EDITED"})
    assert result["human_approved"] is False
    assert indexed == []


@pytest.mark.parametrize(
    "state, expected",
    [
        ({"human_approved": True}, "lorekeeper"),
        ({"human_approved": False}, END),
        ({}, END),
    ],
)
def test_route_after_human_review(state, expected):
    assert route_after_human_review(state) == expected


def test_build_graph_routes_human_review_through_the_approval_check():
    edges = build_graph().get_graph().edges
    targets = {e.target for e in edges if e.source == "human_review"}
    assert targets == {"lorekeeper", END}
    assert all(e.conditional for e in edges if e.source == "human_review")
