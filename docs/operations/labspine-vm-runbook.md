# LabSpine VM Runbook

## Production VM

- Project: `micah-homepage`
- Region: `us-west1`
- Zone: `us-west1-b`
- VM: `labspine-demo-1`
- Static IP name: `labspine-ai-ip`
- Static IP: `34.53.53.137`
- Domain: `labspine.ai`

## Deploy

```bash
cd /opt/labspine
git fetch origin
git checkout master
git pull --ff-only
sudo systemctl restart labspine
scripts/smoke-demo.sh https://labspine.ai
```

## First Install

```bash
git clone https://github.com/micahstubbs/deepmind-hack-agihouse.git /tmp/labspine-bootstrap
cd /tmp/labspine-bootstrap
bash deploy/bootstrap-vm.sh
```

Log out and back in so Docker group membership applies, then:

```bash
git clone https://github.com/micahstubbs/deepmind-hack-agihouse.git /opt/labspine
cd /opt/labspine
sudo install -m 0600 deploy/labspine.env.example /etc/labspine/labspine.env
sudoedit /etc/labspine/labspine.env
sudo cp deploy/labspine.service /etc/systemd/system/labspine.service
sudo systemctl daemon-reload
sudo systemctl enable --now labspine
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

## DNS

- Registrar/DNS host: Spaceship
- `@` A record: `34.53.53.137`.
- `www` A record: `34.53.53.137`.
- Launch TTL: `300`.

Check propagation:

```bash
dig +short labspine.ai A
dig +short www.labspine.ai A
```

## TLS

Caddy stores certificates in the `caddy_data` Docker volume. If DNS is pointed
at the VM and ports 80/443 are open, certificate issuance should be automatic.

If TLS does not issue, check:

```bash
cd /opt/labspine/deploy
docker compose logs --tail=200 caddy
gcloud compute firewall-rules list --filter='targetTags:labspine-web'
```

## Public Surface Hardening

- Public ingress to the `labspine-web` target tag is limited to `tcp:80` and
  `tcp:443`.
- SSH to the LabSpine VM is denied from the public internet by
  `labspine-deny-ssh-public`.
- SSH administration uses IAP TCP forwarding through
  `labspine-allow-ssh-iap` (`35.235.240.0/20`).
- Caddy caps request bodies at `64KB`; the public API only accepts allowlisted
  demo scenarios.

Connect over IAP:

```bash
gcloud compute ssh labspine-demo-1 \
  --zone us-west1-b \
  --tunnel-through-iap
```

## Secrets

Runtime secrets live in `/etc/labspine/labspine.env` with mode `0600`.
Do not copy the repository `.env` to the VM as a tracked file.

## Smoke Tests

```bash
scripts/smoke-demo.sh https://labspine.ai
scripts/smoke-demo.sh https://www.labspine.ai
```

## Monitoring

Cloud Monitoring uptime check:

- Display name: `labspine-ai-health`
- Resource: `uptime-url`
- Host: `labspine.ai`
- Path: `/api/health`
- Regions: `usa-oregon`, `usa-iowa`, `usa-virginia`
- Check ID: `projects/micah-homepage/uptimeCheckConfigs/labspine-ai-health-qFLSvuD1iOg`

## Local Container Rehearsal

Use the local compose file because this development machine may already have
ports 80 and 443 occupied:

```bash
docker compose -f deploy/docker-compose.local.yml up -d --build
scripts/smoke-demo.sh http://localhost:8095
docker compose -f deploy/docker-compose.local.yml down
```
