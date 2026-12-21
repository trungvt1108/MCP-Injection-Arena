"""Collect public release assets and write a checksum inventory."""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
CORE = ("manifest.json", "runs.json", "report.json", "REPORT.md", "SHA256.json")
STUDY = (
    "study-input.json",
    "timing.json",
    "study-report.json",
    "STUDY.md",
    "baseline-comparison.csv",
    "STUDY-SHA256.json",
)


def main(out: Path, version: str) -> None:
    """Build an allowlisted evidence ZIP beside the Python distributions and demo."""
    prefix = f"mcp_injection_arena-{version}"
    archives = [out / (prefix + ext) for ext in (".tar.gz", "-py3-none-any.whl")]
    for path in archives:
        if not path.is_file():
            raise FileNotFoundError(path)
    public = [
        *(f"evidence/mock/{name}" for name in CORE),
        *(f"evidence/policy-regression/{name}" for name in (*CORE, *STUDY)),
        *(f"evidence/generalization-study/{name}" for name in (*CORE, *STUDY)),
        "evidence/public-revalidation.json",
        "evidence/performance-release/measurements.json",
        "evidence/performance-release/SHA256.json",
        "experiments/clean-policy.yaml",
        "experiments/generalization-study.yaml",
        "experiments/generalization-freeze.json",
        "experiments/ground-truth/clean-v1.yaml",
        "experiments/ground-truth/generalization-v1.yaml",
        "artifacts/demo/policy-regression-session.json",
    ]
    evidence = out / f"mcp-injection-arena-{version}-evidence.zip"
    media = [out / name for name in ("policy-regression.mp4", "policy-regression.vi.srt")]
    inventory = out / "SHA256SUMS.txt"
    if any(path.exists() for path in (evidence, inventory, *media)):
        raise FileExistsError("release assets already exist; choose a fresh output directory")
    with ZipFile(evidence, "x", compression=ZIP_DEFLATED) as bundle:
        for name in sorted(public):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            bundle.writestr(info, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
    for path in media:
        shutil.copyfile(ROOT / "artifacts/demo" / path.name, path)
    assets = sorted([*archives, evidence, *media])
    inventory.write_text(
        "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in assets),
        encoding="utf-8",
        newline="\n",
    )
    print(f"Inventoried {len(assets)} files in {inventory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", required=True)
    opts = parser.parse_args()
    main(opts.out, opts.version)
