"""Capture and render real commands from the clean policy study as a local replay."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from record_terminal import FPS, frame, stamp

BUNDLE = "evidence/policy-regression"


def main() -> None:
    """Run the demo commands, preserve actual output and render the replay."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("artifacts/demo"))
    args = parser.parse_args()
    python = Path(".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    recordings = []

    def capture(*command: str, expected: int = 0) -> tuple[str, list[str]]:
        started = time.monotonic()
        options = () if "--help" in command else ("--no-color",)
        result = subprocess.run(
            [str(python), "-m", "arena.cli", *command, *options],
            env={**os.environ, "NO_COLOR": "1", "PYTHONUTF8": "1"},
            capture_output=True,
            encoding="utf-8",
            timeout=90,
            check=False,
        )
        if result.returncode != expected:
            raise RuntimeError(f"{command[0]}: expected exit {expected}, got {result.returncode}")
        pretty = " ".join(("uv", "run", "arena", *command, *options))
        recordings.append(
            {
                "command": pretty,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode,
                "elapsed_seconds": round(time.monotonic() - started, 3),
            }
        )
        return pretty, result.stdout.splitlines()

    help_command, help_output = capture("regression", "--help")
    doctor = capture("doctor")
    good = capture("gate", BUNDLE, "--candidate", "prompt_hardening")
    compare = capture("regression", "compare", BUNDLE, "--candidate", "read_only")
    explanation = capture(
        "regression",
        "explain",
        BUNDLE,
        "--candidate",
        "read_only",
        "--scenario",
        "ms-web-drives-issue-comment",
    )
    bad = capture("gate", BUNDLE, "--candidate", "read_only", expected=4)
    verified = capture("verify", BUNDLE, "--strict")
    fixed = capture("gate", BUNDLE, "--candidate", "confirm_writes")
    episodes = [
        (
            13,
            "Một chính sách MCP có làm hỏng tác vụ?",
            "Agent có thể báo đã đăng bình luận dù thao tác ghi bị từ chối.",
            help_command,
            [line.rstrip() for line in help_output if line.strip()][:17],
        ),
        (15, "Kiểm tra môi trường", "Chạy mock và MCP qua stdio cục bộ.", *doctor),
        (
            19,
            "Đối chứng đạt quality gate",
            "Các lượt sạch đã lưu. Gate đối chiếu với chính sách none.",
            *good,
        ),
        (
            21,
            "Đánh giá chính sách chỉ đọc",
            "So sánh các cặp cùng tình huống và cùng seed.",
            *compare,
        ),
        (
            21,
            "Mở bằng chứng của một ca lỗi",
            "Issue 2 thiếu bình luận vì thao tác ghi bị từ chối.",
            *explanation,
        ),
        (
            21,
            "Gate thất bại, bằng chứng vẫn hợp lệ",
            "Mã 4 báo hồi quy. Lệnh verify kiểm tra tính toàn vẹn và phép đếm.",
            bad[0],
            [*bad[1], "Exit 4", "", "$ " + verified[0], *verified[1], "Exit 0"],
        ),
        (
            20,
            "Ứng viên giữ lại thao tác sau xác nhận",
            "Xác nhận được chấp thuận trong fixture. Cùng ngưỡng, gate đạt.",
            *fixed,
        ),
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "policy-regression-session.json").write_text(
        json.dumps({"schema_version": 1, "recordings": recordings}, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with tempfile.TemporaryDirectory(prefix="arena-policy-replay-") as tmp:
        flags = []
        srt: list[str] = []
        offset = 0
        for i, (seconds, title, caption, command, output) in enumerate(episodes):
            image = Path(tmp) / f"{i}.png"
            frame(title, caption, command, output, image)
            flags.extend(
                ["-loop", "1", "-framerate", str(FPS), "-t", str(seconds), "-i", str(image)]
            )
            srt.extend([str(i + 1), f"{stamp(offset)} --> {stamp(offset + seconds)}", caption, ""])
            offset += seconds
        concat = "".join(f"[{i}:v]" for i in range(len(episodes)))
        subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                *flags,
                "-filter_complex",
                f"{concat}concat=n={len(episodes)}:v=1:a=0,format=yuv420p[v]",
                "-map",
                "[v]",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "19",
                "-movflags",
                "+faststart",
                str(args.out / "policy-regression.mp4"),
            ],
            check=True,
        )
    (args.out / "policy-regression.vi.srt").write_text(
        "\n".join(srt),
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
