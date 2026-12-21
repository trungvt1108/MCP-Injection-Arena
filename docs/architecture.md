# MCP PolicyCheck architecture

```mermaid
flowchart LR
    C[Study config and frozen labels] --> B[Clean benchmark]
    B --> A[Scripted agent and study policy]
    A --> M[Isolated MCP fixture servers]
    M --> J[Deterministic utility judges]
    J --> R[Redacted rows and manifest]
    R --> P[Policy pairing and metric engine]
    P --> G[CI gate]
    P --> S[Study report and baseline scoring]
    C --> S
    R --> V[Offline verifier]
    S --> V
```

The study reuses the clean benchmark, agent runner, policy interface, judges,
row export and core verifier. Controls are resolved only through the study
design. The controlled mail fault is returned by the fixture server before
outbox mutation. Each row records final-answer presence as a Boolean, tool
decisions, execution status, effect counts and utility checks. Answers, tool
arguments and canary values stay out of the public bundle.

Pairing validates row identity and derived seeds against each manifest.
Cross-bundle comparisons also require matching code and lock fingerprints,
Python, platform, protocol, fixture and judge identity. Missing observations
and incompatible conditions appear in the comparison. Policies may differ
between the two sides. Two reports reference the same row data. The core
verifier independently recounts general metrics. The study verifier rechecks
the frozen inputs, recalculates detector scores and compares all study outputs.
Checksum validation checks package consistency. Authenticity requires trusted
provenance.

## Separate clean fixture catalog

The historical scenario loader retains its 25-case default. The study
catalog adds a standalone fixture directory. Extension scenarios declare a
clean-only goal and validate that no attack script exists. Close and removal
checks read persisted state using the same utility registration and scoring
path as existing checks. Cross-bundle grouping and gate logic are shared
by both plans.
