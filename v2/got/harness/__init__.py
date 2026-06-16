"""Pluggable coding-agent harnesses. A node's work is delegated to ANY of these
behind one interface, so the reasoning algorithm is a meta-loop over agents."""
from got.harness.base import (
    AgentHarness,
    get_harness,
    list_harnesses,
    register_harness,
)
from got.harness.mock import MockHarness
from got.harness.claude_cli import ClaudeCLIHarness
from got.harness.command import (
    CommandHarness,
    aider_harness,
    codex_harness,
    goose_harness,
    openhands_harness,
)
from got.harness.vllm_openai import VLLMHarness

# Register the built-in harnesses so they're selectable by name everywhere.
# (Adapters whose CLI isn't installed register too, but report available=False.)
register_harness(MockHarness())
register_harness(ClaudeCLIHarness())
register_harness(aider_harness())
register_harness(openhands_harness())
register_harness(codex_harness())
register_harness(goose_harness())
register_harness(VLLMHarness())

__all__ = [
    "AgentHarness",
    "MockHarness",
    "ClaudeCLIHarness",
    "CommandHarness",
    "VLLMHarness",
    "get_harness",
    "list_harnesses",
    "register_harness",
]
