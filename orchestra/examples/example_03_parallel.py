"""03 — Parallel fan-out with disjoint write-sets (3 researchers run concurrently)."""
import asyncio

from _common import log, pick_backend

from orchestra import Agent, Delta, LocalCheckpointRuntime, Parallel, State, Workflow


class ResearchState(State):
    topic: str
    web: str = ""
    code_refs: str = ""
    papers: str = ""


class WebDelta(Delta):
    writes = {"web"}
    web: str


class CodeRefDelta(Delta):
    writes = {"code_refs"}
    code_refs: str


class PapersDelta(Delta):
    writes = {"papers"}
    papers: str


async def main():
    be = pick_backend()
    wf = Workflow(ResearchState, Parallel(
        Agent("web", be, input_schema=ResearchState, output_schema=WebDelta,
              instruction="Summarise web findings on the topic."),
        Agent("code", be, input_schema=ResearchState, output_schema=CodeRefDelta,
              instruction="List relevant code/libraries for the topic."),
        Agent("papers", be, input_schema=ResearchState, output_schema=PapersDelta,
              instruction="List key papers on the topic."),
    ), runtime=LocalCheckpointRuntime("runs/ex03.json"))
    out = await wf.run(ResearchState(topic="durable agent orchestration"), on_event=log)
    print("\nweb:", out.web[:80], "\ncode_refs:", out.code_refs[:80], "\npapers:", out.papers[:80])


if __name__ == "__main__":
    asyncio.run(main())
