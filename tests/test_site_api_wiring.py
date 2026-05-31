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


def test_homepage_surfaces_live_api_health_findings_and_artifacts():
    html = (ROOT / "site" / "index.html").read_text()

    assert 'id="api-health"' in html
    assert 'id="finding-list"' in html
    assert 'id="artifact-output"' in html
    assert 'data-artifact="protocol"' in html
    assert 'data-artifact="report_markdown"' in html


def test_static_site_fetches_health_and_renders_api_artifacts():
    script = (ROOT / "site" / "script.js").read_text()

    assert 'fetch("/api/health"' in script
    assert "renderFindings" in script
    assert "renderArtifact" in script
    assert "report_markdown" in script
