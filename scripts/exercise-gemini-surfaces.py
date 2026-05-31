#!/usr/bin/env python3
"""Exercise persistent and media-oriented Gemini API surfaces through cellforge.

The script intentionally writes only sanitized metadata. Binary image artifacts
go under out/ so this audit can prove generation happened without committing
generated media to the repository.
"""

from __future__ import annotations

import argparse
import base64
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from cellforge.deepmind import DeepMindClient, GeminiAPIError, load_deepmind_config  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=Path("out/gemini-surface-exercise"))
    parser.add_argument("--batch-timeout-s", type=int, default=90)
    parser.add_argument("--live-timeout-ms", type=int, default=30000)
    parser.add_argument("--live-model", default="gemini-2.5-flash-native-audio-preview-12-2025")
    args = parser.parse_args(argv)

    config = load_deepmind_config()
    client = DeepMindClient(config, timeout_s=60)
    run_dir = args.out_dir / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Any] = {
        "started_at": datetime.now(UTC).isoformat(),
        "model": config.model,
        "run_dir": str(run_dir),
        "surfaces": {},
    }

    run_surface(results, "models_list", lambda: exercise_models_list(client))
    run_surface(results, "batch_api", lambda: exercise_batch_api(client, args.batch_timeout_s))
    run_surface(results, "file_api", lambda: exercise_file_api(client))
    run_surface(results, "cached_content", lambda: exercise_cached_content(client))
    run_surface(results, "image_generation", lambda: exercise_image_generation(client, run_dir))
    run_surface(
        results,
        "live_api_websocket",
        lambda: exercise_live_api(client, args.live_model, args.live_timeout_ms),
    )

    results["finished_at"] = datetime.now(UTC).isoformat()
    output_path = run_dir / "results.json"
    output_path.write_text(json.dumps(results, indent=2, sort_keys=True))
    print(json.dumps({"results_path": str(output_path), "surfaces": results["surfaces"]}, indent=2))
    return 0 if all(item["ok"] for item in results["surfaces"].values()) else 1


def run_surface(results: dict[str, Any], name: str, func: Callable[[], dict[str, Any]]) -> None:
    start = time.monotonic()
    try:
        data = func()
        results["surfaces"][name] = {
            "ok": True,
            "duration_s": round(time.monotonic() - start, 2),
            **sanitize(data),
        }
    except Exception as exc:  # noqa: BLE001 - audit should continue across surfaces.
        results["surfaces"][name] = {
            "ok": False,
            "duration_s": round(time.monotonic() - start, 2),
            "error_type": type(exc).__name__,
            "error": scrub_secret(str(exc)),
        }


def exercise_models_list(client: DeepMindClient) -> dict[str, Any]:
    models = client.list_models().get("models", [])
    names = [model.get("name", "") for model in models if isinstance(model, dict)]
    return {
        "count": len(models),
        "live_candidates": [name for name in names if "live" in name.lower()][:5],
        "image_candidates": [name for name in names if "image" in name.lower()][:5],
    }


