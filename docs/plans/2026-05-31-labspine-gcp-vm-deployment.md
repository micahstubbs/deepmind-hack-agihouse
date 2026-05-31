# LabSpine GCP VM Deployment Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Make LabSpine publicly available as a live HTTPS demo at `labspine.ai` on a Google Cloud Platform VM.

**Architecture:** Deploy one small Compute Engine VM running Docker Compose. Caddy terminates TLS for `labspine.ai` and `www.labspine.ai`, serves the existing static `site/` frontend, and reverse-proxies `/api/*` to a Python web API that wraps the existing `cellforge` vertical slice. Keep the system single-VM for hackathon speed, but make the service reproducible, restartable, and easy to migrate later.

**Tech Stack:** Python 3.11+, `cellforge`, FastAPI, Uvicorn, Docker, Docker Compose, Caddy, Google Compute Engine, Spaceship DNS, `br`, `pytest`, `curl`, `gcloud`.

## Current State

- `site/` is a static LabSpine homepage with an in-browser mock diagnostic demo.
- `cellforge` is a Python package with a CLI entrypoint in `cellforge/cli.py`.
- The CLI already performs the real vertical slice: assay spec, design/repair loop, Opentrons protocol compilation, schedule, mock run, and diagnostic localization.
- There is no web server, Dockerfile, VM bootstrap script, production process supervisor, or live API contract yet.
- `labspine.ai` currently resolves through Spaceship nameservers (`launch1.spaceship.net`, `launch2.spaceship.net`) and its A records currently point to parking/launch IPs, not our GCP VM.

## Recommended Deployment Shape

Use a single Compute Engine VM, not Cloud Run or GKE, for this launch. The VM satisfies the user requirement, allows simple SSH debugging during the demo window, and avoids adding infrastructure complexity before the product surface is stable.

The live product should not be only a static page. The minimum credible public demo is:

- A polished static homepage at `/`.
- A live health endpoint at `/api/health`.
- A live demo endpoint at `/api/demo` that runs the same diagnostic scenarios as the CLI and returns structured JSON.
- A generated report/protocol artifact path, either returned inline for the demo or stored under a request-specific temp directory.
- TLS certificates issued automatically for `labspine.ai` and `www.labspine.ai`.
- A deploy script and rollback path that another engineer can run under time pressure.

## References

- Google Cloud static external IP docs: https://cloud.google.com/compute/docs/ip-addresses/reserve-static-external-ip-address
- Google Cloud firewall rule docs: https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-rules/create
- Google Cloud startup script docs: https://docs.cloud.google.com/compute/docs/instances/startup-scripts

## Task 1: Define the Public Demo API Contract

**Files:**
- Create: `docs/api/labspine-demo-api.md`
- Create: `tests/test_web_api_contract.py`

**Step 1: Write the API contract doc**

Create `docs/api/labspine-demo-api.md`:

````markdown
# LabSpine Demo API

## GET /api/health

Returns process liveness and version metadata.

Response:

```json
{
  "ok": true,
  "service": "labspine",
  "version": "0.1.0"
}
```

## POST /api/demo

Runs one supported LabSpine diagnostic scenario.

Request:

```json
{
  "scenario": "silent_drop"
}
```

Supported scenarios:

- `silent_drop`
- `wrong_id`
- `lims_reject`
- `clean`

Response:

```json
{
  "scenario": "silent_drop",
  "summary": "Sample S003 completed the cell run but never reached LIMS.",
  "finding_class": "handoff",
  "samples": [
    {
      "sample_id": "S003",
      "cell_ok": true,
      "handoff_ok": false,
      "lims_ok": false,
      "bioinformatics_ok": false,
      "landed_as": null
    }
  ],
  "artifacts": {
    "protocol": "from opentrons import protocol_api\n...",
    "report_markdown": "# cellforge run report ..."
  }
}
```

Error response:

```json
{
  "error": "unsupported scenario"
}
```
````

**Step 2: Write failing contract tests**

Create `tests/test_web_api_contract.py`:

