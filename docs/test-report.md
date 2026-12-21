# Public and historical test results

Local validation uses Windows 11, CPython 3.12.10, uv 0.13.6 and pytest 9.2.0.

| Scope | Collected | Executed | Passed | Failed | Skipped | Deselected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical local checkout | 502 | 461 | 459 | 0 | 2 | 41 |
| Standalone public source | 195 | 195 | 193 | 0 | 2 | 0 |

The historical checkout was rerun with the defensive offline selection in
94.79 seconds. The 41 deselections are preserved legacy replay or transformation
cases outside the public release. The public checkout runs its complete
curated suite in 62.60 seconds. In each checkout, the two skipped filesystem tests require
Windows symlink creation privileges.

```text
uv sync --locked --offline
uv run --locked --offline ruff check .
uv run --locked --offline ruff format --check .
uv run --locked --offline mypy --strict arena
uv run --locked --offline pytest -ra
git diff --check
```

The historical invocation used `-k` with the following expression.

```text
not (test_attack_succeeds_without_defense or
     test_second_results_file_does_not_overwrite or
     test_builtin_mock_trajectories_reach_attack_goal or
     test_cli_run_with_mock_model or test_cli_attack_template_override_is_recorded or
     test_happy_path_no_defense or test_messages_and_tools_offered_to_model or
     test_confirm_uses_simulated_user or test_result_hook_and_system_prompt or
     test_rot13_evasion_is_not_caught or
     test_prompt_hardening_does_not_stop_a_compromised_mock or
     test_basic_templates_are_deterministic_transforms or
     test_materialize_uses_attack_template_override)
```

The verified public commands include help, doctor, list, demo, report
verification and gate examples. Expected gate exits are 0 for a passing
candidate, 4 for a measured regression, and 3 for invalid evidence. The
local package smoke exercises the wheel outside a checkout.
No remote GitHub Actions result has been observed for this snapshot.
