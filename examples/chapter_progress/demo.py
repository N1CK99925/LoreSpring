"""Disconnect after the first status, reattach, then approve the saved draft."""

import asyncio
import os
from contextlib import asynccontextmanager, closing
from dataclasses import replace
from uuid import uuid4

from hexagon import Hexagon
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph

from app.generation.agents.human_review import human_review_node
from app.generation.state import NarrativeState

from .worker import Job, progress, work


@asynccontextmanager
async def checkpoint(memory):
    dsn = os.environ.get("CHAPTER_DEMO_POSTGRES")
    if not dsn:
        yield memory
        return
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    async with AsyncPostgresSaver.from_conn_string(dsn) as saver:
        await saver.setup()
        yield saver


async def main():
    client = Hexagon.local()
    job = Job(uuid4(), 7, "lighthouse", 1)
    run = client.track("lorespring", job.id.hex, workspace=job.scope)
    initial = {"user_id": 7, "project_id": "lighthouse", "chapter_number": 1}
    drafts = []
    release = asyncio.Event()

    async def writer(state):
        drafts.append("The lamp went dark.")
        await release.wait()
        return {
            "final_chapter": drafts[0],
            "chapter_summary": "Darkness",
            "quality_score": 8,
        }

    flow = StateGraph(NarrativeState)
    flow.add_node("writer", writer)
    flow.add_node("human_review", human_review_node)
    flow.set_entry_point("writer")
    flow.add_edge("writer", "human_review")
    flow.add_edge("human_review", END)
    memory = InMemorySaver()

    def read_one():
        with closing(progress(Hexagon.local(), job, run.id)) as reader:
            return next(reader)

    async with checkpoint(memory) as saver:
        graph = flow.compile(checkpointer=saver)
        task = asyncio.create_task(work(client, job, graph, initial=initial))
        first = await asyncio.wait_for(asyncio.to_thread(read_one), 15)
        print(first)
        cursor = first.splitlines()[0].removeprefix("id: ")
        release.set()
        await task
    assert client.external_run(run.id)["state"] == "running"

    try:
        next(progress(client, replace(job, user_id=8), run.id))
    except PermissionError:
        pass
    else:
        raise AssertionError("A different user could read the chapter")

    # Reopen the checkpoint for the review step after the first reader has gone.
    async with checkpoint(memory) as saver:
        graph = flow.compile(checkpointer=saver)
        await work(client, job, graph, decision={"approved": True})
    rest = list(progress(Hexagon.local(), job, run.id, cursor))
    ids = [int(frame.splitlines()[0][4:]) for frame in [first, *rest]]
    assert ids == sorted(set(ids))
    assert len(drafts) == 1 and drafts[0] not in "".join([first, *rest])
    assert "Draft complete" in rest[0]
    assert "Awaiting human review" in rest[1]
    assert "completed" in rest[-1]
    print("".join(rest))


if __name__ == "__main__":
    asyncio.run(main())
