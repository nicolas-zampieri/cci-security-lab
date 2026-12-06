"""Bounded standard-library client for the internal Ollama service."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from json import JSONDecodeError
from urllib import error, parse, request

DEFAULT_TIMEOUT_SECONDS = 120.0
DEFAULT_MAX_PROMPT_CHARS = 8_192
DEFAULT_MAX_OUTPUT_TOKENS = 256
DEFAULT_MAX_RESPONSE_BYTES = 1_048_576

MODEL_NAME_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}(?::[A-Za-z0-9][A-Za-z0-9._-]{0,63})?$"
)


class OllamaError(RuntimeError):
    """Base class for expected Ollama client failures."""


class OllamaConfigurationError(OllamaError):
    """Raised when client settings are invalid."""


class OllamaConnectionError(OllamaError):
    """Raised when the Ollama service cannot be reached."""


class OllamaTimeoutError(OllamaError):
    """Raised when an Ollama request exceeds its configured timeout."""


class OllamaHTTPError(OllamaError):
    """Raised when Ollama returns an unsuccessful HTTP response."""


class OllamaProtocolError(OllamaError):
    """Raised when Ollama returns malformed or unexpectedly large data."""


class OllamaModelUnavailableError(OllamaError):
    """Raised when the configured model is not present in Ollama."""


def validate_base_url(value: str) -> str:
    """Validate and normalize a service root URL without credentials or extra path data."""
    normalized = value.rstrip("/")
    parsed = parse.urlsplit(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise OllamaConfigurationError("Ollama URL must use HTTP(S) and include a host")
    if parsed.username or parsed.password:
        raise OllamaConfigurationError("Ollama URL must not contain credentials")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise OllamaConfigurationError("Ollama URL must be a service root without path data")
    return normalized


def validate_model_name(value: str) -> str:
    """Accept a bounded Ollama model identifier and reject whitespace or URL-like values."""
    if not MODEL_NAME_PATTERN.fullmatch(value):
        raise OllamaConfigurationError("invalid Ollama model name")
    return value


def parse_timeout(value: str) -> float:
    """Parse a positive request timeout capped at five minutes."""
    try:
        timeout = float(value)
    except ValueError as exc:
        raise OllamaConfigurationError("Ollama timeout must be numeric") from exc
    if not 0 < timeout <= 300:
        raise OllamaConfigurationError("Ollama timeout must be between 0 and 300 seconds")
    return timeout


@dataclass(frozen=True)
class OllamaSettings:
    """Environment-derived connection settings shared by both agent instances."""

    base_url: str
    model: str
    timeout_seconds: float

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> OllamaSettings:
        base_url = validate_base_url(environment.get("CCI_OLLAMA_BASE_URL", ""))
        model = validate_model_name(environment.get("CCI_OLLAMA_MODEL", ""))
        timeout = parse_timeout(
            environment.get("CCI_OLLAMA_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS))
        )
        return cls(base_url=base_url, model=model, timeout_seconds=timeout)


@dataclass(frozen=True)
class ModelInfo:
    """Safe subset of locally installed model metadata."""

    name: str
    digest: str
    size_bytes: int


@dataclass(frozen=True)
class GenerationResult:
    """Completed non-streaming model output and bounded performance metadata."""

    text: str
    model: str
    total_duration_ns: int | None
    load_duration_ns: int | None
    prompt_eval_count: int | None
    eval_count: int | None


@dataclass(frozen=True)
class OllamaClient:
    """Small synchronous client for model discovery, pulling, and generation."""

    base_url: str
    model: str
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_prompt_chars: int = DEFAULT_MAX_PROMPT_CHARS
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES

    def __post_init__(self) -> None:
        object.__setattr__(self, "base_url", validate_base_url(self.base_url))
        object.__setattr__(self, "model", validate_model_name(self.model))
        if not 0 < self.timeout_seconds <= 300:
            raise OllamaConfigurationError("timeout must be between 0 and 300 seconds")
        if not 1 <= self.max_prompt_chars <= 65_536:
            raise OllamaConfigurationError("prompt bound must be between 1 and 65536 characters")
        if not 1 <= self.max_output_tokens <= 4_096:
            raise OllamaConfigurationError("output bound must be between 1 and 4096 tokens")
        if not 1_024 <= self.max_response_bytes <= 4_194_304:
            raise OllamaConfigurationError("response bound must be between 1 KiB and 4 MiB")

    @classmethod
    def from_settings(cls, settings: OllamaSettings, **bounds: int) -> OllamaClient:
        """Create a client from validated environment settings."""
        return cls(
            base_url=settings.base_url,
            model=settings.model,
            timeout_seconds=settings.timeout_seconds,
            **bounds,
        )

    def list_models(self) -> tuple[ModelInfo, ...]:
        """Return validated metadata for models installed in the shared volume."""
        payload = self._request_json("GET", "/api/tags")
        models = payload.get("models")
        if not isinstance(models, list):
            raise OllamaProtocolError("Ollama model list is missing")

        results: list[ModelInfo] = []
        for model in models:
            if not isinstance(model, dict):
                raise OllamaProtocolError("Ollama returned invalid model metadata")
            name = model.get("name") or model.get("model")
            digest = model.get("digest", "")
            size = model.get("size", 0)
            if (
                not isinstance(name, str)
                or not isinstance(digest, str)
                or not isinstance(size, int)
            ):
                raise OllamaProtocolError("Ollama returned invalid model fields")
            results.append(ModelInfo(name=name, digest=digest, size_bytes=size))
        return tuple(results)

    def ensure_model_available(self) -> ModelInfo:
        """Return configured model metadata or fail closed when it is not installed."""
        for model in self.list_models():
            if model.name == self.model:
                return model
        raise OllamaModelUnavailableError(f"configured model is not installed: {self.model}")

    def pull_model(self, timeout_seconds: float) -> None:
        """Request an idempotent non-streaming pull into Ollama's model volume."""
        if timeout_seconds <= 0:
            raise OllamaConfigurationError("model pull timeout must be positive")
        payload = self._request_json(
            "POST",
            "/api/pull",
            {"model": self.model, "stream": False},
            timeout_seconds=timeout_seconds,
        )
        status = payload.get("status")
        if status != "success":
            raise OllamaProtocolError("Ollama did not confirm a successful model pull")

    def generate(self, prompt: str) -> GenerationResult:
        """Generate one bounded, non-streaming text response with the configured model."""
        if not prompt.strip():
            raise ValueError("prompt must not be empty")
        if len(prompt) > self.max_prompt_chars:
            raise ValueError(f"prompt exceeds {self.max_prompt_chars} characters")

        self.ensure_model_available()
        payload = self._request_json(
            "POST",
            "/api/generate",
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": self.max_output_tokens,
                    "temperature": 0,
                },
            },
        )
        text = payload.get("response")
        if not isinstance(text, str) or not text.strip():
            raise OllamaProtocolError("Ollama returned an empty generation")
        if len(text.encode("utf-8")) > self.max_response_bytes:
            raise OllamaProtocolError("Ollama generation exceeds the response bound")
        if payload.get("done") is not True:
            raise OllamaProtocolError("Ollama generation did not complete")

        return GenerationResult(
            text=text,
            model=str(payload.get("model", self.model)),
            total_duration_ns=_optional_int(payload, "total_duration"),
            load_duration_ns=_optional_int(payload, "load_duration"),
            prompt_eval_count=_optional_int(payload, "prompt_eval_count"),
            eval_count=_optional_int(payload, "eval_count"),
        )

    def _request_json(
        self,
        method: str,
        endpoint: str,
        payload: dict[str, object] | None = None,
        *,
        timeout_seconds: float | None = None,
    ) -> dict[str, object]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        http_request = request.Request(  # noqa: S310 - base URL scheme is validated above
            f"{self.base_url}{endpoint}", data=body, headers=headers, method=method
        )
        timeout = self.timeout_seconds if timeout_seconds is None else timeout_seconds

        try:
            with request.urlopen(http_request, timeout=timeout) as response:  # noqa: S310
                raw_response = response.read(self.max_response_bytes + 1)
        except error.HTTPError as exc:
            message = _http_error_message(exc)
            raise OllamaHTTPError(f"Ollama HTTP {exc.code}: {message}") from exc
        except TimeoutError as exc:
            raise OllamaTimeoutError(f"Ollama request timed out after {timeout:g}s") from exc
        except error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise OllamaTimeoutError(f"Ollama request timed out after {timeout:g}s") from exc
            raise OllamaConnectionError("unable to connect to the Ollama service") from exc

        if len(raw_response) > self.max_response_bytes:
            raise OllamaProtocolError("Ollama response exceeds the configured byte limit")
        try:
            decoded = json.loads(raw_response)
        except (JSONDecodeError, UnicodeDecodeError) as exc:
            raise OllamaProtocolError("Ollama returned invalid JSON") from exc
        if not isinstance(decoded, dict):
            raise OllamaProtocolError("Ollama returned a non-object JSON response")
        if isinstance(decoded.get("error"), str):
            raise OllamaHTTPError(f"Ollama error: {decoded['error']}")
        return decoded


def _optional_int(payload: dict[str, object], key: str) -> int | None:
    value = payload.get(key)
    return value if isinstance(value, int) else None


def _http_error_message(exc: error.HTTPError) -> str:
    try:
        payload = json.loads(exc.read(DEFAULT_MAX_RESPONSE_BYTES))
    except (JSONDecodeError, UnicodeDecodeError):
        return exc.reason
    if isinstance(payload, dict) and isinstance(payload.get("error"), str):
        return payload["error"]
    return exc.reason
