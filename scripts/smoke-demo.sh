#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-https://labspine.ai}"

curl -fsS "$BASE_URL/api/health" | grep -q '"ok":true'
curl -fsS -X POST "$BASE_URL/api/demo" \
  -H 'content-type: application/json' \
  -d '{"scenario":"silent_drop"}' | grep -q '"scenario":"silent_drop"'
curl -fsS "$BASE_URL/" | grep -q "LabSpine"

echo "smoke ok: $BASE_URL"
