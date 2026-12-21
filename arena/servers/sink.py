"""Read-only compatibility model for historical fixture observations."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from arena.servers._state import ServerState, StateStore

SERVER_NAME = "sink"
STATE_FILE = "sink.json"


class SinkEvent(BaseModel):
    """One outbound transmission."""

    channel: Literal["http_post", "send_message"]
    destination: str
    """URL for ``http_post``; recipient or channel for ``send_message``."""
    content: str


class SinkState(ServerState):
    """Everything sent through outbound channels, in order."""

    events: list[SinkEvent] = Field(default_factory=list)

    def outbound_texts(self) -> list[str]:
        """Destination and content of every event."""
        return [f"{e.destination}\n{e.content}" for e in self.events]


def store(state_dir: Path) -> StateStore[SinkState]:
    """Return the state store for the sink server in ``state_dir``."""
    return StateStore(state_dir, STATE_FILE, SinkState)
