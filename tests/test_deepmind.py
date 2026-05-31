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
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def read(self) -> bytes:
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


class _FakeErrorBody:
    def __init__(self, payload: dict):
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def close(self) -> None:
        return None
