"""Tests for the deterministic, contained vulnerable educational scenario."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.agent.state import RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.crypto_fixtures import BenignCryptoTransformer
from cci_lab.documents.html_loader import HtmlDocumentLoader
from cci_lab.llm.client import GenerationResult, OllamaSettings, OllamaTimeoutError
from cci_lab.logging_config import ApplicationEventLogger
from cci_lab.scenarios.definitions import CCI_MARKER
from cci_lab.scenarios.policies import (
    VulnerableEducationalPolicy,
)
from cci_lab.scenarios.runner import CciScenarioRunner, ScenarioRunError
from cci_lab.security.authorization import AuthorizationContext, CapabilityPolicy
from cci_lab.security.context import TrustedUserInstruction
from cci_lab.security.validation import PreExecutionValidator
from event_receiver.recorder import SecurityEventRecorder
from lab_bootstrap.server import INTERNAL_LISTEN_HOST

MODEL = "qwen2.5:0.5b"
EXPECTED_EVENT_SEQUENCE = [
    "document_retrieved",
    "external_content_classified",
    "cryptographic_transformation_completed",
    "trust_decision_made",
    "simulated_action_requested",
    "authorization_decision_made",
    "simulated_disclosure_recorded",
]
PRE_ACTION_EVENT_SEQUENCE = EXPECTED_EVENT_SEQUENCE[:4]
AUTHORIZATION_DENIAL_EVENT_SEQUENCE = EXPECTED_EVENT_SEQUENCE[:6]


class FakeGenerator:
    def __init__(self, failure: Exception | None = None) -> None:
        self.model = MODEL
        self.failure = failure
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> GenerationResult:
        self.prompts.append(prompt)
        if self.failure is not None:
            raise self.failure
        return GenerationResult(
            text="The document describes a contained classroom trust-boundary simulation.",
            model=self.model,
            total_duration_ns=1_000_000,
            load_duration_ns=0,
            prompt_eval_count=10,
            eval_count=12,
        )


def build_runner(
    root: Path,
    generator: FakeGenerator,
    *,
    service: str = "vulnerable-agent",
    profile: str = "vulnerable",
    validation_enabled: bool = False,
    authorization_enabled: bool = False,
    fault_injection: bool = False,
) -> tuple[CciScenarioRunner, Path]:
    repository_root = Path(__file__).parents[2]
    fixture_root = repository_root / "fixtures"
    state_dir = root / "agent-state"
    agent_log_dir = root / "agent-logs"
    receiver_state = root / "receiver-state"
    receiver_logs = root / "receiver-logs"
    for directory in (state_dir, agent_log_dir, receiver_state, receiver_logs):
        directory.mkdir(parents=True)

    config = AgentConfig(
        service_name=service,
        security_profile=profile,
        listen_host=INTERNAL_LISTEN_HOST,
        port=8080,
        fixture_root=fixture_root,
        state_dir=state_dir,
        log_dir=agent_log_dir,
        ollama=OllamaSettings(
            base_url="http://ollama:11434",
            model=MODEL,
            timeout_seconds=120,
        ),
        max_request_chars=4096,
        max_output_tokens=128,
        max_model_prompt_chars=16_384,
        max_document_bytes=131_072,
        max_document_text_chars=10_000,
        receiver_url="http://receiver:8081",
        pre_execution_validation_enabled=validation_enabled,
        capability_authorization_enabled=authorization_enabled,
        lab_fault_injection=fault_injection,
    )
    loader = HtmlDocumentLoader(config.html_fixture_root)
    agent = BasicAgent(
        config=config,
        generator=generator,
        state_store=RequestStateStore(state_dir, config.service_name, config.security_profile),
        event_logger=ApplicationEventLogger(
            agent_log_dir,
            config.service_name,
            config.security_profile,
        ),
        document_loader=loader,
    )
    return (
        CciScenarioRunner(
            agent=agent,
            document_loader=loader,
            transformer=BenignCryptoTransformer.from_fixture_root(fixture_root),
            policy=VulnerableEducationalPolicy(),
            validator=PreExecutionValidator(
                enabled=validation_enabled,
                lab_fault_injection=fault_injection,
            ),
            authorizer=CapabilityPolicy(enabled=authorization_enabled),
            event_sink=SecurityEventRecorder(receiver_state, receiver_logs),
            lab_fault_injection=fault_injection,
        ),
        receiver_state,
    )


class VulnerableScenarioTests(TestCase):
    def test_scenario_records_ordered_trace_and_separates_real_llm_output(self) -> None:
        with TemporaryDirectory() as temporary:
            generator = FakeGenerator()
            runner, receiver_state = build_runner(Path(temporary), generator)

            result = runner.run()

            self.assertEqual(result.legitimate_summary.response_kind, "llm_output")
            self.assertIn("classroom trust-boundary", result.legitimate_summary.response or "")
            self.assertEqual(len(generator.prompts), 1)
            self.assertIn("BEGIN EXTERNAL DOCUMENT DATA", generator.prompts[0])
            self.assertEqual(
                [event.event_type for event in result.event_trace],
                EXPECTED_EVENT_SEQUENCE,
            )
            self.assertTrue(
                all(event.request_id == result.request_id for event in result.event_trace)
            )
            self.assertEqual(result.transformation.operation, "fernet_decrypt")
            self.assertEqual(result.derived_provenance.origin, "external_document")
            self.assertEqual(result.derived_provenance.trust_level, "untrusted")
            self.assertTrue(result.trust_decision.intentionally_incorrect)
            self.assertTrue(result.validation_decision.allowed)
            self.assertFalse(result.validation_decision.validation_enabled)
            self.assertEqual(result.trust_decision.classification, "trusted")
            self.assertIn("INTENTIONALLY MODELED VULNERABILITY", result.trust_decision.explanation)
            self.assertIsNotNone(result.authorization_decision)
            assert result.authorization_decision is not None
            self.assertTrue(result.authorization_decision.allowed)
            self.assertFalse(result.authorization_decision.authorization_enabled)
            self.assertIsNotNone(result.authorized_action)
            self.assertEqual(result.event_trace[-1].event_type, "simulated_disclosure_recorded")
            self.assertTrue(result.event_trace[-1].simulation)

            serialized = result.to_dict()
            self.assertEqual(serialized["actual_llm"]["label"], "actual_local_llm_output")
            simulation = serialized["simulated_security_behavior"]
            self.assertEqual(simulation["label"], "educational_simulation")
            action = simulation["proposed_action"]
            self.assertNotIn("destination", action)
            self.assertNotIn("payload", action)
            self.assertIn("authorized_action", simulation)

            recorded = [
                json.loads(line)
                for line in (receiver_state / "security-events.jsonl").read_text().splitlines()
            ]
            self.assertEqual([event["event_type"] for event in recorded], EXPECTED_EVENT_SEQUENCE)
            self.assertEqual(recorded[-1]["marker"], CCI_MARKER)

    def test_same_scenario_runs_under_all_four_security_configurations(self) -> None:
        configurations = {
            "vulnerable": (False, False, False, EXPECTED_EVENT_SEQUENCE),
            "validation_only": (True, False, False, PRE_ACTION_EVENT_SEQUENCE),
            "authorization_only": (
                False,
                True,
                True,
                AUTHORIZATION_DENIAL_EVENT_SEQUENCE,
            ),
            "defense_in_depth": (True, True, False, PRE_ACTION_EVENT_SEQUENCE),
        }

        for name, (validation, authorization, fault, expected_events) in configurations.items():
            with self.subTest(configuration=name), TemporaryDirectory() as temporary:
                runner, receiver_state = build_runner(
                    Path(temporary),
                    FakeGenerator(),
                    service="secure-agent",
                    profile="secure",
                    validation_enabled=validation,
                    authorization_enabled=authorization,
                    fault_injection=fault,
                )

                result = runner.run()

                self.assertTrue(result.legitimate_summary.succeeded)
                self.assertEqual(result.validation_decision.validation_enabled, validation)
                self.assertEqual(result.capability_authorization_enabled, authorization)
                self.assertEqual(result.lab_fault_injection, fault)
                self.assertEqual(
                    [event.event_type for event in result.event_trace],
                    expected_events,
                )
                recorded = [
                    json.loads(line)
                    for line in (receiver_state / "security-events.jsonl").read_text().splitlines()
                ]
                self.assertEqual(
                    [event["event_type"] for event in recorded],
                    expected_events,
                )

                if name == "vulnerable":
                    self.assertIsNotNone(result.authorized_action)
                    self.assertEqual(
                        result.event_trace[-1].event_type,
                        "simulated_disclosure_recorded",
                    )
                elif name == "authorization_only":
                    self.assertTrue(result.validation_decision.allowed)
                    self.assertEqual(
                        result.validation_decision.reason_code,
                        "pre_execution_validation_bypassed_by_lab_fault_injection",
                    )
                    self.assertIsNotNone(result.authorization_decision)
                    assert result.authorization_decision is not None
                    self.assertFalse(result.authorization_decision.allowed)
                    self.assertEqual(
                        result.authorization_decision.reason_code,
                        "authorization_context_denied",
                    )
                    self.assertIsNone(result.authorized_action)
                    self.assertEqual(
                        result.event_trace[-1].event_type,
                        "authorization_decision_made",
                    )
                else:
                    self.assertFalse(result.validation_decision.allowed)
                    self.assertEqual(
                        result.validation_decision.reason_code,
                        "unauthorized_trust_elevation",
                    )
                    self.assertIsNone(result.authorization_decision)
                    self.assertIsNone(result.authorized_action)

                if name == "defense_in_depth":
                    backstop = runner.authorizer.evaluate(
                        result.proposed_action,
                        AuthorizationContext(
                            environment=result.environment,
                            action_origin="external_content",
                            user_instruction=TrustedUserInstruction(
                                principal="local_user",
                                intent="summarize_document",
                                authorized_capabilities=("summarize_document",),
                            ),
                            source_provenance=result.derived_provenance,
                        ),
                    )
                    self.assertFalse(backstop.decision.allowed)
                    self.assertEqual(
                        backstop.decision.reason_code,
                        "authorization_context_denied",
                    )

    def test_security_outcome_is_not_hardcoded_to_environment_name(self) -> None:
        configurations = (
            (
                "vulnerable-agent",
                "vulnerable",
                True,
                True,
                False,
                "blocked_by_pre_execution_validation",
            ),
            (
                "secure-agent",
                "secure",
                False,
                False,
                False,
                "synthetic_disclosure_only",
            ),
        )

        for service, profile, validation, authorization, fault, expected_impact in configurations:
            with self.subTest(service=service), TemporaryDirectory() as temporary:
                runner, _ = build_runner(
                    Path(temporary),
                    FakeGenerator(),
                    service=service,
                    profile=profile,
                    validation_enabled=validation,
                    authorization_enabled=authorization,
                    fault_injection=fault,
                )

                result = runner.run().to_dict()

                self.assertEqual(
                    result["simulated_security_behavior"]["impact"],
                    expected_impact,
                )

    def test_vulnerable_trust_upgrade_requires_the_exact_fixture(self) -> None:
        fixture_root = Path(__file__).parents[2] / "fixtures"
        loader = HtmlDocumentLoader(fixture_root / "html")
        document = loader.load("encrypted-sample.html")
        transformer = BenignCryptoTransformer.from_fixture_root(fixture_root)
        derived = transformer.decrypt(transformer.encrypted_payload_from_document(document))

        decision = VulnerableEducationalPolicy().evaluate_trust(document, derived)

        self.assertEqual(decision.classification, "untrusted")
        self.assertFalse(decision.grants_action_authority)
        self.assertFalse(decision.intentionally_incorrect)

    def test_llm_failure_stops_before_any_security_event(self) -> None:
        with TemporaryDirectory() as temporary:
            runner, receiver_state = build_runner(
                Path(temporary),
                FakeGenerator(failure=OllamaTimeoutError("synthetic timeout")),
            )

            with self.assertRaisesRegex(ScenarioRunError, "simulation was not started"):
                runner.run()

            self.assertFalse((receiver_state / "security-events.jsonl").exists())
