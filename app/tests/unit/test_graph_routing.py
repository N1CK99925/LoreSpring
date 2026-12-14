import pytest

from app.generation.graph import route_after_continuity, route_after_review


@pytest.mark.parametrize(
    "state, expected",
    [
        ({"continuity_feedback": [{"issue": "x"}], "revision_count": 0}, "writer"),
        ({"continuity_feedback": [{"issue": "x"}], "revision_count": 2}, "reviewer"),
        ({"continuity_feedback": [], "revision_count": 0}, "reviewer"),
        ({}, "reviewer"),
    ],
)
def test_route_after_continuity(state, expected):
    assert route_after_continuity(state) == expected


@pytest.mark.parametrize(
    "state, expected",
    [
        ({"quality_score": 5.0, "revision_count": 0}, "writer"),
        ({"quality_score": 8.0, "revision_count": 0}, "summarizer"),
        ({"quality_score": 7.0, "revision_count": 0}, "summarizer"),
        ({"quality_score": 5.0, "revision_count": 2}, "summarizer"),
        ({"quality_score": 8.0, "quality_threshold": 9.0}, "writer"),
    ],
)
def test_route_after_review(state, expected):
    assert route_after_review(state) == expected
