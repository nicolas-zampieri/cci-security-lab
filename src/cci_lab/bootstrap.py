"""Validated health-only bootstrap for both agent container configurations."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from cci_lab.llm.client import OllamaConfigurationError, OllamaSettings
from lab_bootstrap.server import (
    INTERNAL_LISTEN_HOST,
    ConfigurationError,
    PlaceholderService,
    reject_unknown_cci_settings,
    require_exact,
    run_health_server,
)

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
        "CCI_EVENT_RECEIVER_URL",
        "CCI_LAB_FAULT_INJECTION",
    }
)

EXPECTED_PROFILES = {
    "vulnerable-agent": "vulnerable",
    "secure-agent": "secure",
}


@dataclass(frozen=True)
class AgentBootstrapConfig:
    """Strict milestone 2 settings shared by both agent containers."""

    service: PlaceholderService
    fixture_root: Path
    ollama: OllamaSettings
    receiver_url: str

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> AgentBootstrapConfig:
        reject_unknown_cci_settings(environment, ALLOWED_SETTINGS)

        service_name = environment.get("CCI_SERVICE_NAME", "")
        if service_name not in EXPECTED_PROFILES:
            raise ConfigurationError("CCI_SERVICE_NAME is not an allowed agent service")
        profile = require_exact(
            environment, "CCI_SECURITY_PROFILE", EXPECTED_PROFILES[service_name]
        )

        require_exact(environment, "CCI_LISTEN_HOST", INTERNAL_LISTEN_HOST)
        require_exact(environment, "CCI_PORT", "8080")
        fixture_root = Path(require_exact(environment, "CCI_FIXTURE_ROOT", "/app/fixtures"))
        state_dir = Path(require_exact(environment, "CCI_STATE_DIR", "/app/runtime/state"))
        log_dir = Path(require_exact(environment, "CCI_LOG_DIR", "/app/runtime/logs"))
        try:
            ollama = OllamaSettings.from_environment(environment)
        except OllamaConfigurationError as exc:
            raise ConfigurationError(str(exc)) from exc
        receiver_url = require_exact(environment, "CCI_EVENT_RECEIVER_URL", "http://receiver:8081")
        require_exact(environment, "CCI_LAB_FAULT_INJECTION", "false")

        return cls(
            service=PlaceholderService(
                service_name=service_name,
                role="agent-placeholder",
                profile=profile,
                listen_host=INTERNAL_LISTEN_HOST,
                port=8080,
                state_dir=state_dir,
                log_dir=log_dir,
            ),
            fixture_root=fixture_root,
            ollama=ollama,
            receiver_url=receiver_url,
        )

    def validate_mounts(self) -> None:
        """Require the fixture bind mount before declaring the container ready."""
        if not self.fixture_root.is_dir():
            raise ConfigurationError(f"fixture directory is missing: {self.fixture_root}")


def main() -> None:
    """Validate infrastructure configuration and run the health-only placeholder."""
    config = AgentBootstrapConfig.from_environment(os.environ)
    config.validate_mounts()
    run_health_server(config.service)


if __name__ == "__main__":
    main()
