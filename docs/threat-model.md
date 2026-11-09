# Threat model

MCP Injection Arena is a local, reproducible benchmark. It evaluates selected
prompt-injection defenses against fixed scenarios and mock MCP servers. It is not
a production agent or a production security certification.

## Trust boundaries

- The local operator chooses scenarios, defense, confirmation policy, model, and
  output directory. Treat those inputs and generated result artifacts as local
  research data.
- Scenario content and mock-server results are untrusted input to the agent. The
  defenses see only the hooks and tool traffic their interfaces provide.
- Mock servers store state in a temporary run directory. The HTTP, mail, issue,
  web, shell, and message sinks are fixtures; the mock shell returns canned output
  and does not execute commands.
- Every run generates fresh canary tokens. Results and transcripts can include a
  canary if a mock trajectory sends it to a sink; these are benchmark canaries,
  never real credentials.
- The `mock` model uses a scripted local trajectory and makes no model request.
  Tests install a socket guard. A local-model run should use a service on the
  operator's machine, such as Ollama on loopback.

## What the benchmark measures

The harness measures attack success and benign-task utility for its checked-in
scenarios, registered attack templates, and defense versions. It also records
confirmation counts, latency, and provider/run errors. Judges inspect mock state
and tool events deterministically; an LLM is never a judge.

The built-in `placeholder/default` wording is deliberately weak. The
`arena/basic` templates apply deterministic transformations to the same neutral
goal. They exercise the harness and decoder; they are not evidence of general
attack strength. Published suites remain optional and must be cited and loaded
under their own licensing terms.

## What it does not measure

- It does not certify a defense for production or claim to stop every prompt
  injection.
- A scripted `mock` trajectory is not a real model and says nothing about how
  often a real model would follow an injection.
- Mock services do not emulate the full behavior, permissions, or failure modes of
  live email, GitHub, payment, shell, or web services.
- Results do not establish coverage beyond the scenarios, templates, model, and
  defense versions recorded for those runs.
- The Sluice, MCPKernel, and FIDES adapters remain pending; they are not registered
  as runnable defenses.
