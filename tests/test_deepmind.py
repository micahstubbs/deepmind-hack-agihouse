"""Tests for the env-backed Google DeepMind/Gemini API client."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.error import HTTPError

import pytest

import cellforge.deepmind as deepmind_module
from cellforge.deepmind import (
    DeepMindClient,
    DeepMindConfigError,
    GeminiAPIError,
    load_deepmind_config,
)


class _FakeResponse:
    def __init__(self, payload: dict | str, headers: dict | None = None, status: int = 200):
        self.payload = payload
        self.headers = headers or {}
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def read(self) -> bytes:
        if isinstance(self.payload, str):
            return self.payload.encode("utf-8")
        return json.dumps(self.payload).encode("utf-8")


def test_load_deepmind_config_reads_gemini_key_from_dotenv(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# local secrets\n"
        "GCP_LAB_ACCOUNT=devstar@example.com\n"
        "GEMINI_API_KEY=dotenv-key\n"
        "GEMINI_MODEL=gemini-test-model\n"
    )

    config = load_deepmind_config(environ={}, dotenv_path=env_file)

    assert config.api_key == "dotenv-key"
    assert config.model == "gemini-test-model"


def test_load_deepmind_config_prefers_process_env_over_dotenv(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_API_KEY=dotenv-key\n")

    config = load_deepmind_config(
        environ={"GOOGLE_API_KEY": "process-key"},
        dotenv_path=env_file,
    )

    assert config.api_key == "process-key"


def test_load_deepmind_config_errors_without_api_key(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("GCP_LAB_ACCOUNT=devstar@example.com\n")

    with pytest.raises(DeepMindConfigError, match="GEMINI_API_KEY"):
        load_deepmind_config(environ={}, dotenv_path=env_file)


def test_generate_text_posts_to_generate_content_with_api_key_header():
    seen = {}

    def fake_transport(request, timeout):
        seen["url"] = request.full_url
        seen["headers"] = dict(request.header_items())
        seen["body"] = json.loads(request.data.decode("utf-8"))
        seen["timeout"] = timeout
        return _FakeResponse({
            "candidates": [
                {"content": {"parts": [{"text": "cellforge-deepmind-ok"}]}}
            ]
        })

    client = DeepMindClient.from_values(
        api_key="secret-key",
        model="gemini-test-model",
        transport=fake_transport,
        timeout_s=7,
    )

    assert client.generate_text("Return exactly ok") == "cellforge-deepmind-ok"
    assert seen["url"].endswith("/models/gemini-test-model:generateContent")
    assert seen["headers"]["X-goog-api-key"] == "secret-key"
    assert seen["headers"]["Content-type"] == "application/json"
    assert seen["body"]["contents"] == [
        {"role": "user", "parts": [{"text": "Return exactly ok"}]}
    ]
    assert seen["timeout"] == 7


def test_generate_text_raises_clear_error_for_http_failure():
    def fake_transport(_request, _timeout):
        raise HTTPError(
            url="https://example.test",
            code=403,
            msg="Forbidden",
            hdrs={},
            fp=_FakeErrorBody({"error": {"message": "API key invalid"}}),
        )

    client = DeepMindClient.from_values(api_key="bad-key", transport=fake_transport)

    with pytest.raises(GeminiAPIError, match="403.*API key invalid"):
        client.generate_text("hello")


def test_default_transport_passes_timeout_as_keyword(monkeypatch):
    seen = {}

    def fake_urlopen(request, *, timeout):
        seen["request"] = request
        seen["timeout"] = timeout
        return _FakeResponse({
            "candidates": [
                {"content": {"parts": [{"text": "cellforge-deepmind-ok"}]}}
            ]
        })

    monkeypatch.setattr(deepmind_module, "urlopen", fake_urlopen)

    client = DeepMindClient.from_values(api_key="secret-key", timeout_s=11)

    assert client.generate_text("hello") == "cellforge-deepmind-ok"
    assert seen["timeout"] == 11
    assert seen["request"].data


def test_count_tokens_posts_to_count_tokens_endpoint():
    seen = {}

    def fake_transport(request, _timeout):
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse({"totalTokens": 12})

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    assert client.count_tokens("count this") == {"totalTokens": 12}
    assert seen["url"].endswith("/models/gemini-2.5-flash:countTokens")
    assert seen["body"]["contents"][0]["parts"][0]["text"] == "count this"


def test_stream_generate_text_parses_sse_chunks():
    def fake_transport(_request, _timeout):
        return _FakeResponse(
            'data: {"candidates":[{"content":{"parts":[{"text":"stream-"}]}}]}\n\n'
            'data: {"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}\n\n',
            headers={"content-type": "text/event-stream"},
        )

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    assert client.stream_generate_text("hello") == {
        "event_count": 2,
        "text": "stream-ok",
    }


def test_interaction_text_reads_steps_model_output_shape():
    def fake_transport(_request, _timeout):
        return _FakeResponse({
            "status": "completed",
            "steps": [
                {"type": "thought"},
                {"type": "model_output", "content": [{"type": "text", "text": "interactions-ok"}]},
            ],
            "usage": {"total_tokens": 42},
        })

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    result = client.create_interaction("Reply ok")
    assert result["text"] == "interactions-ok"
    assert result["usage"]["total_tokens"] == 42


def test_batch_create_and_delete_use_batch_endpoints():
    calls = []

    def fake_transport(request, _timeout):
        calls.append((request.get_method(), request.full_url, request.data))
        if request.get_method() == "POST":
            return _FakeResponse({"name": "batches/abc123", "done": False})
        return _FakeResponse({})

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    batch = client.create_batch_generate_content(
        "batch-test",
        ["Reply batch-ok"],
        model="gemini-2.5-flash",
    )
    deleted = client.delete_batch(batch["name"])

    assert batch["name"] == "batches/abc123"
    assert deleted == {}
    assert calls[0][0] == "POST"
    assert calls[0][1].endswith("/models/gemini-2.5-flash:batchGenerateContent")
    body = json.loads(calls[0][2].decode("utf-8"))
    assert body["batch"]["display_name"] == "batch-test"
    assert body["batch"]["input_config"]["requests"]["requests"][0]["request"]["contents"][0]["parts"][0]["text"] == "Reply batch-ok"
    assert calls[1][0] == "DELETE"
    assert calls[1][1].endswith("/batches/abc123")


def test_upload_file_bytes_uses_resumable_upload_then_delete():
    calls = []

    def fake_transport(request, _timeout):
        calls.append((request.get_method(), request.full_url, dict(request.header_items()), request.data))
        if "upload/v1beta/files" in request.full_url:
            return _FakeResponse({}, headers={"x-goog-upload-url": "https://upload.example/session"})
        if request.full_url == "https://upload.example/session":
            return _FakeResponse({
                "file": {
                    "name": "files/file123",
                    "uri": "https://generativelanguage.googleapis.com/v1beta/files/file123",
                    "mimeType": "text/plain",
                    "state": "ACTIVE",
                }
            })
        return _FakeResponse({})

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    file_info = client.upload_file_bytes(
        b"hello from cellforge",
        mime_type="text/plain",
        display_name="cellforge-upload-test.txt",
    )
    deleted = client.delete_file(file_info["name"])

    assert file_info["name"] == "files/file123"
    assert deleted == {}
    assert calls[0][2]["X-goog-upload-protocol"] == "resumable"
    assert calls[0][2]["X-goog-upload-command"] == "start"
    assert calls[1][1] == "https://upload.example/session"
    assert calls[1][2]["X-goog-upload-command"] == "upload, finalize"
    assert calls[2][0] == "DELETE"
    assert calls[2][1].endswith("/files/file123")


def test_cached_content_create_and_delete():
    calls = []

    def fake_transport(request, _timeout):
        calls.append((request.get_method(), request.full_url, request.data))
        if request.get_method() == "POST":
            return _FakeResponse({"name": "cachedContents/cache123", "model": "models/gemini-2.5-flash"})
        return _FakeResponse({})

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    cache = client.create_cached_content(
        "cache-test",
        "This is cached context.",
        model="gemini-2.5-flash",
        ttl="300s",
    )
    deleted = client.delete_cached_content(cache["name"])

    assert cache["name"] == "cachedContents/cache123"
    body = json.loads(calls[0][2].decode("utf-8"))
    assert body["displayName"] == "cache-test"
    assert body["model"] == "models/gemini-2.5-flash"
    assert body["ttl"] == "300s"
    assert deleted == {}
    assert calls[1][0] == "DELETE"
    assert calls[1][1].endswith("/cachedContents/cache123")


def test_generate_image_returns_inline_image_parts():
    def fake_transport(_request, _timeout):
        return _FakeResponse({
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "created"},
                            {"inlineData": {"mimeType": "image/png", "data": "aW1hZ2U="}},
                        ]
                    }
                }
            ]
        })

    client = DeepMindClient.from_values(api_key="secret-key", transport=fake_transport)

    images = client.generate_image_parts("draw a blue square")
    assert images == [{"mime_type": "image/png", "data": "aW1hZ2U="}]


def test_live_api_builds_websocket_url_and_messages_without_key_leak():
    client = DeepMindClient.from_values(api_key="secret-key")

    url = client.live_websocket_url()
    setup = client.live_setup_message(model="gemini-2.5-flash-native-audio-preview-12-2025")
    prompt = client.live_text_turn_message("live-ok")

    assert "wss://generativelanguage.googleapis.com/ws/" in url
    assert "secret-key" not in url
    assert setup["setup"]["model"] == "models/gemini-2.5-flash-native-audio-preview-12-2025"
    assert setup["setup"]["generationConfig"]["responseModalities"] == ["TEXT"]
    assert prompt["clientContent"]["turnComplete"] is True
    assert prompt["clientContent"]["turns"][0]["parts"][0]["text"] == "live-ok"


class _FakeErrorBody:
    def __init__(self, payload: dict):
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def close(self) -> None:
        return None
