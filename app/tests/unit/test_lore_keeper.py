import pytest

from app.generation.agents import lore_keeper


@pytest.fixture
def inserted(monkeypatch):
    calls = []

    async def fake_insert_chapter(user_id, project_id, text, chapter_number):
        calls.append(text)
        return True

    monkeypatch.setattr(lore_keeper, "insert_chapter", fake_insert_chapter)
    return calls


@pytest.mark.asyncio
async def test_indexes_the_reviewed_text_not_the_draft(inserted):
    await lore_keeper.lore_keeper_node(
        {"revised_chapter_text": "REVIEWED", "final_chapter": "FINAL", "draft": "DRAFT"}
    )
    assert inserted == ["REVIEWED"]


@pytest.mark.asyncio
async def test_does_nothing_without_text(inserted):
    await lore_keeper.lore_keeper_node({"chapter_number": 1})
    assert inserted == []
