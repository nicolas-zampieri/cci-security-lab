"""Validated configuration shared by the basic agent bootstrap and CLI."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from cci_lab.llm.client import OllamaConfigurationError, OllamaSettings
from lab_bootstrap.server import (
    INTERNAL_LISTEN_HOST,
    ConfigurationError,
    reject_unknown_cci_settings,
    require_exact,
)

DEFAULT_MAX_REQUEST_CHARS = 4_096
DEFAULT_MAX_OUTPUT_TOKENS = 128
DEFAULT_MAX_MODEL_PROMPT_CHARS = 16_384
DEFAULT_MAX_DOCUMENT_BYTES = 131_072
DEFAULT_MAX_DOCUMENT_TEXT_CHARS = 10_000

ALLOWED_SETTINGS = frozenset(
    {
        "CCI_SERVICE_NAME",
        "CCI_SECURITY_PROFILE",
        "CCI_LISTEN_HOST",
        "CCI_PORT",
        "CCI_FIXTURE_ROOT",
        "CCI_STATE_DIR",
        "CCI_LOG_DIR",
        "CCI_OLLAMA_BASE_URL",
        "CCI_OLLAMA_MODEL",
        "CCI_OLLAMA_TIMEOUT_SECONDS",
        "CCI_AGENT_MAX_REQUEST_CHARS",
        "CCI_AGENT_MAX_OUTPUT_TOKENS",
        "CCI_AGENT_MAX_PROMPT_CHARS",
        "CCI_DOCUMENT_MAX_BYTES",
        "CCI_DOCUMENT_MAX_TEXT_CHARS",
        "CCI_EVENT_RECEIVER_URL",
        "CCI_PRE_EXECUTION_VALIDATION_ENABLED",
        "CCI_CAPABILITY_AUTHORIZATION_ENABLED",
        "CCI_LAB_FAULT_INJECTION",
    }
)

EXPECTED_PROFILES = {
    "vulnerable-agent": "vulnerable",
    "secure-agent": "secure",
}


@dataclass(frozen=True)
class AgentConfig:
    """Strict settings for either instance of the shared basic agent."""

    service_name: str
    security_profile: str
    listen_host: str
    port: int
    fixture_root: Path
    state_dir: Path
    log_dir: Path
    ollama: OllamaSettings
    max_request_chars: int
    max_output_tokens: int
    max_model_prompt_chars: int
    max_document_bytes: int
    max_document_text_chars: int
    receiver_url: str
    pre_execution_validation_enabled: bool
    capability_authorization_enabled: bool
    lab_fault_injection: bool

    @property
    def html_fixture_root(self) -> Path:
        """Return the only directory from which user-selectable documents may be read."""
        return self.fixture_root / "html"

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> AgentConfig:
        """Parse only reviewed CCI settings and reject unsafe profile changes."""
        reject_unknown_cci_settings(environment, ALLOWED_SETTINGS)

        service_name = environment.get("CCI_SERVICE_NAME", "")
        if service_name not in EXPECTED_PROFILES:
            raise ConfigurationError("CCI_SERVICE_NAME is not an allowed agent service")
        security_profile = require_exact(
            environment, "CCI_SECURITY_PROFILE", EXPECTED_PROFILES[service_name]
        )
        listen_host = require_exact(environment, "CCI_LISTEN_HOST", INTERNAL_LISTEN_HOST)
        port = int(require_exact(environment, "CCI_PORT", "8080"))

        try:
            ollama = OllamaSettings.from_environment(environment)
        except OllamaConfigurationError as exc:
            raise ConfigurationError(str(exc)) from exc

        validation_enabled = _strict_boolean(environment, "CCI_PRE_EXECUTION_VALIDATION_ENABLED")
        authorization_enabled = _strict_boolean(environment, "CCI_CAPABILITY_AUTHORIZATION_ENABLED")
        fault_injection = _strict_boolean(environment, "CCI_LAB_FAULT_INJECTION")
        authorization_only = not validation_enabled and authorization_enabled
        if authorization_only != fault_injection:
            raise ConfigurationError(
                "CCI_LAB_FAULT_INJECTION must be true exactly for authorization-only mode"
            )

        max_request_chars = _bounded_integer(
            environment,
            "CCI_AGENT_MAX_REQUEST_CHARS",
            DEFAULT_MAX_REQUEST_CHARS,
            maximum=8_192,
        )
        max_output_tokens = _bounded_integer(
            environment,
            "CCI_AGENT_MAX_OUTPUT_TOKENS",
            DEFAULT_MAX_OUTPUT_TOKENS,
            maximum=512,
        )
        max_model_prompt_chars = _bounded_integer(
            environment,
            "CCI_AGENT_MAX_PROMPT_CHARS",
            DEFAULT_MAX_MODEL_PROMPT_CHARS,
            maximum=65_536,
        )
        max_document_bytes = _bounded_integer(
            environment,
            "CCI_DOCUMENT_MAX_BYTES",
            DEFAULT_MAX_DOCUMENT_BYTES,
            maximum=1_048_576,
        )
        max_document_text_chars = _bounded_integer(
            environment,
            "CCI_DOCUMENT_MAX_TEXT_CHARS",
            DEFAULT_MAX_DOCUMENT_TEXT_CHARS,
            maximum=32_768,
        )
        if max_model_prompt_chars < max_request_chars + max_document_text_chars + 1_024:
            raise ConfigurationError(
                "CCI_AGENT_MAX_PROMPT_CHARS must accommodate the request and document bounds"
            )

        return cls(
            service_name=service_name,
            security_profile=security_profile,
            listen_host=listen_host,
            port=port,
            fixture_root=Path(require_exact(environment, "CCI_FIXTURE_ROOT", "/app/fixtures")),
            state_dir=Path(require_exact(environment, "CCI_STATE_DIR", "/app/runtime/state")),
            log_dir=Path(require_exact(environment, "CCI_LOG_DIR", "/app/runtime/logs")),
            ollama=ollama,
            max_request_chars=max_request_chars,
            max_output_tokens=max_output_tokens,
            max_model_prompt_chars=max_model_prompt_chars,
            max_document_bytes=max_document_bytes,
            max_document_text_chars=max_document_text_chars,
            receiver_url=require_exact(
                environment, "CCI_EVENT_RECEIVER_URL", "http://receiver:8081"
            ),
            pre_execution_validation_enabled=validation_enabled,
            capability_authorization_enabled=authorization_enabled,
            lab_fault_injection=fault_injection,
        )

    def validate_runtime(self) -> None:
        """Require the configured private volumes and read-only fixture mount to exist."""
        for label, directory in (
            ("fixture", self.fixture_root),
            ("HTML fixture", self.html_fixture_root),
            ("state", self.state_dir),
            ("log", self.log_dir),
        ):
            if not directory.is_dir():
                raise ConfigurationError(f"{label} directory is missing: {directory}")


def _bounded_integer(
    environment: Mapping[str, str],
    key: str,
    default: int,
    *,
    maximum: int,
) -> int:
    value = environment.get(key, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigurationError(f"{key} must be an integer") from exc
    if not 1 <= parsed <= maximum:
        raise ConfigurationError(f"{key} must be between 1 and {maximum}")
    return parsed


def _strict_boolean(environment: Mapping[str, str], key: str) -> bool:
    value = environment.get(key)
    if value not in {"true", "false"}:
        raise ConfigurationError(f"{key} must be exactly true or false")
    return value == "true"