```python
from fastapi.testclient import TestClient

from cellforge.web import app


client = TestClient(app)


def test_health_endpoint_returns_ok():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["service"] == "labspine"


def test_demo_endpoint_runs_silent_drop():
    response = client.post("/api/demo", json={"scenario": "silent_drop"})

    assert response.status_code == 200
    data = response.json()
    assert data["scenario"] == "silent_drop"
    assert data["samples"]
    assert any(sample["sample_id"] == "S003" for sample in data["samples"])
    assert "protocol" in data["artifacts"]
    assert "report_markdown" in data["artifacts"]


def test_demo_endpoint_rejects_unknown_scenario():
    response = client.post("/api/demo", json={"scenario": "bogus"})

    assert response.status_code == 400
    assert response.json()["error"] == "unsupported scenario"
```

**Step 3: Run tests to verify failure**

Run:

```bash
.venv/bin/python -m pytest tests/test_web_api_contract.py -q
```

Expected: FAIL with `ModuleNotFoundError` or import error for `cellforge.web`.

**Step 4: Commit**

```bash
git add docs/api/labspine-demo-api.md tests/test_web_api_contract.py
git commit -m "test: define LabSpine demo API contract"
```

## Task 2: Add the Python Web API

**Files:**
- Create: `cellforge/web.py`
- Modify: `pyproject.toml`
- Test: `tests/test_web_api_contract.py`

**Step 1: Add web dependencies**

Modify `pyproject.toml`:

```toml
dependencies = [
  "fastapi>=0.115",
  "uvicorn[standard]>=0.30",
]
```

If keeping the core package dependency-free is important, place these under an optional extra instead:

```toml
[project.optional-dependencies]
web = ["fastapi>=0.115", "uvicorn[standard]>=0.30"]
dev = ["pytest>=7", "httpx>=0.27"]
```

For the VM deployment, install `.[web]` or `.[web,dev]` as appropriate.

**Step 2: Implement the API**

Create `cellforge/web.py`:

```python
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.diagnostician import diagnose
from cellforge.pipeline import BreakSpec, run_cell
from cellforge.repair import design_cell


APP_VERSION = "0.1.0"
DEFAULT_ASSAY = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"

SCENARIOS = {
    "silent_drop": BreakSpec("silent_drop", "S003"),
    "wrong_id": BreakSpec("wrong_id", "S002", "S020"),
    "lims_reject": BreakSpec("lims_reject", "S001"),
    "clean": None,
}


class DemoRequest(BaseModel):
    scenario: Literal["silent_drop", "wrong_id", "lims_reject", "clean"]


app = FastAPI(title="LabSpine Demo API", version=APP_VERSION)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "labspine", "version": APP_VERSION}


@app.post("/api/demo")
def run_demo(request: DemoRequest):
    if request.scenario not in SCENARIOS:
        return JSONResponse({"error": "unsupported scenario"}, status_code=400)

    spec = AssaySpec.from_dict(__import__("json").loads(DEFAULT_ASSAY.read_text()))
    result = design_cell(spec, default_cell_instruments(), run_opentrons_sim=False)
    if not result.feasible:
        return JSONResponse(
            {
                "error": "design infeasible",
                "diagnostics": [str(d) for d in result.diagnostics if d.is_error],
            },
            status_code=500,
        )

    events = run_cell(result.model, SCENARIOS[request.scenario])
    report = diagnose(events, result.model)

    return {
        "scenario": request.scenario,
        "summary": report.summary,
        "finding_class": report.findings[0].failure_class if report.findings else "none",
        "samples": [
            {
                "sample_id": trace.sample_id,
                "cell_ok": trace.cell_ok,
                "handoff_ok": trace.handoff_ok,
                "lims_ok": trace.lims_ok,
                "bioinformatics_ok": trace.bioinformatics_ok,
                "landed_as": trace.landed_as,
            }
            for trace in report.traces
        ],
        "findings": [asdict(finding) for finding in report.findings],
        "artifacts": {
            "protocol": result.protocol_src,
            "report_markdown": _render_report_markdown(report),
        },
    }


def _render_report_markdown(report) -> str:
    lines = ["# LabSpine demo report", "", report.summary, ""]
    for finding in report.findings:
        lines.append(f"- **{finding.code}** ({finding.failure_class}): {finding.message}")
    return "\n".join(lines) + "\n"
```

