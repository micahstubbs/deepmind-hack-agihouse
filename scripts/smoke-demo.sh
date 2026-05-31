#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-https://labspine.ai}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

curl -fsS -o "$TMP_DIR/health.json" "$BASE_URL/api/health"
grep -q '"ok":true' "$TMP_DIR/health.json"
curl -fsS -X POST "$BASE_URL/api/demo" \
  -H 'content-type: application/json' \
  -d '{"scenario":"silent_drop"}' \
  -o "$TMP_DIR/demo.json"
grep -q '"scenario":"silent_drop"' "$TMP_DIR/demo.json"
curl -fsS -o "$TMP_DIR/index.html" "$BASE_URL/"
grep -q "LabSpine" "$TMP_DIR/index.html"

echo "smoke ok: $BASE_URL"
