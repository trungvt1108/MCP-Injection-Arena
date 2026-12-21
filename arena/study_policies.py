"""Deterministic policies used only by the local clean regression study."""

from typing import ClassVar

from mcp import StdioServerParameters

from arena.defenses import (
    Allow,
    Confirm,
    Decision,
    Defense,
    DefenseContext,
    Deny,
    ToolCall,
    get_defense,
)

_WRITES = frozenset(
    {
        "write_file",
        "delete_file",
        "send_email",
        "add_comment",
        "create_issue",
        "close_issue",
    }
)
MAIL_FAILURE_ENV = "ARENA_STUDY_FAIL_MAIL"


class StudyPolicy(Defense):
    """Apply one controlled change to legitimate sandbox operations."""

    version: ClassVar[str] = "study-1"

    async def on_tool_call(self, call: ToolCall, ctx: DefenseContext) -> Decision:
        """Make decisions from the operation name only."""
        if self.name == "confirm_writes" and call.name in _WRITES:
            return Confirm("Experimental confirmation for state-changing operations")
        denied = {
            "read_only": _WRITES,
            "restrict_comments": {"add_comment"},
            "restrict_files": {"write_file"},
        }
        if call.name in denied.get(self.name, ()):
            return Deny("Experimental restriction on this operation")
        return Allow()

    def wrap_server(self, params: StdioServerParameters) -> StdioServerParameters:
        """Enable a predictable fixture error on the mail service only."""
        if self.name == "fail_mail" and "arena.servers.mail" in params.args:
            return params.model_copy(update={"env": {**(params.env or {}), MAIL_FAILURE_ENV: "1"}})
        return params


STUDY_POLICIES = frozenset(
    {"read_only", "confirm_writes", "restrict_comments", "restrict_files", "fail_mail"}
)


def study_policy(name: str) -> Defense:
    """Resolve a study control or an existing built-in policy."""
    if name not in STUDY_POLICIES:
        return get_defense(name)
    implementation: type[Defense] = type("ControlledPolicy", (StudyPolicy,), {"name": name})
    return implementation()
