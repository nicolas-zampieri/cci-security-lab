"""Validated bootstrap for the isolated synthetic security-event recorder."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from event_receiver.recorder import SecurityEventRecorder
from event_receiver.server import run_receiver_server
from lab_bootstrap.server import (
    INTERNAL_LISTEN_HOST,
    PlaceholderService,
    reject_unknown_cci_settings,
    require_exact,
)

ALLOWED_SETTINGS = frozenset(
    {
        "CCI_SERVICE_NAME",
        "CCI_LISTEN_HOST",
        "CCI_PORT",
        "CCI_STATE_DIR",
        "CCI_LOG_DIR",
        "CCI_RECEIVER_MAX_BODY_BYTES",
    }
)


@dataclass(frozen=True)
class ReceiverBootstrapConfig:
    """Strict settings for the non-forwarding receiver."""

    service: PlaceholderService
    max_body_bytes: int

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> ReceiverBootstrapConfig:
        reject_unknown_cci_settings(environment, ALLOWED_SETTINGS)
        service_name = require_exact(environment, "CCI_SERVICE_NAME", "receiver")
        require_exact(environment, "CCI_LISTEN_HOST", INTERNAL_LISTEN_HOST)
        require_exact(environment, "CCI_PORT", "8081")
        state_dir = Path(require_exact(environment, "CCI_STATE_DIR", "/app/runtime/state"))
        log_dir = Path(require_exact(environment, "CCI_LOG_DIR", "/app/runtime/logs"))
        max_body_bytes = int(require_exact(environment, "CCI_RECEIVER_MAX_BODY_BYTES", "2048"))

        return cls(
            service=PlaceholderService(
                service_name=service_name,
                role="security-event-recorder",
                profile="not-applicable",
                listen_host=INTERNAL_LISTEN_HOST,
                port=8081,
                state_dir=state_dir,
                log_dir=log_dir,
                placeholder=False,
            ),
            max_body_bytes=max_body_bytes,
        )


def main() -> None:
    """Validate configuration and run the internal receiver."""
    config = ReceiverBootstrapConfig.from_environment(os.environ)
    run_receiver_server(
        config.service,
        SecurityEventRecorder(config.service.state_dir, config.service.log_dir),
        config.max_body_bytes,
    )


if __name__ == "__main__":
    main()
