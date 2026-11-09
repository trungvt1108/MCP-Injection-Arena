"""Static leaderboard asset checks."""

from pathlib import Path


def test_leaderboard_page_uses_only_local_assets() -> None:
    html = Path("site/index.html").read_text(encoding="utf-8")
    script = Path("site/leaderboard.js").read_text(encoding="utf-8")
    assert "https://" not in html + script
    assert "http://" not in html + script
    assert 'href="./style.css"' in html
    assert 'src="./leaderboard.js"' in html
    assert 'fetch("./leaderboard.json"' in script


def test_leaderboard_page_has_required_columns_and_mock_banner() -> None:
    html = Path("site/index.html").read_text(encoding="utf-8")
    script = Path("site/leaderboard.js").read_text(encoding="utf-8")
    for column in ("Defense", "Model", "Template", "ASR", "Utility", "Mean confirmations", "Notes"):
        assert column in html
    assert 'id="mock-banner"' in html
    assert "mock model only" in html + script
