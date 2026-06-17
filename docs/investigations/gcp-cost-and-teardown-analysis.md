# GCP Cost & Backend Teardown Analysis

**Date:** 2026-06-17
**Project:** `sublime-meadow` (account `micah@intentiveai.com`)
**Question:** What is running for this project, what does it cost, and what should a
"spin down the backend, keep the static frontend up" script actually do?

## TL;DR

- The hackathon **backend has zero standing cloud cost.** It was the **Gemini API**
  (per-call billing — nothing to stop) plus **local laptop processes** (FastAPI / Express /
  http-server), all $0/mo.
- GCP project `sublime-meadow` contains exactly **one VM: `mindmeld`** — a separate,
  persistent Matrix homeserver (`mindmeld.now`), **explicitly kept running.**
- Therefore a teardown script **saves nothing in the cloud.** It only frees local
  RAM/ports. The script was written and **archived** at
  `archive/scripts/teardown-backend.sh` rather than placed in active `scripts/`.

## What is actually running in GCP (verified via gcloud)

| Resource | Detail | Status |
|---|---|---|
| VM `mindmeld` | e2-small, us-west1-b | RUNNING since 2026-02-20 (~24/7) |
| Disk `mindmeld` | 50 GB pd-ssd | attached to mindmeld |
| Static IP `mindmeld-ip` | 34.187.143.79 | IN_USE (attached to running VM) |
| Cloud Run | `run.googleapis.com` disabled | none |
| Cloud SQL | `sqladmin.googleapis.com` disabled | none |
| Buckets / snapshots / forwarding-rules / custom images / GKE / Functions | — | **none** |

Commands used:

```bash
gcloud config get-value project
gcloud compute instances list
gcloud compute disks list
gcloud compute addresses list
gcloud services list --enabled
gcloud storage buckets list
gcloud compute snapshots list
gcloud compute forwarding-rules list
gcloud compute images list --no-standard-images
gcloud compute instances describe mindmeld --zone=us-west1-b
```

Enabled APIs include Maps surfaces (geocoding, places, street-view) and BigQuery —
these are **pay-per-call / pay-per-use**, not standing VMs/services, and there is no
resource to "spin down" for them.

## What it costs (us-west1, list price, 24/7)

| Item | Rate | ~Monthly |
|---|---|---|
| e2-small compute | ~$0.01675/hr | **~$12.20** (≈$8.50 with sustained-use discount) |
| 50 GB pd-ssd | $0.17/GB-mo | **$8.50** |
| Static IP (attached to a *running* VM) | free while in-use | **$0** |
| **Total — `mindmeld`** | | **~$17–21/mo** |

> These are **list-price estimates.** Exact billed dollars were not pulled here because
> the `gcloud beta billing` component is not installed (auto-install declined). For
> authoritative spend, use the Cloud Billing console or install `gcloud beta` and run
> `gcloud beta billing projects describe sublime-meadow`.

### Cost caveat if `mindmeld` were ever stopped

Stopping the VM does **not** zero the bill:

- The 50 GB pd-ssd keeps billing (~**$8.50/mo**) while the disk exists.
- The static IP flips from free to ~**$7.30/mo** — Google charges for reserved static
  IPs that are *not* attached to a *running* instance.

Full cost elimination would require **deleting** the VM, deleting the disk, and
**releasing** the static IP — not merely stopping the instance. (Out of scope: we are
keeping `mindmeld` up.)

## Decision & the archived script

Because the only billable GCP resource is `mindmeld` (kept up) and the rest of the
backend is per-call API + free local processes, the teardown script:

- lives in **`archive/scripts/teardown-backend.sh`** (reference, not active);
- **never calls gcloud** and never stops any VM — safe by construction;
- **dry-run by default**, `--force` to actually act;
- preserves the static frontend on **:8088** (resolves the bound PID via `lsof` and
  excludes it), and stops only local backend signatures: `uvicorn` / `cellforge.web`
  (FastAPI), `tsx server.ts` / `node dist/server.cjs` (labspine Express), stray
  `python -m http.server`, and stale `http-server` instances.

Net effect of running it: frees laptop RAM/ports only. **No cloud savings.**

## Related

- Memory: `backend-and-gcp-topology` (don't blindly stop `mindmeld` in teardown work).
- Script: `archive/scripts/teardown-backend.sh`.
