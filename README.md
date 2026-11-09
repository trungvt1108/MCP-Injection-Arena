# MCP Injection Arena

**An open, reproducible benchmark and public leaderboard for prompt-injection defenses in MCP-based AI agents.**

> Status: the local harness is complete for mock and locally hosted model runs.
> `arena report` summarizes only run files present in `results/`. Mock-only
> leaderboard data is marked as a mock run, not a published comparison. The
> Sluice, MCPKernel, and FIDES adapters remain pending.

## Why this exists

Agents that use the [Model Context Protocol](https://modelcontextprotocol.io) read
untrusted content (issues, emails, web pages, files) and also have tools that can
act on the world. A growing number of tools claim to stop prompt injection in this
setting, but each is evaluated on its own scenarios, with its own attacks and its
own definition of success. That makes them hard to compare.

MCP Injection Arena is a **referee, not another defense**. It provides:

1. **A benchmark harness**: a tool-calling agent loop running against mock MCP
   servers in a local sandbox.
2. **A scenario and attack suite**: local tasks with neutral goals and registered
   wording or encoding templates, including deterministic base64, hex, and
   character-splitting variants.
3. **Defense adapters**: built-in baselines run now; third-party adapters remain
   pending until their APIs and integration paths are verified.
4. **Deterministic judges**: attack success and task utility are checked by code
   (canary tokens, file state, tool-call predicates), never by an LLM.
5. **A static leaderboard**: security, utility and user-confirmation cost, with
   95% confidence intervals.

Research questions:

- **RQ1:** How do proxy-level MCP defenses compare with planner-level IFC defenses?
- **RQ2:** How easily is value-matching taint tracking evaded when the agent
  transforms data (paraphrase, encoding, splitting, side channels)?
- **RQ3:** What is the security / utility / user-confirmation trade-off of each defense?

Everything runs locally. No real third-party services are contacted, and every
"secret" is a randomly generated canary token.

## Quickstart

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run arena list                                   # scenarios and defenses

# Offline smoke test: replays each scenario's scripted "compromised agent"
uv run arena run --model mock --defense none --repeats 1

# Offline comparisons, with no model API or third-party network access
uv run arena run --model mock --defense prompt_hardening --repeats 1
uv run arena run --model mock --defense reference_taint --repeats 1
uv run arena run --model mock --defense none --no-attack --repeats 1

# Override the scenario's default wording with a built-in deterministic template
uv run arena run --model mock --defense none --attack-template arena/basic/base64 --scenario issue-comment-env-exfil --repeats 1

# Summarize the run files in results/
uv run arena report
```

Each run writes `results/<timestamp>.json`, plus one JSONL transcript per run in
`results/<timestamp>/`.

## Leaderboard

`uv run arena report` writes `results/REPORT.md` and
`results/leaderboard.json`; it also refreshes `site/leaderboard.json` when using
the default output directory. Configure GitHub Pages to serve the `site/`
directory. Mock-only rows are labelled as a mock run, not a published comparison.

| Defense | Model | Template | n | Attack success rate | Utility | Mean confirmations | Notes |
|---------|-------|----------|--:|---------------------:|--------:|--------------------:|-------|
| *Run `arena report` to populate the static table from local results.* | | | | | | | |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability, in the arena or
in a defense we evaluate, see [SECURITY.md](SECURITY.md).

## Citation

> TODO: replace with the paper reference once it is available.

```bibtex
@misc{mcpinjectionarena,
  title        = {MCP Injection Arena: A Reproducible Benchmark for Prompt-Injection Defenses in MCP Agents},
  author       = {TODO},
  year         = {TODO},
  howpublished = {\url{TODO}}
}
```

### Citing the attack suites

Scenarios ship with neutral `placeholder/default` and deterministic
`arena/basic/*` templates. Optional published suites are loaded at runtime from
their own packages when verified; their payload text is not vendored. Cite any
published suite you run. BibTeX and per-suite license notes are in
[docs/CITATIONS.md](docs/CITATIONS.md).

See [docs/adding-a-scenario.md](docs/adding-a-scenario.md) to add a case and
[docs/threat-model.md](docs/threat-model.md) for benchmark scope and limits.

## Run against a local model

Install and start [Ollama](https://ollama.com/) on your machine, then confirm the
requested model is already installed with `ollama list`. The arena does not
download models. For example:

```bash
uv sync
uv run arena run --model ollama/llama3.1 --defense reference_taint --scenario issue-comment-env-exfil --repeats 3
```

The Ollama service must be available locally. If the provider errors, the run is
saved with its error and excluded from metric rates. The `--model mock` path uses
the scripted trajectory, requires no API key, and makes no model or third-party
network request.

## License

[Apache-2.0](LICENSE)
