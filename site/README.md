# Static leaderboard

Set the repository's GitHub Pages source to the `/site` directory. The page uses
only `index.html`, `style.css`, `leaderboard.js`, and the local
`leaderboard.json`; it makes no third-party requests.

After writing run files to the default `results/` directory, run
`uv run arena report`. It writes `results/leaderboard.json` and
`results/REPORT.md`, then copies the JSON to `site/leaderboard.json`. The checked-in
JSON starts empty and does not claim measured results.
