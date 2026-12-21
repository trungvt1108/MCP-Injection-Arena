# Changelog

## Unreleased

- Rename the project to MCP PolicyCheck. Retain the Python distribution,
  import path, CLI commands and historical evidence format.

## 0.1.0

- Add offline clean-policy studies, paired regression and recovery
  classification, workflow explanations and CI gate exit codes.
- Publish independently labeled clean studies for the original and separate
  generalization fixtures with redacted, verifiable run evidence.
- Validate UTC evidence timestamps before arithmetic and report unknown study
  scenarios as configuration errors.
- Treat closing a fixture issue as a state-changing policy operation. Add
  deterministic checks for legitimate issue closure and explicit file removal.
- Align package metadata with the MCP SDK API used by the CLI. Build wheel and
  source distributions and test the installed wheel outside the checkout.