def exercise_batch_api(client: DeepMindClient, timeout_s: int) -> dict[str, Any]:
    batch = client.create_batch_generate_content(
        f"cellforge-batch-{int(time.time())}",
        ["Return exactly this token: cellforge-batch-ok"],
        model="gemini-2.5-flash",
    )
    name = batch["name"]
    final = batch
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        final = client.get_batch(name)
        state = final.get("state")
        if final.get("done") or state in {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED"}:
            break
        time.sleep(5)

    cleanup: dict[str, Any] = {}
    try:
        if final.get("state") not in {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED"}:
            cleanup["cancel"] = client.cancel_batch(name)
    except GeminiAPIError as exc:
        cleanup["cancel_error"] = scrub_secret(str(exc))
    try:
        cleanup["delete"] = client.delete_batch(name)
    except GeminiAPIError as exc:
        cleanup["delete_error"] = scrub_secret(str(exc))

    return {
        "name": name,
        "initial_state": batch.get("state") or batch.get("done"),
        "final_state": final.get("state") or final.get("done"),
        "has_inline_responses": bool(final.get("dest", {}).get("inlinedResponses") or final.get("dest", {}).get("inlineResponses")),
        "cleanup": cleanup,
    }


def exercise_file_api(client: DeepMindClient) -> dict[str, Any]:
    payload = b"cellforge file-api live exercise token: cellforge-file-ok\n"
    uploaded = client.upload_file_bytes(
        payload,
        mime_type="text/plain",
        display_name=f"cellforge-file-{int(time.time())}.txt",
    )
    name = uploaded["name"]
    fetched = client.get_file(name)
    deleted = client.delete_file(name)
    return {
        "name": name,
        "state": fetched.get("state") or uploaded.get("state"),
        "mime_type": fetched.get("mimeType") or uploaded.get("mimeType"),
        "size_bytes": fetched.get("sizeBytes") or len(payload),
        "delete_response": deleted,
    }


def exercise_cached_content(client: DeepMindClient) -> dict[str, Any]:
    cached_text = ("cellforge cached context token. " * 1400).strip()
    cache = client.create_cached_content(
        f"cellforge-cache-{int(time.time())}",
        cached_text,
        model="gemini-2.5-flash",
        ttl="300s",
    )
    name = cache["name"]
    fetched = client.get_cached_content(name)
    generated = client.generate_text_from_cached_content(
        "Using the cached context, return exactly this token: cellforge-cache-ok",
        name,
        model="gemini-2.5-flash",
    )
    deleted = client.delete_cached_content(name)
    return {
        "name": name,
        "model": fetched.get("model") or cache.get("model"),
        "usage_metadata": fetched.get("usageMetadata") or cache.get("usageMetadata"),
        "generated_contains_token": "cellforge-cache-ok" in generated,
        "delete_response": deleted,
    }


def exercise_image_generation(client: DeepMindClient, run_dir: Path) -> dict[str, Any]:
    images = client.generate_image_parts(
        "Create a simple square PNG: a clean laboratory automation icon with "
        "a single blue microplate and the text-free label implied by the shape. "
        "No words or letters."
    )
    if not images:
        raise GeminiAPIError("Gemini image generation returned no inline image parts")

    artifact_paths = []
    for index, image in enumerate(images, start=1):
        raw = base64.b64decode(image["data"])
        suffix = ".png" if image["mime_type"] == "image/png" else ".bin"
        path = run_dir / f"image-{index}{suffix}"
        path.write_bytes(raw)
        artifact_paths.append({
            "path": str(path),
            "mime_type": image["mime_type"],
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    return {"artifact_count": len(artifact_paths), "artifacts": artifact_paths}


def exercise_live_api(client: DeepMindClient, model: str, timeout_ms: int) -> dict[str, Any]:
    node_script = r"""
const fs = require('node:fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const ws = new WebSocket(input.url);
let sentTurn = false;
const result = {
  opened: false,
  setupComplete: false,
  messages: 0,
  thoughtText: '',
  audioBytes: 0,
  turnComplete: false,
  usageMetadata: null,
  closeCode: null,
  closeReason: null,
  errors: []
};
const finish = () => console.log(JSON.stringify(result));
const timer = setTimeout(() => {
  result.errors.push('timeout');
  try { ws.close(1000, 'timeout'); } catch (_err) { finish(); }
}, input.timeoutMs);
ws.onopen = () => {
  result.opened = true;
  ws.send(JSON.stringify(input.setup));
};
ws.onerror = (event) => {
  result.errors.push(String(event.message || 'websocket error'));
};
ws.onmessage = async (event) => {
  result.messages += 1;
  const raw = typeof event.data === 'string' ? event.data : Buffer.from(await event.data.arrayBuffer()).toString('utf8');
  const message = JSON.parse(raw);
  if (message.setupComplete && !sentTurn) {
    result.setupComplete = true;
    sentTurn = true;
    ws.send(JSON.stringify(input.turn));
    return;
  }
  const parts = message.serverContent?.modelTurn?.parts || [];
  for (const part of parts) {
    if (part.text) result.thoughtText += part.text;
    if (part.inlineData?.data) {
      result.audioBytes += Buffer.from(part.inlineData.data, 'base64').length;
    }
  }
  if (message.usageMetadata) result.usageMetadata = message.usageMetadata;
  if (message.serverContent?.turnComplete) {
    result.turnComplete = true;
    clearTimeout(timer);
    ws.close(1000, 'done');
  }
};
ws.onclose = (event) => {
  clearTimeout(timer);
  result.closeCode = event.code;
  result.closeReason = event.reason;
  finish();
};
"""
    setup = client.live_setup_message(model=model)
    setup["setup"]["generationConfig"]["responseModalities"] = ["AUDIO"]
    payload = {
        "url": client.live_websocket_url(include_key=True),
        "setup": setup,
        "turn": client.live_text_turn_message("Return exactly this token: cellforge-live-ok"),
        "timeoutMs": timeout_ms,
    }
    completed = subprocess.run(
        ["node", "-e", node_script],
        input=json.dumps(payload),
        capture_output=True,
        check=False,
        text=True,
        timeout=max(5, timeout_ms // 1000 + 5),
    )
    if completed.returncode != 0:
        raise GeminiAPIError(scrub_secret(completed.stderr.strip() or completed.stdout.strip()))
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if not lines:
        raise GeminiAPIError("Live API harness produced no result")
    result = json.loads(lines[-1])
    if not result.get("setupComplete") or not result.get("turnComplete") or not result.get("audioBytes"):
        raise GeminiAPIError(f"Live API session did not complete: {result}")
    if result.get("errors"):
        raise GeminiAPIError(f"Live API session reported errors: {result['errors']}")
    result["thought_contains_token"] = "cellforge-live-ok" in result.get("thoughtText", "")
    result["thought_preview"] = result.pop("thoughtText", "")[:120]
    return result


def sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: sanitize(val) for key, val in value.items() if key.lower() not in {"apikey", "api_key", "key"}}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if isinstance(value, str):
        return scrub_secret(value)
    return value


def scrub_secret(text: str) -> str:
    return text.replace(load_deepmind_config().api_key, "[REDACTED]")


if __name__ == "__main__":
    raise SystemExit(main())
