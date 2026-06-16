"""Agent — a backend wrapper that declares typed input/output schemas and a context
strategy. Runs as a durable leaf: on replay a checkpointed result is returned without
re-invoking the LLM. Same protocol as a Pattern (Composite), so they nest freely.
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Optional

from orchestra.backends.base import AgentBackend
from orchestra.context import ContextStrategy
from orchestra.runtime import RunContext
from orchestra.state import Delta, State

_JSON = re.compile(r"\{.*\}", re.DOTALL)


class Agent:
    def __init__(self, name: str, backend: AgentBackend, *, input_schema: type,
                 output_schema: type, instruction: str = "",
                 context: Optional[ContextStrategy] = None):
        if not (isinstance(input_schema, type) and issubclass(input_schema, State)):
            raise TypeError(f"{name}: input_schema must be a State subclass")
        if not (isinstance(output_schema, type) and issubclass(output_schema, Delta)):
            raise TypeError(f"{name}: output_schema must be a Delta subclass")
        self.name = name
        self.backend = backend
        self.input_schema = input_schema
        self.output_schema = output_schema
        self.instruction = instruction
        self.context = context or ContextStrategy.priority()

    def write_set(self) -> set[str]:
        return set(self.output_schema.writes)

    def _parse(self, text: str) -> Delta:
        body = text or ""
        m = _JSON.search(body)
        data = {}
        if m:
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                data = {}
        # Per-field fallback: recover declared fields from malformed/truncated/fenced JSON
        # (e.g. a long value hits the token limit before the closing brace). The first
        # fields are still present in the prefix, so a key-scoped regex rescues them.
        for k in self.output_schema.writes:
            if k in data:
                continue
            sm = re.search(r'"%s"\s*:\s*"((?:[^"\\]|\\.)*)"' % re.escape(k), body)
            if sm:
                data[k] = sm.group(1)
                continue
            nm = re.search(r'"%s"\s*:\s*(true|false|-?\d+(?:\.\d+)?)' % re.escape(k), body, re.I)
            if not nm:
                # unterminated trailing string (response truncated mid-value): grab the rest
                tm = re.search(r'"%s"\s*:\s*"(.*)$' % re.escape(k), body, re.DOTALL)
                if tm:
                    data[k] = tm.group(1)
                    continue
                # plain (non-JSON) "key: value" the model sometimes emits despite the schema
                pm = re.search(r'(?im)^\s*%s\s*[:=]\s*(.+)' % re.escape(k), body)
                if pm:
                    data[k] = pm.group(1).strip().rstrip('",')
                    continue
            if nm:
                v = nm.group(1).lower()
                data[k] = (True if v == "true" else False if v == "false"
                           else float(v) if "." in v else int(v))
        kept = {k: data[k] for k in self.output_schema.writes if k in data}
        return self.output_schema(**kept)

    async def run(self, state: State, ctx: RunContext) -> State:
        cached = ctx.runtime.cached(ctx.path)
        if cached is not None:
            ctx.ledger.append(ctx.path, cached)
            ctx.emit("resume", f"{self.name} (cached) @ {ctx.path}")
            return state.apply(cached)
        ctx.emit("agent", f"invoke {self.name} @ {ctx.path}")
        prompt = self.context.build(state, self.output_schema, self.instruction)
        text = await asyncio.to_thread(
            self.backend.invoke, prompt, output_schema=self.output_schema)
        delta = self._parse(text)
        ctx.commit(delta)
        ctx.emit("checkpoint", f"{self.name} -> ledger")
        return state.apply(delta)
