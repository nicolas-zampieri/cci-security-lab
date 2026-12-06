"""Container CLI for submitting one legitimate request to the basic agent."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence

from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.agent.state import RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.llm.client import OllamaClient
from cci_lab.logging_config import ApplicationEventLogger


def build_agent(config: AgentConfig) -> BasicAgent:
    """Wire validated configuration to the shared implementation."""
    return BasicAgent(
        config=config,
        generator=OllamaClient.from_settings(
            config.ollama,
            max_prompt_chars=config.max_request_chars,
            max_output_tokens=config.max_output_tokens,
        ),
        state_store=RequestStateStore(
            state_dir=config.state_dir,
            service=config.service_name,
            profile=config.security_profile,
        ),
        event_logger=ApplicationEventLogger(
            log_dir=config.log_dir,
            service=config.service_name,
            profile=config.security_profile,
        ),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Submit one request and print a single structured response to standard output."""
    parser = argparse.ArgumentParser(description="Send one request to the local basic AI agent")
    parser.add_argument("request", help="legitimate user request sent directly to the local model")
    arguments = parser.parse_args(argv)

    config = AgentConfig.from_environment(os.environ)
    config.validate_runtime()
    response = build_agent(config).handle_request(arguments.request)
    print(json.dumps(response.to_dict(), separators=(",", ":")), flush=True)
    return 0 if response.succeeded else 2


if __name__ == "__main__":
    raise SystemExit(main())
