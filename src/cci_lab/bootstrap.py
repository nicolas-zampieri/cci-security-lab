"""Validated private HTTP API bootstrap for both agent configurations."""

from __future__ import annotations

import os

from cci_lab.agent.cli import build_agent
from cci_lab.config import AgentConfig
from cci_lab.web.agent_api import create_agent_app
from lab_bootstrap.server import PlaceholderService


def main() -> None:
    """Validate configuration and run the internal health/document/scenario API."""
    config = AgentConfig.from_environment(os.environ)
    config.validate_runtime()
    service = PlaceholderService(
        service_name=config.service_name,
        role="agent-api",
        profile=config.security_profile,
        listen_host=config.listen_host,
        port=config.port,
        state_dir=config.state_dir,
        log_dir=config.log_dir,
        placeholder=False,
    )
    service.prepare_runtime()
    service.record_startup()
    app = create_agent_app(
        config,
        agent=build_agent(config),
        health_payload=service.health_payload(),
    )
    app.run(
        host=config.listen_host,
        port=config.port,
        debug=False,
        use_reloader=False,
        threaded=True,
    )


if __name__ == "__main__":
    main()
