"""Pluggable agent backends behind one `invoke(prompt) -> text` interface."""
from orchestra.backends.base import AgentBackend, get_backend, register_backend
from orchestra.backends.agents import (
    AnthropicBackend,
    ClaudeCodeBackend,
    MockBackend,
    VLLMBackend,
)

register_backend(MockBackend())
register_backend(VLLMBackend())
register_backend(ClaudeCodeBackend())
register_backend(AnthropicBackend())

__all__ = ["AgentBackend", "get_backend", "register_backend",
           "MockBackend", "VLLMBackend", "ClaudeCodeBackend", "AnthropicBackend"]
