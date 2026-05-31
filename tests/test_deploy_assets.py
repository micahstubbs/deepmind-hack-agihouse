from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_runs_labspine_web_api():
    dockerfile = (ROOT / "Dockerfile").read_text()

    assert 'pip install --no-cache-dir -e ".[web]"' in dockerfile
    assert 'uvicorn", "cellforge.web:app"' in dockerfile


def test_compose_fronts_api_with_caddy():
    compose = (ROOT / "deploy" / "docker-compose.yml").read_text()
    local_compose = (ROOT / "deploy" / "docker-compose.local.yml").read_text()
    caddyfile = (ROOT / "deploy" / "Caddyfile").read_text()

    assert "api:" in compose
    assert "caddy:" in compose
    assert "80:80" in compose
    assert "443:443" in compose
    assert "reverse_proxy api:8000" in caddyfile
    assert "labspine.ai, www.labspine.ai" in caddyfile
    assert "max_size 64KB" in caddyfile
    assert "8095:80" in local_compose


def test_smoke_script_checks_site_health_and_demo():
    smoke = (ROOT / "scripts" / "smoke-demo.sh").read_text()

    assert "/api/health" in smoke
    assert "/api/demo" in smoke
    assert "LabSpine" in smoke
    assert "| grep -q" not in smoke


def test_vm_bootstrap_and_runbook_exist():
    bootstrap = (ROOT / "deploy" / "bootstrap-vm.sh").read_text()
    service = (ROOT / "deploy" / "labspine.service").read_text()
    env_example = (ROOT / "deploy" / "labspine.env.example").read_text()
    runbook = (ROOT / "docs" / "operations" / "labspine-vm-runbook.md").read_text()

    assert "docker-ce" in bootstrap
    assert "/opt/labspine" in bootstrap
    assert "docker compose up -d --build" in service
    assert "GEMINI_MODEL=gemini-2.5-flash" in env_example
    assert "scripts/smoke-demo.sh https://labspine.ai" in runbook
