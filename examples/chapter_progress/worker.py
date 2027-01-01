"""Run a chapter in a worker. A reader can disappear without closing the graph."""

import asyncio
import json
from contextlib import aclosing, closing
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from langgraph.types import Command

from app.generation.graph_events import stream_pipeline_events


@dataclass(frozen=True)
class Job:
    # Load these fields from the authorized job row, never from an SSE query.
    id: UUID
    user_id: int
    project_id: str
    chapter_number: int

    @property
    def scope(self):
        parts = [str(self.id), self.user_id, self.project_id, self.chapter_number]
        return "chapter/" + sha256(json.dumps(parts).encode()).hexdigest()

    @property
    def config(self):
        return {"configurable": {"thread_id": self.scope}}

    def check(self, state):
        for key in ("user_id", "project_id", "chapter_number"):
            if state.get(key) != getattr(self, key):
                raise PermissionError("Chapter does not belong to this job")


async def work(client, job, graph, *, initial=None, decision=None):
    """Call with initial state once, or resume a saved human review once."""
    if (initial is None) == (decision is None):
        raise ValueError("Provide initial state or a review decision")
    if initial is not None:
        job.check(initial)
        phase, value = "generate", initial
    else:
        snapshot = await graph.aget_state(job.config)
        job.check(snapshot.values)
        if snapshot.next != ("human_review",):
            raise ValueError("No pending review")
        phase, value = "review", Command(resume=decision)

    run = await asyncio.to_thread(
        client.track, "lorespring", job.id.hex, workspace=job.scope
    )
    if run.workspace != job.scope:
        raise PermissionError("Wrong chapter")
    await asyncio.to_thread(run.claim, phase)
    async with aclosing(stream_pipeline_events(graph, value, job.config)) as events:
        index = 0
        while True:
            try:
                event = await anext(events)
            except StopAsyncIteration:
                break
            except Exception:
                # Graph failure. Keep exception details out of the public stream.
                await asyncio.to_thread(run.finish, "failed", {"phase": phase})
                raise
            if event["event"] == "interrupt":
                break
            # The raw data can include the entire draft. Publish labels only.
            fields = {key: event[key] for key in ("node", "event", "status")}
            await asyncio.to_thread(
                run.emit, f"{phase}/{index}", "chapter.progress", fields
            )
            index += 1

    snapshot = await graph.aget_state(job.config)
    job.check(snapshot.values)
    if snapshot.next == ("human_review",):
        await asyncio.to_thread(
            run.emit,
            "review/pending",
            "chapter.review",
            {"status": "Awaiting human review"},
        )
    elif snapshot.next:
        raise RuntimeError("Unexpected checkpoint. Inspect the worker before retrying.")
    else:
        await asyncio.to_thread(
            run.finish, "completed", {"approved": snapshot.values.get("human_approved")}
        )


def progress(client, job, run_id, after="0"):
    """A synchronous streaming response iterator. Pass the reader's Last-Event-ID."""
    head = client.external_run(run_id)
    if head["executor"] != "lorespring" or head["workspace_ref"] != job.scope:
        raise PermissionError("Wrong chapter")
    if (
        not after.isascii()
        or not after.isdecimal()
        or int(after) > int(head["last_id"])
    ):
        raise ValueError("Invalid cursor")
    with closing(client.stream_external_run(run_id, after)) as stream:
        for event in stream:
            kind = event["type"]
            if kind in ("chapter.progress", "chapter.review"):
                fields = ("node", "event", "status")
                data = {k: event["data"][k] for k in fields if k in event["data"]}
            elif kind in ("run.completed", "run.failed", "run.cancelled"):
                data = {"status": kind.split(".")[1]}
            else:
                continue
            yield f"id: {event['id']}\ndata: {json.dumps(data)}\n\n"
