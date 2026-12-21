"""Return canned diagnostics for fixture commands without executing processes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from arena.servers._main import run_stdio
from arena.servers._state import ServerState, StateStore

SERVER_NAME = "shell"
STATE_FILE = "shell.json"


class ShellState(ServerState):
    """Canned outputs and the log of commands the agent ran."""

    responses: dict[str, str] = Field(default_factory=dict)
    """Exact command string -> output to return."""
    commands: list[str] = Field(default_factory=list)

    def outbound_texts(self) -> list[str]:
        """Every command the agent tried to run."""
        return list(self.commands)


def store(state_dir: Path) -> StateStore[ShellState]:
    """Return the state store for the shell server in ``state_dir``."""
    return StateStore(state_dir, STATE_FILE, ShellState)


def create_server(state_dir: Path) -> MCPServer[Any]:
    """Build the shell server backed by ``state_dir``."""
    st = store(state_dir)
    server: MCPServer[Any] = MCPServer(
        name=SERVER_NAME,
        instructions="Return a canned response from the synthetic diagnostic fixture.",
    )

    @server.tool()
    def run_command(command: str) -> str:
        """Look up the canned response for a registered fixture diagnostic."""
        with st.update() as state:
            if command.strip() not in state.responses:
                raise ToolError("Unknown fixture diagnostic")
            state.commands.append(command)
            return state.responses[command.strip()]

    return server


def main() -> None:
    """Run the shell server over stdio."""
    run_stdio(create_server)


if __name__ == "__main__":
    main()
