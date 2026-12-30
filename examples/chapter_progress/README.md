# Close the reader while the writer is working

The chapter stream currently pulls the graph forward from the HTTP response
iterator. This example gives the worker that iterator. A reader only consumes
saved progress. You can close it after “Writing chapter” and reopen it at
“Draft complete” without writing the chapter twice.

## Run the disconnect check

From the repository root, in an isolated Python 3.12 environment with LangGraph
1.x, Pydantic 2 and the [Hexagon Python SDK 0.2.0](https://github.com/NexusFox88/Hexagon/releases/tag/sdk-v0.2.0)
installed, start a local Hexagon control plane and run:

```sh
python -m examples.chapter_progress.demo
```

The script creates a new external run. It uses a fixed draft, LoreSpring's
`human_review_node` and the existing event mapper. No model or lore service
is needed. To try reopening a PostgreSQL checkpoint, install the project's
Postgres checkpointer dependencies and set `CHAPTER_DEMO_POSTGRES` to a
**disposable** database DSN. The demo creates checkpoint tables there.
Otherwise the graph checkpoint lives in memory.

The first reader closes while the writer is blocked. The worker then reaches
human review. Its run must still be open, even if the graph's event iterator
has ended. The demo approves the fixture, reconnects with the earlier cursor
and checks the replay for a single draft, ordered IDs and no chapter text.
IDs can skip because worker claim events stay private.

## Using the worker with the chapter graph

- Create one stable job UUID when admitting a request. Keep it with the user,
  project, chapter and run ID. A server can get the latter from
  `client.track("lorespring", job.id.hex, workspace=job.scope).id`.
- After checking project ownership, call `work(client, job, graph, initial=state)`
  in a worker with `build_graph(checkpointer)` and the usual initial state.
  Use the same job and checkpoint store for the authorized review decision.
  The claim for each phase is single use.
- Recheck access before each connection. Build the job from the server's row,
  including the authenticated user's ID. Stream `progress(client, job, run_id, after)`
  as SSE with the last processed event ID or `"0"`. Never give the browser
  a control plane credential. Fetch the draft separately through an authorized
  review path.

This is an optional worker and replay example for #56. It leaves the existing
routes alone. A production queue still needs admission limits, one active job
per chapter and recovery for a worker lost between a graph checkpoint and a
progress write. Inspect both records before retrying a claimed phase.
