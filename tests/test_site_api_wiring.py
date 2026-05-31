from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_static_site_calls_live_demo_api():
    script = (ROOT / "site" / "script.js").read_text()

    assert 'fetch("/api/demo"' in script
    assert "renderScenario" in script


def test_homepage_has_demo_status_region():
    html = (ROOT / "site" / "index.html").read_text()

    assert 'id="demo-status"' in html
    assert 'aria-live="polite"' in html
