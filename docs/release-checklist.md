# Release checklist for 0.1.0

- [x] Audit project scope, documentation, staged paths and local private data.
- [x] Confirm package and CLI version 0.1.0 and compatible lock metadata.
- [x] Verify the historical 75-run and 200-run bundles.
- [x] Reproduce the original 200 clean runs and compare stable observations.
- [x] Freeze, execute and verify the separate 80-run generalization study.
- [x] Re-execute both studies with the clean public runtime and match 280 stable rows.
- [x] Check measured gate PASS, FAIL and invalid-evidence exit statuses.
- [x] Run Ruff, strict mypy, Git diff checks and offline release test selection.
- [x] Measure two clean workloads at two worker counts.
- [x] Build wheel and sdist and exercise the wheel in a fresh environment.
- [x] Review the demo, docs, experimental scope and public evidence.
- [x] Assemble the ignored local release assets and checksum inventory.
- [x] Run the complete curated public suite. The separate historical run deselected 41 out-of-scope cases.
- [ ] Execute remote GitHub Actions on the reviewed release revision.
- [ ] Push an authorized branch, tag and publish the release after review.

## Artifact placement

Public evidence bundles, frozen inputs, source, tests, docs and the recording
are suitable for the repository. Raw transcripts, environments, build caches
and generated distribution archives belong in ignored directories. The wheel
includes runtime code and packaged fixtures. The source distribution adds
source tests, study inputs, documentation and public evidence. Video assets
are delivered separately.

In an empty output directory, build and inventory release assets.

```sh
uv build --offline --out-dir dist
uv run --locked --offline python scripts/build_release_assets.py --out dist --version 0.1.0
```

The inventory covers the Python wheel, sdist, evidence ZIP, MP4 and subtitles.
The bundle hashes and asset hashes verify consistency. Review trusted
provenance separately. The release team needs explicit authorization before
uploading these assets or publishing to GitHub or PyPI.
