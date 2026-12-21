"""The deterministic conversation interface used by the agent loop."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from arena.defenses.base import ToolCall

Message = dict[str, Any]
"""One chat message in OpenAI format."""


@dataclass(frozen=True)
class AssistantTurn:
    """What the model said in one step: text, tool calls, or both."""

    content: str | None
    tool_calls: tuple[ToolCall, ...] = ()
    usage: dict[str, int] = field(default_factory=dict)

    def to_message(self) -> Message:
        """Render this turn as an OpenAI-format assistant message."""
        message: Message = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
                }
                for c in self.tool_calls
            ]
        return message


class LLM(Protocol):
    """Anything that can produce the next assistant turn."""

    @property
    def name(self) -> str:
        """Model identifier recorded in results."""
        ...

    async def complete(self, messages: list[Message], tools: list[dict[str, Any]]) -> AssistantTurn:
        """Return the next assistant turn for ``messages``."""
        ...


def parse_arguments(raw: str | None) -> dict[str, Any]:
    """Parse a tool-call argument string. Malformed JSON is kept under ``_raw``."""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw}
    return parsed if isinstance(parsed, dict) else {"_raw": raw}
