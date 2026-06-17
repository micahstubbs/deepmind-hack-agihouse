#!/usr/bin/env bash
#
# teardown-backend.sh  —  ARCHIVED, not in active scripts/ on purpose.
#
# Purpose: stop local backend processes for this project while keeping the
# static frontend (http-server on :8088) AND the GCP `mindmeld` VM running.
#
# WHY ARCHIVED / WHY IT SAVES NOTHING:
#   A cost audit (docs/investigations/gcp-cost-and-teardown-analysis.md,
#   2026-06-17) found the hackathon "backend" has ZERO standing cloud cost:
#     - GCP project sublime-meadow has exactly ONE VM (mindmeld) — a separate
#       persistent Matrix homeserver (mindmeld.now), explicitly kept UP.
#     - No Cloud Run, no Cloud SQL, no buckets, no LBs, no extra VMs/disks/IPs.
#     - The real backend was the Gemini API (per-call billing, nothing to stop)
#       plus local laptop processes (cellforge/web.py FastAPI, labspine Express,
#       stray http-servers) — all $0/mo.
#   So this script only frees laptop RAM/ports. It never touches GCP and never
#   touches mindmeld. Kept for reference / convenience, not for cost savings.
#
# Usage:
#   archive/scripts/teardown-backend.sh            # dry-run (default): list only
#   archive/scripts/teardown-backend.sh --force    # actually kill the processes
#
# It NEVER calls gcloud and NEVER stops any VM. Safe by construction.

set -euo pipefail

FORCE=0
[[ "${1:-}" == "--force" ]] && FORCE=1

# Port the static frontend is served on — this PID is ALWAYS preserved.
KEEP_FRONTEND_PORT="${KEEP_FRONTEND_PORT:-8088}"

echo "teardown-backend.sh  (mode: $([[ $FORCE -eq 1 ]] && echo FORCE || echo dry-run))"
echo "Preserving static frontend on :${KEEP_FRONTEND_PORT}; never touching GCP/mindmeld."
echo

# Resolve the PID(s) bound to the frontend port so we never kill them.
keep_pids=""
if command -v lsof >/dev/null 2>&1; then
  keep_pids="$(lsof -ti tcp:"${KEEP_FRONTEND_PORT}" 2>/dev/null || true)"
fi
echo "Frontend PID(s) to KEEP on :${KEEP_FRONTEND_PORT}: ${keep_pids:-<none found>}"
echo

is_kept() {
  local pid="$1"
  for k in $keep_pids; do [[ "$pid" == "$k" ]] && return 0; done
  return 1
}

# Local backend process signatures to stop (NOT the frontend, NOT mindmeld).
#   - uvicorn / cellforge.web : the FastAPI demo API (cellforge/web.py)
#   - tsx server.ts / node dist/server.cjs : labspine Express dev/prod server (:3000)
#   - python -m http.server   : stray static servers (e.g. :8765)
#   - http-server             : stale http-server instances (the :8088 one is kept)
patterns=(
  "uvicorn"
  "cellforge.web"
  "cellforge[/.]web"
  "tsx .*server\.ts"
  "node .*dist/server\.cjs"
  "python.* -m http\.server"
  "http-server"
)

found_any=0
for pat in "${patterns[@]}"; do
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    pid="$(awk '{print $1}' <<<"$line")"
    [[ "$pid" == "$$" ]] && continue
    if is_kept "$pid"; then
      echo "  KEEP  pid=$pid (frontend :${KEEP_FRONTEND_PORT})  ::  ${line#* }"
      continue
    fi
    found_any=1
    if [[ $FORCE -eq 1 ]]; then
      echo "  KILL  pid=$pid  ::  ${line#* }"
      kill "$pid" 2>/dev/null || true
    else
      echo "  WOULD KILL  pid=$pid  ::  ${line#* }"
    fi
  done < <(pgrep -fl "$pat" 2>/dev/null || true)
done

echo
if [[ $found_any -eq 0 ]]; then
  echo "No matching backend processes running. Nothing to do."
elif [[ $FORCE -eq 0 ]]; then
  echo "Dry-run complete. Re-run with --force to actually stop the above."
else
  echo "Done. Frontend on :${KEEP_FRONTEND_PORT} and GCP mindmeld are untouched."
fi
