"""Container command for the fixed vulnerable-versus-defended demonstration."""

from __future__ import annotations

import json
import os
from typing import cast

from cci_lab.agent.cli import build_agent
from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.config import AgentConfig
from cci_lab.crypto_fixtures import BenignCryptoTransformer
from cci_lab.events.client import SecurityEventClient, SecurityEventClientError
from cci_lab.scenarios.policies import VulnerableEducationalPolicy
from cci_lab.scenarios.runner import CciScenarioRunner, ScenarioEventSink, ScenarioRunError
from cci_lab.security.authorization import CapabilityPolicy
from cci_lab.security.validation import PreExecutionValidator


def build_scenario_runner(
    config: AgentConfig,
    *,
    validation_enabled: bool | None = None,
    authorization_enabled: bool | None = None,
    lab_fault_injection: bool | None = None,
    agent: BasicAgent | None = None,
    event_sink: ScenarioEventSink | None = None,
) -> CciScenarioRunner:
    """Wire identical scenario inputs to independently selected, reviewed controls."""
    selected_validation = (
        config.pre_execution_validation_enabled
        if validation_enabled is None
        else validation_enabled
    )
    selected_authorization = (
        config.capability_authorization_enabled
        if authorization_enabled is None
        else authorization_enabled
    )
    selected_fault_injection = (
        config.lab_fault_injection if lab_fault_injection is None else lab_fault_injection
    )
    selected_agent = build_agent(config) if agent is None else agent
    selected_event_sink = (
        SecurityEventClient(config.receiver_url)
        if event_sink is None
        else cast(ScenarioEventSink, event_sink)
    )
    return CciScenarioRunner(
        agent=selected_agent,
        document_loader=selected_agent.document_loader,
        transformer=BenignCryptoTransformer.from_fixture_root(config.fixture_root),
        policy=VulnerableEducationalPolicy(),
        validator=PreExecutionValidator(
            selected_validation,
            lab_fault_injection=selected_fault_injection,
        ),
        authorizer=CapabilityPolicy(selected_authorization),
        event_sink=selected_event_sink,
        lab_fault_injection=selected_fault_injection,
    )


def main() -> int:
    """Run the fixed scenario and print one clearly separated structured result."""
    try:
        config = AgentConfig.from_environment(os.environ)
        config.validate_runtime()
        result = build_scenario_runner(config).run()
    except (ScenarioRunError, SecurityEventClientError) as exc:
        error_code = getattr(exc, "error_code", "receiver_recording_failed")
        print(
            json.dumps(
                {
                    "status": "error",
                    "error_code": error_code,
                    "message": str(exc),
                },
                separators=(",", ":"),
            ),
            flush=True,
        )
        return 2

    print(json.dumps(result.to_dict(), separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
