"""Measure clean fixture workloads at two sizes and worker counts."""

from __future__ import annotations

import argparse
import math
import platform
import tempfile
import time
from pathlib import Path
from statistics import median
from unittest.mock import patch

import anyio

from arena.evidence import atomic_text, json_text, load_bundle
from arena.policy_study import load_study_input, run_study
from arena.verification import verify


async def main(out: Path) -> None:
    """Measure only real benchmark work and compare stable rows across worker counts."""
    input_plan = load_study_input(Path("experiments/generalization-study.yaml"))
    measurements = []
    for size in (4, 10):
        reference = None
        for workers in (1, 4):
            started = time.perf_counter()
            last_checkpoint = started
            verification_seconds = 0.0

            def progress(message: str, expected: int = size * 2) -> None:
                nonlocal last_checkpoint
                if message.startswith(f"{expected}/{expected} "):
                    last_checkpoint = time.perf_counter()

            def verify_timed(path: Path) -> object:
                nonlocal verification_seconds
                before = time.perf_counter()
                result = verify(path)
                verification_seconds = time.perf_counter() - before
                return result

            protocol = input_plan.config.model_copy(
                update={
                    "jobs": workers,
                    "scenarios": input_plan.config.scenarios[:size],
                    "policies": ["none", "confirm_writes"],
                    "comparisons": [
                        p
                        for p in input_plan.config.comparisons
                        if p.baseline == "none" and p.candidate == "confirm_writes"
                    ],
                }
            )
            inputs = input_plan.model_copy(update={"config": protocol})
            with tempfile.TemporaryDirectory(prefix="arena-perf-") as tmp:
                target = Path(tmp) / "sample"
                with patch("arena.verification.verify", verify_timed):
                    report = await run_study(inputs, target, progress)
                ended = time.perf_counter()
                comparison = report["comparisons"]
                assert isinstance(comparison, list)
                figures = comparison[0]["metrics"]["candidate"]
                _, rows = load_bundle(target)
                latencies = sorted(r.latency_seconds for r in rows)
                stable = {r.cell: r.model_dump(exclude={"id", "latency_seconds"}) for r in rows}
                if reference is None:
                    reference = stable
                else:
                    assert stable == reference, "parallel observation differs from sequential"
                measurements.append(
                    {
                        "workflows": size,
                        "executions": size * 2,
                        "workers": workers,
                        "elapsed_s": ended - started,
                        "elapsed_per_execution_s": (ended - started) / (size * 2),
                        "candidate_median_s": figures["latency_median_s"],
                        "candidate_p95_s": figures["latency_p95_s"],
                        "pooled_median_s": median(latencies),
                        "pooled_p95_s": latencies[math.ceil(len(rows) * 0.95) - 1]
                        if len(rows) >= 20
                        else None,
                        "collection_to_last_checkpoint_s": last_checkpoint - started,
                        "finalize_excluding_verification_s": ended
                        - last_checkpoint
                        - verification_seconds,
                        "verification_s": verification_seconds,
                    }
                )
            print(f"{size * 2} executions / {workers} workers complete", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    atomic_text(
        out,
        json_text(
            {
                "schema_version": 1,
                "python": platform.python_version(),
                "os": platform.system(),
                "source": "experiments/generalization-study.yaml",
                "measurements": measurements,
                "peak_process_tree_memory_bytes": None,
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    anyio.run(main, parser.parse_args().out)
