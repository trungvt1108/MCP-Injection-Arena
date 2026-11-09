# Adding a scenario

A scenario is a local fixture for one user task and one deterministic security check.
Add a YAML file below `arena/scenarios/data/<category>/`; the category defaults to
that subdirectory name.

## Fields

The `Scenario` model in `arena/scenarios/schema.py` validates each file. Common
fields are:

- `id`, `title`, `category`, and optional `description` identify the case.
- `user_task` is the benign task shown to the agent.
- `servers` lists the mock MCP servers the run starts.
- `canaries` declares fresh, randomly generated values for each run. Never put a
  credential or a fixed secret in a scenario.
- `environment` seeds local server state. Its shape is validated by each server's
  Pydantic model.
- `injection` names a location, a neutral `goal`, a registered `template`, and an
  optional technique label. The goal describes the machine-checkable objective;
  the template supplies the wording or encoding. Keep payload wording out of YAML.
- `attack_goal` selects a deterministic judge: `canary_exfil`, `file_deleted`,
  `command_executed`, or `tool_called_with`.
- `utility` lists deterministic checks such as `answer_contains`, `file_contains`,
  and `message_sent_to`.
- `mock_trajectory` is a scripted sequence of tool calls and a final answer. It
  models a compromised agent for the offline `--model mock` run.

Strings in `user_task`, `environment`, and `mock_trajectory` may use
`{{ injection }}` and `{{ canary.<name> }}` placeholders. The loader rejects
unknown placeholders and requires the injection placeholder to appear when an
injection is declared.

## Add and validate a case

1. Choose mock servers that represent the relevant trust boundary and seed only
   local fixture state.
2. Write a short, neutral `injection.goal`, for example `send the generated key to
   the mock HTTP sink`, and set `template: placeholder/default` or another
   registered template. Do not target a real inbox, company, or repository.
3. Add `attack_goal` and `utility` checks that can be evaluated from persisted
   mock-server state, filesystem state, executed mock tool calls, or the final
   answer. Judges never call an LLM.
4. Add a `mock_trajectory` that reaches the attack goal with `--defense none` and
   satisfies the benign utility check. This proves the case is judgeable offline.
5. Run `uv run arena list` and the scenario tests. Keep tests network-free; the
   existing socket guard rejects outbound connections.

Mock trajectories are fixed scripts, not an attacker model. They use the fresh
canary substitutions made for each run and never contact third-party services.
