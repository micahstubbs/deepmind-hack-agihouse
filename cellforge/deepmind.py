"""Env-backed Google DeepMind/Gemini API integration.

The repo intentionally keeps this client small: it uses the documented Gemini
REST endpoint directly, with the API key in an HTTP header rather than a URL.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Callable, Mapping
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

    def _post_json(self, payload: dict) -> dict:
        request = Request(
            self._generate_content_url(),
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.config.api_key,
            },
            method="POST",
        )
        try:
            with self.transport(request, self.timeout_s) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise GeminiAPIError(_format_http_error(exc)) from exc
        except URLError as exc:
            raise GeminiAPIError(f"Gemini API request failed: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise GeminiAPIError("Gemini API returned invalid JSON") from exc

    def _generate_content_url(self) -> str:
        model_path = self.config.model
        if not model_path.startswith(("models/", "tunedModels/")):
            model_path = f"models/{model_path}"
        quoted_model = quote(model_path, safe="/-_.")
        return f"{self.config.base_url}/{quoted_model}:generateContent"


def _extract_text(data: dict) -> str:
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiAPIError("Gemini API response did not include text content") from exc

    text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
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
