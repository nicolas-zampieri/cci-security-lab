"""Validated health bootstrap for both basic agent container configurations."""

from __future__ import annotations

import os

from cci_lab.config import AgentConfig
from lab_bootstrap.server import (
    PlaceholderService,
    run_health_server,
)


def main() -> None:
    """Validate infrastructure configuration and run the health-only placeholder."""
    config = AgentConfig.from_environment(os.environ)
    config.validate_runtime()
    run_health_server(
        PlaceholderService(
            service_name=config.service_name,
            role="basic-agent",
            profile=config.security_profile,
            listen_host=config.listen_host,
            port=config.port,
            state_dir=config.state_dir,
            log_dir=config.log_dir,
            placeholder=False,
        )
    )


if __name__ == "__main__":
    main()
