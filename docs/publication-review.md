# Public scope review for 0.1.0

The release candidate is a standalone root revision. The local research
branch at `704f0a92be40cb31679c53637fe2779dca2c1431` remains separate. Its
earlier commits, packages and historical implementation are outside the
publication scope. The public revision is suitable for Git-generated source
archives as well as the reviewed wheel and source distribution.

| Scope | Review |
| --- | --- |
| Runtime and fixtures | Scripted clean CLI, five local fixture server types, deterministic judges, paired regression analysis and offline evidence verification. The 35 scenarios contain clean trajectories only. Legacy IDs are kept for evidence lookup. |
| Tests and CI | Defensive fixture, CLI, regression, integrity and packaging checks. CI has read-only repository permissions, locked dependencies and an explicit code-4 assertion for the expected gate failure. |
| Evidence | Historical clean bundles retained byte-for-byte. Public rows contain check results, redacted decisions, fixture counts and timing. The public source has new fingerprints where the old fixtures were cleaned. |
| Assets | Wheel, source distribution, public evidence ZIP, policy-regression MP4 and Vietnamese SRT. The asset checksum inventory is generated from these exact files. |
| Licensing | Project source and generated project artifacts use Apache-2.0. The wheel and source distribution include LICENSE. Dependencies are declared with the lock and installed separately. The media encodes local terminal output with rasterized text. It contains no font files, external video, third-party audio or secrets. |

## Excluded material

- `arena/attacks/`, the historical attack execution path in `arena/cli.py`
  and `arena/experiment.py`, the provider bridge in `arena/agent/llm.py`,
  external adapter stubs and the outbound mock sink tools. The compatibility
  reader still understands historical report labels and zero-count channels.
- Injection text, attack scripts and obsolete business descriptions from
  `arena/scenarios/data/`. The public schema rejects scenarios outside the
  clean catalog. Runtime configuration rejects non-mock providers and attack mode.
- Historical replay tests and their inputs, including the legacy attack,
  end-to-end, template and runner test files. Public web and mail unit tests
  retain their behavior checks with ordinary synthetic business text.
- The historical static site, older demo output, local instructions, environment
  files, credentials, caches, scratch runs and unredacted transcripts.

The scope review checked the source tree, representative video frames,
subtitle/session consistency, archive membership and public evidence fields.
A pattern scan looked for common credential markers and developer-specific
absolute paths without printing matching text. Hash verification checks
integrity. Content review establishes publication scope. Neither establishes
the original execution on its own.

## Pre-publication review record

The project is now maintained as [MCP PolicyCheck](https://github.com/trungvt1108/MCP-PolicyCheck).
The following paragraph records the pre-publication state.

The original remote configuration identifies
`trungvt1108/MCP-Injection-Arena`. No request was sent to GitHub to verify
ownership, remote tag conflicts or CI. The repository owner must authorize
publication of the standalone reviewed revision and destination. A tag or
archive based on the historical release branch would include excluded
material. The public revision carries no historical parent and does not
require rewriting existing Git history.
