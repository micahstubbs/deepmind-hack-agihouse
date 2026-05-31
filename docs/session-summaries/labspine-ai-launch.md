# LabSpine.ai Launch Note

- Domain: https://labspine.ai
- Secondary host: https://www.labspine.ai
- GCP project: `micah-homepage`
- VM: `labspine-demo-1`
- Zone: `us-west1-b`
- Static IP: `34.53.53.137`
- Application/config commit deployed: `8b8e2be`
- Monitoring/runbook commit recorded: `9cb4d72`
- Public smoke test: PASS for apex and `www`
- Full local test suite: PASS, 321 tests
- Browser verification: PASS on desktop `1440x1000` and mobile `390x844`
- Uptime check: `projects/micah-homepage/uptimeCheckConfigs/labspine-ai-health-qFLSvuD1iOg`
- Rollback commit: `d9c6356`

## Known Limitations

- Single VM, no load balancer or managed instance group.
- Public API is intentionally limited to allowlisted demo scenarios.
- Repository is private, so deployment currently uses `git archive` plus
  `gcloud compute scp` rather than VM-side `git clone`.
- Gemini API key is not required for the public demo path.

## Verification Commands

```bash
.venv/bin/python -m pytest -q
scripts/smoke-demo.sh https://labspine.ai
scripts/smoke-demo.sh https://www.labspine.ai
gcloud compute ssh labspine-demo-1 --zone us-west1-b --tunnel-through-iap --command 'echo iap-ssh-ok'
```