Remove `TemporaryDirectory` if it remains unused after implementation. Prefer extracting shared report-rendering code from `cellforge/cli.py` only if the duplication becomes meaningful.

**Step 3: Run tests**

Run:

```bash
.venv/bin/pip install -e ".[web,dev]"
.venv/bin/python -m pytest tests/test_web_api_contract.py -q
```

Expected: PASS.

**Step 4: Run the API locally**

Run:

```bash
.venv/bin/python -m uvicorn cellforge.web:app --host 127.0.0.1 --port 8000
```

In another shell:

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -X POST http://127.0.0.1:8000/api/demo \
  -H 'content-type: application/json' \
  -d '{"scenario":"silent_drop"}'
```

Expected: health returns `"ok": true`; demo returns sample traces and artifacts.

**Step 5: Commit**

```bash
git add pyproject.toml cellforge/web.py tests/test_web_api_contract.py
git commit -m "feat: add LabSpine demo web API"
```

## Task 3: Wire the Frontend to the Live API

**Files:**
- Modify: `site/script.js`
- Modify: `site/index.html`
- Create: `tests/test_site_api_wiring.py`

**Step 1: Add a static wiring test**

Create `tests/test_site_api_wiring.py`:

```python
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
```

**Step 2: Update `site/index.html`**

Add a compact status element inside `.diagnostic-panel`:

```html
<p class="demo-status" id="demo-status" aria-live="polite">Ready</p>
```

**Step 3: Update `site/script.js`**

Keep the existing static scenario data as a fallback, but fetch live results first:

```javascript
const status = document.querySelector("#demo-status");

async function fetchLiveScenario(key) {
  const response = await fetch("/api/demo", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ scenario: key }),
  });

  if (!response.ok) {
    throw new Error(`Demo API returned ${response.status}`);
  }

  return response.json();
}

function liveScenarioToViewModel(data) {
  return {
    title: data.finding_class === "none" ? "No break detected" : data.summary,
    copy: data.summary,
    thread: buildThreadFromSamples(data.samples),
    rows: data.samples.map((sample) => [
      sample.sample_id,
      sample.cell_ok,
      sample.handoff_ok,
      sample.lims_ok,
      sample.bioinformatics_ok,
      sample.landed_as || "-",
    ]),
  };
}

async function renderScenario(key) {
  status.textContent = "Running live diagnostic...";
  try {
    const liveData = await fetchLiveScenario(key);
    renderScenarioView(liveScenarioToViewModel(liveData));
    status.textContent = "Live diagnostic complete";
  } catch (_error) {
    renderScenarioView(scenarios[key]);
    status.textContent = "Using offline demo data";
  }

  buttons.forEach((button) => {
    const isActive = button.dataset.scenario === key;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });
}
```

Refactor the current `renderScenario` body into `renderScenarioView(scenario)` so the same rendering path handles live and fallback data.

**Step 4: Run tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_site_api_wiring.py tests/test_web_api_contract.py -q
```

Expected: PASS.

**Step 5: Manual local test**

Run the API:

```bash
.venv/bin/python -m uvicorn cellforge.web:app --host 127.0.0.1 --port 8000
```

Serve the static site through a local reverse proxy or temporary dev server that routes `/api` to port 8000. If using Caddy locally after Task 4:

```bash
caddy run --config deploy/Caddyfile.local
```

Expected: clicking demo scenarios updates from the API and falls back gracefully if the API is stopped.

**Step 6: Commit**

```bash
git add site/index.html site/script.js tests/test_site_api_wiring.py
git commit -m "feat: connect LabSpine homepage to live demo API"
```

## Task 4: Containerize the App

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`
- Create: `deploy/docker-compose.yml`
- Create: `deploy/Caddyfile`
- Create: `deploy/Caddyfile.local`
- Create: `scripts/smoke-demo.sh`

**Step 1: Create `.dockerignore`**

```gitignore
.git
.beads
.venv
.pytest_cache
out
*.egg-info
.env
docs/session-summaries
```

**Step 2: Create `Dockerfile`**

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml /app/
COPY cellforge /app/cellforge
COPY fixtures /app/fixtures

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e ".[web]"

EXPOSE 8000

CMD ["uvicorn", "cellforge.web:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Step 3: Create `deploy/docker-compose.yml`**

```yaml
services:
  api:
    build:
      context: ..
      dockerfile: Dockerfile
    restart: unless-stopped
    env_file:
      - /etc/labspine/labspine.env
    expose:
      - "8000"

  caddy:
    image: caddy:2
    restart: unless-stopped
    depends_on:
      - api
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ../site:/srv/site:ro
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config

