"""Env-backed Google DeepMind/Gemini API integration.

The repo intentionally keeps this client small: it uses the documented Gemini
REST endpoint directly, with the API key in an HTTP header rather than a URL.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Callable, Iterable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
API_KEY_ENV_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "DEEPMIND_API_KEY")


class DeepMindConfigError(RuntimeError):
    """The local environment is missing required DeepMind/Gemini config."""


class GeminiAPIError(RuntimeError):
    """The Gemini API request failed or returned an unusable response."""


@dataclass(frozen=True)
class DeepMindConfig:
    api_key: str
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL


Transport = Callable[[Request, float], object]


def _urlopen_transport(request: Request, timeout_s: float) -> object:
    return urlopen(request, timeout=timeout_s)


def _read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            values[key] = value
    return values


def load_deepmind_config(
    *,
    environ: Mapping[str, str] | None = None,
    dotenv_path: str | Path = ".env",
) -> DeepMindConfig:
    """Load Gemini API config from process env plus a local .env file.

    Process environment wins over .env. This lets local smoke checks use the
    repo .env while hosted environments can inject secrets normally.
    """
    dotenv_env = dict(_read_dotenv(Path(dotenv_path)))
    process_env = dict(os.environ if environ is None else environ)
    env = dict(dotenv_env)
    env.update(process_env)

    api_key = next((process_env.get(name, "").strip() for name in API_KEY_ENV_VARS
                    if process_env.get(name, "").strip()), "")
    if not api_key:
        api_key = next((dotenv_env.get(name, "").strip() for name in API_KEY_ENV_VARS
                        if dotenv_env.get(name, "").strip()), "")
    if not api_key:
        names = " or ".join(API_KEY_ENV_VARS[:2])
        raise DeepMindConfigError(
            f"Set {names} in .env or the process environment before using "
            "the DeepMind/Gemini API."
        )

    model = env.get("GEMINI_MODEL") or env.get("DEEPMIND_MODEL") or DEFAULT_MODEL
    base_url = (
        env.get("GEMINI_API_BASE_URL")
        or env.get("DEEPMIND_API_BASE_URL")
        or DEFAULT_BASE_URL
    )
    return DeepMindConfig(
        api_key=api_key,
        model=model.strip(),
        base_url=base_url.rstrip("/"),
    )


class DeepMindClient:
    """Minimal Gemini REST client for text-generation smoke checks and wiring."""

    def __init__(
        self,
        config: DeepMindConfig,
        *,
        transport: Transport | None = None,
        timeout_s: float = 30,
    ):
        self.config = config
        self.transport = transport or _urlopen_transport
        self.timeout_s = timeout_s

    @classmethod
    def from_values(
        cls,
        *,
        api_key: str,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        transport: Transport | None = None,
        timeout_s: float = 30,
    ) -> "DeepMindClient":
        return cls(
            DeepMindConfig(api_key=api_key, model=model, base_url=base_url),
            transport=transport,
            timeout_s=timeout_s,
        )

    def generate_text(self, prompt: str) -> str:
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ]
        }
        data = self._post_json(payload)
        return _extract_text(data)

    def list_models(self) -> dict:
        return self._request_json("GET", "/models")

    def count_tokens(self, text: str, *, model: str | None = None) -> dict:
        payload = {"contents": [_user_content(text)]}
        return self._request_json(
            "POST",
            self._model_action_path(model or self.config.model, "countTokens"),
            payload,
        )

    def stream_generate_text(self, prompt: str, *, model: str | None = None) -> dict:
        payload = {"contents": [_user_content(prompt)]}
        raw = self._request_text(
            "POST",
            f"{self._model_action_path(model or self.config.model, 'streamGenerateContent')}?alt=sse",
            payload,
        )
        event_count = 0
        text_chunks: list[str] = []
        for line in raw.splitlines():
            line = line.strip()
            if not line.startswith("data:"):
                continue
            event_count += 1
            event = json.loads(line.removeprefix("data:").strip())
            text_chunks.append(_extract_text(event))
        return {"event_count": event_count, "text": "".join(text_chunks)}

    def create_interaction(
        self,
        prompt: str,
        *,
        model: str = "gemini-3-flash-preview",
        store: bool = False,
    ) -> dict:
        data = self._request_json(
            "POST",
            "/interactions",
            {"model": model, "input": prompt, "store": store},
        )
        result = dict(data)
        result["text"] = _extract_interaction_text(data)
        return result

    def create_batch_generate_content(
        self,
        display_name: str,
        prompts: Iterable[str],
        *,
        model: str | None = None,
    ) -> dict:
        requests = [
            {"request": {"contents": [_user_content(prompt)]}}
            for prompt in prompts
        ]
        payload = {
            "batch": {
                "display_name": display_name,
                "input_config": {"requests": {"requests": requests}},
            }
        }
        return self._request_json(
            "POST",
            self._model_action_path(model or self.config.model, "batchGenerateContent"),
            payload,
        )

    def get_batch(self, name: str) -> dict:
        return self._request_json("GET", self._resource_path(name))

    def cancel_batch(self, name: str) -> dict:
        return self._request_json("POST", f"{self._resource_path(name)}:cancel", {})

    def delete_batch(self, name: str) -> dict:
        return self._request_json("DELETE", self._resource_path(name))

    def upload_file_bytes(
        self,
        data: bytes,
        *,
        mime_type: str,
        display_name: str,
    ) -> dict:
        start = Request(
            f"{self._upload_base_url()}/files",
            data=json.dumps({"file": {"displayName": display_name}}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.config.api_key,
                "X-Goog-Upload-Protocol": "resumable",
                "X-Goog-Upload-Command": "start",
                "X-Goog-Upload-Header-Content-Length": str(len(data)),
                "X-Goog-Upload-Header-Content-Type": mime_type,
            },
            method="POST",
        )
        try:
            with self.transport(start, self.timeout_s) as response:
                upload_url = _response_header(response, "x-goog-upload-url")
                if not upload_url:
                    raise GeminiAPIError("Gemini File API did not return an upload URL")
        except HTTPError as exc:
            raise GeminiAPIError(_format_http_error(exc)) from exc
        except URLError as exc:
            raise GeminiAPIError(f"Gemini File API request failed: {exc.reason}") from exc

        finalize = Request(
            upload_url,
            data=data,
            headers={
                "Content-Length": str(len(data)),
                "Content-Type": mime_type,
                "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize",
            },
            method="POST",
        )
        try:
            with self.transport(finalize, self.timeout_s) as response:
                payload = _json_from_response(response)
        except HTTPError as exc:
            raise GeminiAPIError(_format_http_error(exc)) from exc
        except URLError as exc:
            raise GeminiAPIError(f"Gemini File API request failed: {exc.reason}") from exc
        return payload.get("file", payload)

    def list_files(self) -> dict:
        return self._request_json("GET", "/files")

    def get_file(self, name: str) -> dict:
        return self._request_json("GET", self._resource_path(name))

    def delete_file(self, name: str) -> dict:
        return self._request_json("DELETE", self._resource_path(name))

    def create_cached_content(
        self,
        display_name: str,
        text: str,
        *,
        model: str | None = None,
        ttl: str = "300s",
    ) -> dict:
        payload = {
            "displayName": display_name,
            "model": self._model_name(model or self.config.model),
            "ttl": ttl,
            "contents": [_user_content(text)],
        }
        return self._request_json("POST", "/cachedContents", payload)

    def generate_text_from_cached_content(
        self,
        prompt: str,
        cached_content_name: str,
        *,
        model: str | None = None,
    ) -> str:
        payload = {
            "contents": [_user_content(prompt)],
            "cachedContent": cached_content_name,
        }
        data = self._request_json(
            "POST",
            self._model_action_path(model or self.config.model, "generateContent"),
            payload,
        )
        return _extract_text(data)

    def get_cached_content(self, name: str) -> dict:
        return self._request_json("GET", self._resource_path(name))

    def list_cached_contents(self) -> dict:
        return self._request_json("GET", "/cachedContents")

    def delete_cached_content(self, name: str) -> dict:
        return self._request_json("DELETE", self._resource_path(name))

    def generate_image_parts(
        self,
        prompt: str,
        *,
        model: str = "gemini-2.5-flash-image",
    ) -> list[dict[str, str]]:
        payload = {
            "contents": [_user_content(prompt)],
            "generationConfig": {"responseModalities": ["Image"]},
        }
        data = self._request_json(
            "POST",
            self._model_action_path(model, "generateContent"),
            payload,
        )
        images: list[dict[str, str]] = []
        for part in _candidate_parts(data):
            inline_data = part.get("inlineData") or part.get("inline_data")
            if not isinstance(inline_data, dict):
                continue
            mime_type = inline_data.get("mimeType") or inline_data.get("mime_type")
            encoded = inline_data.get("data")
            if mime_type and encoded:
                images.append({"mime_type": mime_type, "data": encoded})
        return images

    def live_websocket_url(self, *, include_key: bool = False) -> str:
        url = (
            "wss://generativelanguage.googleapis.com/ws/"
            "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        )
        if include_key:
            return f"{url}?key={quote(self.config.api_key, safe='')}"
        return url

    def live_setup_message(
        self,
        *,
        model: str = "gemini-2.0-flash-live-001",
    ) -> dict:
        return {
            "setup": {
                "model": self._model_name(model),
                "generationConfig": {"responseModalities": ["TEXT"]},
            }
        }

    def live_text_turn_message(self, text: str) -> dict:
        return {
            "clientContent": {
                "turns": [_user_content(text)],
                "turnComplete": True,
            }
        }

    def _post_json(self, payload: dict) -> dict:
        return self._request_json(
            "POST",
            self._model_action_path(self.config.model, "generateContent"),
            payload,
        )

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> dict:
        text = self._request_text(method, path, payload, headers=headers)
        if not text:
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise GeminiAPIError("Gemini API returned invalid JSON") from exc

    def _request_text(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> str:
        request_headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.config.api_key,
        }
        if headers:
            request_headers.update(headers)
        request = Request(
            self._url_for_path(path),
            data=None if payload is None else json.dumps(payload).encode("utf-8"),
            headers=request_headers,
            method=method,
        )
        try:
            with self.transport(request, self.timeout_s) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            raise GeminiAPIError(_format_http_error(exc)) from exc
        except URLError as exc:
            raise GeminiAPIError(f"Gemini API request failed: {exc.reason}") from exc

    def _generate_content_url(self) -> str:
        return self._url_for_path(
            self._model_action_path(self.config.model, "generateContent")
        )

    def _model_name(self, model: str) -> str:
        if model.startswith(("models/", "tunedModels/")):
            return model
        return f"models/{model}"

    def _model_action_path(self, model: str, action: str) -> str:
        model_path = self._model_name(model)
        quoted_model = quote(model_path, safe="/-_.")
        return f"/{quoted_model}:{action}"

    def _resource_path(self, name: str) -> str:
        return f"/{quote(name, safe='/-_.')}"

    def _url_for_path(self, path: str) -> str:
        if path.startswith(("https://", "http://")):
            return path
        return f"{self.config.base_url}/{path.lstrip('/')}"

    def _upload_base_url(self) -> str:
        if "/v1beta" in self.config.base_url:
            prefix, _sep, _suffix = self.config.base_url.rpartition("/v1beta")
            return f"{prefix}/upload/v1beta"
        return f"{self.config.base_url}/upload/v1beta"


def _user_content(text: str) -> dict:
    return {"role": "user", "parts": [{"text": text}]}


def _candidate_parts(data: dict) -> list[dict]:
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiAPIError("Gemini API response did not include content parts") from exc
    return [part for part in parts if isinstance(part, dict)]


def _json_from_response(response: object) -> dict:
    try:
        body = response.read().decode("utf-8")
    except AttributeError as exc:
        raise GeminiAPIError("Gemini API returned an unusable response") from exc
    if not body:
        return {}
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise GeminiAPIError("Gemini API returned invalid JSON") from exc


def _response_header(response: object, name: str) -> str:
    headers = getattr(response, "headers", {}) or {}
    if hasattr(headers, "get"):
        value = headers.get(name) or headers.get(name.lower()) or headers.get(name.title())
        if value:
            return str(value)
    if hasattr(response, "getheader"):
        value = response.getheader(name)
        if value:
            return str(value)
    return ""


def _extract_interaction_text(data: dict) -> str:
    text: list[str] = []
    for output in data.get("outputs", []):
        if isinstance(output, dict) and output.get("type") == "text":
            text.append(str(output.get("text", "")))
    for step in data.get("steps", []):
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for item in step.get("content", []):
            if isinstance(item, dict) and item.get("type") == "text":
                text.append(str(item.get("text", "")))
    combined = "".join(text)
    if not combined:
        raise GeminiAPIError("Gemini Interactions response did not include text")
    return combined


def _extract_text(data: dict) -> str:
    text = "".join(part.get("text", "") for part in _candidate_parts(data))
    if not text:
        raise GeminiAPIError("Gemini API response text was empty")
    return text


def _format_http_error(exc: HTTPError) -> str:
    detail = ""
    try:
        body = exc.fp.read().decode("utf-8") if exc.fp else ""
        parsed = json.loads(body) if body else {}
        detail = parsed.get("error", {}).get("message", "")
    except (AttributeError, json.JSONDecodeError, UnicodeDecodeError):
        detail = ""

    suffix = f": {detail}" if detail else ""
    return f"Gemini API request failed with HTTP {exc.code}{suffix}"
