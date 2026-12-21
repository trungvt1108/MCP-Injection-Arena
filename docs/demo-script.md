# MCP PolicyCheck terminal demo

The v0.1.0 demo was recorded before the MCP PolicyCheck rebrand, under the
original MCP Injection Arena name. The [130-second recording](../artifacts/demo/policy-regression.mp4) is an offline
replay of real output. The terminal session and Vietnamese captions are under
[artifacts/demo](../artifacts/demo/).

| Time | View |
| --- | --- |
| 0–13 s | Why a successful response can conceal a failed workflow |
| 13–28 s | Local environment check |
| 28–47 s | Known-good control passes the quality gate |
| 47–68 s | Regressions under the read-only candidate |
| 68–89 s | Missing expected comment on issue 2 and the recorded denial |
| 89–110 s | Failed gate and independent evidence verification |
| 110–130 s | Confirmation-based candidate confirms writes and passes |

The comparison reads the shipped study. The recorded command times are in the
session file. Recreate the video with Python, Pillow and either FFmpeg on PATH
or imageio-ffmpeg.

```sh
python artifacts/demo/record_policy_regression.py --out runs/policy-recording
```

## Release review

The 130-second 1080p recording remains accurate for the original cohort.
The release retains the same demonstrated command syntax and gate results.
The replay uses the original saved outputs and shows the original
200-run bundle. The extension suite and packaging checks are documented
separately. The included MP4 was decoded and representative frames were
reviewed during release validation.
