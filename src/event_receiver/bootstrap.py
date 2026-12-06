"""Validated health-only bootstrap for the internal receiver container."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from lab_bootstrap.server import (
    INTERNAL_LISTEN_HOST,
    PlaceholderService,
    reject_unknown_cci_settings,
    require_exact,
    run_health_server,
)

ALLOWED_SETTINGS = frozenset(
    {
        "CCI_SERVICE_NAME",
        "CCI_LISTEN_HOST",
        "CCI_PORT",
        "CCI_STATE_DIR",
        "CCI_LOG_DIR",
    }
)


@dataclass(frozen=True)
class ReceiverBootstrapConfig:
    """Strict milestone 2 settings for the non-forwarding receiver placeholder."""

    service: PlaceholderService

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> ReceiverBootstrapConfig:
        reject_unknown_cci_settings(environment, ALLOWED_SETTINGS)
        service_name = require_exact(environment, "CCI_SERVICE_NAME", "receiver")
        require_exact(environment, "CCI_LISTEN_HOST", INTERNAL_LISTEN_HOST)
        require_exact(environment, "CCI_PORT", "8081")
        state_dir = Path(require_exact(environment, "CCI_STATE_DIR", "/app/runtime/state"))
        log_dir = Path(require_exact(environment, "CCI_LOG_DIR", "/app/runtime/logs"))

        return cls(
            service=PlaceholderService(
                service_name=service_name,
                role="receiver-placeholder",
                profile="not-applicable",
                listen_host=INTERNAL_LISTEN_HOST,
                port=8081,
                state_dir=state_dir,
                log_dir=log_dir,
            )
        )


def main() -> None:
    """Validate infrastructure configuration and run the health-only placeholder."""
    config = ReceiverBootstrapConfig.from_environment(os.environ)
    run_health_server(config.service)


if __name__ == "__main__":
    main()