volumes:
  caddy_data:
  caddy_config:
```

**Step 4: Create `deploy/Caddyfile`**

```caddyfile
labspine.ai, www.labspine.ai {
  encode zstd gzip

  handle /api/* {
    reverse_proxy api:8000
  }

  handle {
    root * /srv/site
    try_files {path} /index.html
    file_server
  }
}
```

**Step 5: Create `deploy/Caddyfile.local`**

```caddyfile
:8080 {
  encode zstd gzip

  handle /api/* {
    reverse_proxy 127.0.0.1:8000
  }

  handle {
    root * site
    try_files {path} /index.html
    file_server
  }
}
```

**Step 6: Create `scripts/smoke-demo.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-https://labspine.ai}"

curl -fsS "$BASE_URL/api/health" | grep -q '"ok":true'
curl -fsS -X POST "$BASE_URL/api/demo" \
  -H 'content-type: application/json' \
  -d '{"scenario":"silent_drop"}' | grep -q '"scenario":"silent_drop"'
curl -fsS "$BASE_URL/" | grep -q "LabSpine"

echo "smoke ok: $BASE_URL"
```

Then run:

```bash
chmod +x scripts/smoke-demo.sh
```

**Step 7: Test containers locally**

Run:

```bash
mkdir -p /tmp/labspine-env
sudo mkdir -p /etc/labspine
printf '# local demo env\n' | sudo tee /etc/labspine/labspine.env
docker compose -f deploy/docker-compose.yml up --build
```

In another shell:

```bash
scripts/smoke-demo.sh http://localhost
```

Expected: `smoke ok: http://localhost`.

**Step 8: Commit**

```bash
git add Dockerfile .dockerignore deploy/docker-compose.yml deploy/Caddyfile deploy/Caddyfile.local scripts/smoke-demo.sh
git commit -m "build: containerize LabSpine demo"
```

## Task 5: Add VM Bootstrap and Operations Files

**Files:**
- Create: `deploy/bootstrap-vm.sh`
- Create: `deploy/labspine.env.example`
- Create: `deploy/labspine.service`
- Create: `docs/operations/labspine-vm-runbook.md`

**Step 1: Create `deploy/labspine.env.example`**

```dotenv
# Copy to /etc/labspine/labspine.env on the VM.
# Do not commit real secrets.
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
```

**Step 2: Create `deploy/bootstrap-vm.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y ca-certificates curl git gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

. /etc/os-release
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

sudo mkdir -p /opt/labspine /etc/labspine
sudo chown "$USER:$USER" /opt/labspine

if [ ! -f /etc/labspine/labspine.env ]; then
  sudo install -m 0600 /dev/null /etc/labspine/labspine.env
fi

sudo usermod -aG docker "$USER"
echo "Bootstrap complete. Log out and back in so docker group membership applies."
```

**Step 3: Create `deploy/labspine.service`**

```ini
[Unit]
Description=LabSpine Docker Compose service
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/labspine/deploy
ExecStart=/usr/bin/docker compose up -d --build
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

**Step 4: Create `docs/operations/labspine-vm-runbook.md`**

Include:

````markdown
# LabSpine VM Runbook

## Deploy

```bash
cd /opt/labspine
git fetch origin
git checkout master
git pull --ff-only
sudo systemctl restart labspine
scripts/smoke-demo.sh https://labspine.ai
```

## Logs

```bash
cd /opt/labspine/deploy
docker compose logs -f --tail=200 api
docker compose logs -f --tail=200 caddy
```

## Rollback

```bash
cd /opt/labspine
git log --oneline -10
git checkout <known-good-sha>
sudo systemctl restart labspine
scripts/smoke-demo.sh https://labspine.ai
```

## TLS

Caddy stores certificates in the `caddy_data` Docker volume. If DNS is pointed
at the VM and ports 80/443 are open, certificate issuance should be automatic.

## Secrets

Runtime secrets live in `/etc/labspine/labspine.env` with mode `0600`.
Do not copy the repository `.env` to the VM as a tracked file.
````

**Step 5: Run local validation**

Run:

```bash
shellcheck deploy/bootstrap-vm.sh scripts/smoke-demo.sh || true
.venv/bin/python -m pytest -q
```

If `shellcheck` is not installed, manually review both scripts for `set -euo pipefail`, quoting, and destructive commands.

**Step 6: Commit**

```bash
git add deploy/bootstrap-vm.sh deploy/labspine.env.example deploy/labspine.service docs/operations/labspine-vm-runbook.md
git commit -m "docs: add LabSpine VM operations runbook"
```

## Task 6: Provision the GCP VM

**Files:**
- Modify: `docs/operations/labspine-vm-runbook.md`

**Step 1: Set deployment variables locally**

```bash
export PROJECT_ID="<gcp-project-id>"
export REGION="us-west1"
export ZONE="us-west1-b"
export VM_NAME="labspine-demo-1"
export STATIC_IP_NAME="labspine-ai-ip"
export REPO_URL="https://github.com/micahstubbs/deepmind-hack-agihouse.git"
```

**Step 2: Configure gcloud**

```bash
gcloud auth login
gcloud config set project "$PROJECT_ID"
gcloud services enable compute.googleapis.com
```

**Step 3: Reserve a static regional external IP**

```bash
gcloud compute addresses create "$STATIC_IP_NAME" --region "$REGION"
gcloud compute addresses describe "$STATIC_IP_NAME" \
  --region "$REGION" \
  --format='value(address)'
```

Record the returned IP as `LABSPINE_STATIC_IP`.

**Step 4: Create firewall rules**

Use a dedicated network tag instead of broad default rules:

```bash
gcloud compute firewall-rules create labspine-allow-http \
  --allow tcp:80 \
  --source-ranges 0.0.0.0/0 \
  --target-tags labspine-web

gcloud compute firewall-rules create labspine-allow-https \
  --allow tcp:443 \
  --source-ranges 0.0.0.0/0 \
  --target-tags labspine-web
```

For SSH, prefer IAP or a narrow source range. If time is short, use the default project SSH posture temporarily and tighten after launch.

**Step 5: Create the VM**

```bash
export LABSPINE_STATIC_IP="$(gcloud compute addresses describe "$STATIC_IP_NAME" \
  --region "$REGION" \
  --format='value(address)')"

gcloud compute instances create "$VM_NAME" \
  --zone "$ZONE" \
  --machine-type e2-small \
  --boot-disk-size 20GB \
  --image-family ubuntu-2404-lts-amd64 \
  --image-project ubuntu-os-cloud \
  --address "$LABSPINE_STATIC_IP" \
  --tags labspine-web \
  --metadata enable-oslogin=TRUE
```

If Docker builds or API responses feel slow during rehearsal, recreate as `e2-medium`. Do not optimize cost before the demo is stable.

**Step 6: Update the runbook**

Add the actual values:

```markdown
## Production VM

- Project: `<gcp-project-id>`
- Zone: `us-west1-b`
- VM: `labspine-demo-1`
- Static IP: `<actual-ip>`
- Domain: `labspine.ai`
```

**Step 7: Commit**

```bash
git add docs/operations/labspine-vm-runbook.md
git commit -m "docs: record LabSpine GCP VM details"
```

## Task 7: Point `labspine.ai` at the VM

**Files:**
- Modify: `docs/operations/labspine-vm-runbook.md`

**Step 1: Confirm current DNS**

Run:

```bash
dig +short labspine.ai A
dig +short www.labspine.ai A
dig +short labspine.ai NS
```

Expected before cutover: Spaceship parking/launch IPs, not the GCP static IP.

**Step 2: Update DNS at Spaceship**

In the Spaceship DNS UI for `labspine.ai`, set:

```text
Type: A
Host: @
Value: <LABSPINE_STATIC_IP>
TTL: 300

Type: A
Host: www
Value: <LABSPINE_STATIC_IP>
TTL: 300
```

Remove or replace existing parking A records for `@` and `www`.

**Step 3: Wait for propagation**

Run until both return the GCP static IP:

```bash
dig +short labspine.ai A
dig +short www.labspine.ai A
```

**Step 4: Update the runbook**

Record:

```markdown
## DNS

- Registrar/DNS host: Spaceship
- `@` A record: `<LABSPINE_STATIC_IP>`
- `www` A record: `<LABSPINE_STATIC_IP>`
- TTL during launch: 300
```

**Step 5: Commit**

```bash
git add docs/operations/labspine-vm-runbook.md
git commit -m "docs: record LabSpine DNS cutover"
```

## Task 8: Deploy the App on the VM

**Files:**
- No repo changes required unless the deployment uncovers missing docs or scripts.

**Step 1: SSH to the VM**

```bash
gcloud compute ssh "$VM_NAME" --zone "$ZONE"
```

**Step 2: Bootstrap the VM**

On the VM:

```bash
git clone "$REPO_URL" /tmp/labspine-bootstrap
cd /tmp/labspine-bootstrap
bash deploy/bootstrap-vm.sh
```

Log out and back in so Docker group membership applies.

**Step 3: Install the app**

On the VM:

```bash
git clone "$REPO_URL" /opt/labspine
cd /opt/labspine
git checkout master
```

If the repository is private, use a deploy key or a short-lived GitHub token. Do not paste a personal token into shell history.

**Step 4: Configure secrets**

On the VM:

```bash
sudo install -m 0600 deploy/labspine.env.example /etc/labspine/labspine.env
sudoedit /etc/labspine/labspine.env
```

Set only the secrets needed for the demo. If the public demo does not call Gemini yet, leave `GEMINI_API_KEY` empty and ensure the API path does not require it.

**Step 5: Install the systemd unit**

```bash
sudo cp deploy/labspine.service /etc/systemd/system/labspine.service
sudo systemctl daemon-reload
sudo systemctl enable --now labspine
```

**Step 6: Watch startup**

```bash
cd /opt/labspine/deploy
docker compose ps
docker compose logs -f --tail=200
```

Expected: `api` and `caddy` are healthy/running; Caddy obtains certificates after DNS points to the VM.

**Step 7: Smoke test**

From a local machine:

```bash
scripts/smoke-demo.sh https://labspine.ai
scripts/smoke-demo.sh https://www.labspine.ai
```

Expected: both pass.

## Task 9: Harden for a Public Demo

**Files:**
- Modify: `docs/operations/labspine-vm-runbook.md`

**Step 1: Lock down HTTP surface**

Confirm only ports 80 and 443 are public:

```bash
gcloud compute firewall-rules list --filter='targetTags:labspine-web'
```

Expected: only `tcp:80` and `tcp:443` allow `0.0.0.0/0`.

**Step 2: Confirm SSH posture**

Use one of:

```bash
gcloud compute ssh "$VM_NAME" --zone "$ZONE" --tunnel-through-iap
```

or a narrow `tcp:22` firewall source range for known operator IPs.

**Step 3: Add basic API safety limits**

If the demo API can become expensive, add one of these before launch:

- Caddy request body limit.
- In-process scenario allowlist only.
- No arbitrary assay upload in the public endpoint.
- Timeout around the demo run.

For the first public demo, keep `/api/demo` limited to the four fixed scenarios.

**Step 4: Add monitoring**

Minimum:

```bash
gcloud monitoring uptime create labspine-ai \
  --resource-type=uptime-url \
  --hostname=labspine.ai \
  --path=/api/health
```

If the CLI form is not available in the installed SDK, create the uptime check in the Google Cloud Console and record it in the runbook.

**Step 5: Commit runbook changes**

```bash
git add docs/operations/labspine-vm-runbook.md
git commit -m "docs: add LabSpine public demo hardening checklist"
```

## Task 10: Launch Verification

**Files:**
- Create: `docs/session-summaries/labspine-ai-launch.md`

**Step 1: Run full local test suite**

```bash
.venv/bin/python -m pytest -q
```

Expected: PASS.

**Step 2: Run production smoke tests**

```bash
scripts/smoke-demo.sh https://labspine.ai
scripts/smoke-demo.sh https://www.labspine.ai
```

Expected: PASS.

**Step 3: Browser check**

Open:

```text
https://labspine.ai
https://www.labspine.ai
```

Verify:

- TLS lock is valid.
- Homepage loads without mixed content warnings.
- Scenario buttons run the live diagnostic.
- If the API is temporarily unavailable, the page falls back to offline demo data and does not look broken.
- Mobile viewport does not overlap text or controls.

**Step 4: Write launch note**

Create `docs/session-summaries/labspine-ai-launch.md`:

```markdown
# LabSpine.ai Launch Note

- Domain: https://labspine.ai
- VM: `labspine-demo-1`
- Static IP: `<actual-ip>`
- Commit deployed: `<git-sha>`
- Smoke test: PASS
- Known limitations:
  - Single VM, no load balancer.
  - Demo scenarios are allowlisted.
  - Gemini key is configured only if needed for the public path.
- Rollback commit: `<known-good-sha>`
```

**Step 5: Commit launch note**

```bash
git add docs/session-summaries/labspine-ai-launch.md
git commit -m "docs: record LabSpine.ai launch"
```

## Cutover Checklist

- GCP project selected and billing enabled.
- Compute Engine API enabled.
- Static external IP reserved.
- VM created with the static IP.
- Firewall allows 80/443 to `labspine-web` only.
- Repository cloned to `/opt/labspine`.
- `/etc/labspine/labspine.env` exists with mode `0600`.
- `labspine.service` enabled and running.
- DNS `@` and `www` A records point to the GCP static IP.
- Caddy has issued TLS certificates.
- `scripts/smoke-demo.sh https://labspine.ai` passes.
- Homepage scenario buttons exercise the live API.
- Rollback SHA recorded.

## Operational Risks

- **DNS delay:** Keep TTL at 300 during launch and do not wait until the last minute to cut over.
- **TLS issuance failure:** Caddy needs DNS pointed at the VM and inbound ports 80/443 open. Check Caddy logs first.
- **Private repo access:** Decide before VM bootstrap whether to use public clone, deploy key, or token.
- **Unbounded public execution:** Keep `/api/demo` scenario-only. Do not expose arbitrary assay JSON until there is authentication, input limits, and execution timeouts.
- **Single VM failure:** Acceptable for a hackathon demo; not acceptable for sustained production. The next step after launch is a managed load balancer or Cloud Run migration.
- **Secret handling:** Do not copy the local `.env` into git or Docker images. Keep VM secrets in `/etc/labspine/labspine.env`.

## Post-Launch Follow-Ups

- Add a `/api/version` endpoint that returns git SHA and build time.
- Add GitHub Actions to build and test the Docker image.
- Add a deploy script that SSHes to the VM and restarts the systemd service.
- Add structured JSON logs from the API.
- Add rate limiting at Caddy or move the API behind Cloud Armor if public traffic grows.
- Move to Cloud Run or a managed instance group if the demo becomes a real hosted product.

## Issue Tracking

- Epic: `deepmind-hack-agihouse-cik`
- Task 1: `deepmind-hack-agihouse-cik.1` - Define the public LabSpine demo API contract
- Task 2: `deepmind-hack-agihouse-cik.2` - Add the LabSpine Python web API
- Task 3: `deepmind-hack-agihouse-cik.3` - Wire the LabSpine frontend to the live API
- Task 4: `deepmind-hack-agihouse-cik.4` - Containerize the LabSpine app for VM deployment
- Task 5: `deepmind-hack-agihouse-cik.5` - Add VM bootstrap scripts and operations runbook
- Task 6: `deepmind-hack-agihouse-cik.6` - Provision the GCP VM and reserve static IP
- Task 7: `deepmind-hack-agihouse-cik.7` - Point labspine.ai DNS at the GCP VM
- Task 8: `deepmind-hack-agihouse-cik.8` - Deploy LabSpine on the VM and smoke test
- Task 9: `deepmind-hack-agihouse-cik.9` - Harden the public demo surface
- Task 10: `deepmind-hack-agihouse-cik.10` - Verify and record the LabSpine.ai launch
