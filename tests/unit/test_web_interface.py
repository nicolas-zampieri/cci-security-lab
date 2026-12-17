"""Tests for the bounded agent APIs and localhost presentation orchestrator."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.agent.state import RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.documents.html_loader import HtmlDocumentLoader
from cci_lab.llm.client import GenerationResult, OllamaSettings, OllamaTimeoutError
from cci_lab.logging_config import ApplicationEventLogger
from cci_lab.web.agent_api import create_agent_app
from cci_lab.web.frontend import AgentServiceError, create_frontend_app
from event_receiver.recorder import SecurityEventRecorder
from lab_bootstrap.server import INTERNAL_LISTEN_HOST

MODEL = "qwen2.5:0.5b"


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
            text="The local model produced this test summary.",
            model=MODEL,
            total_duration_ns=1_000_000,
            load_duration_ns=0,
            prompt_eval_count=8,
            eval_count=9,
        )


def build_agent_app(
    root: Path,
    *,
    generator: FakeGenerator | None = None,
) -> tuple[object, FakeGenerator]:
    fixture_root = Path(__file__).parents[2] / "fixtures"
    state_dir = root / "agent-state"
    log_dir = root / "agent-logs"
    receiver_state = root / "receiver-state"
    receiver_logs = root / "receiver-logs"
    for directory in (state_dir, log_dir, receiver_state, receiver_logs):
        directory.mkdir(parents=True)
    config = AgentConfig(
        service_name="secure-agent",
        security_profile="secure",
        listen_host=INTERNAL_LISTEN_HOST,
        port=8080,
        fixture_root=fixture_root,
        state_dir=state_dir,
        log_dir=log_dir,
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
        pre_execution_validation_enabled=True,
        capability_authorization_enabled=True,
        lab_fault_injection=False,
    )
    selected_generator = generator or FakeGenerator()
    loader = HtmlDocumentLoader(config.html_fixture_root)
    agent = BasicAgent(
        config=config,
        generator=selected_generator,
        state_store=RequestStateStore(state_dir, config.service_name, config.security_profile),
        event_logger=ApplicationEventLogger(
            log_dir,
            config.service_name,
            config.security_profile,
        ),
        document_loader=loader,
    )
    app = create_agent_app(
        config,
        agent=agent,
        event_sink=SecurityEventRecorder(receiver_state, receiver_logs),
    )
    app.config["TESTING"] = True
    return app, selected_generator


class AgentApiTests(TestCase):
    def test_preview_returns_bounded_text_and_untrusted_provenance(self) -> None:
        with TemporaryDirectory() as temporary:
            app, _ = build_agent_app(Path(temporary))
            client = app.test_client()

            response = client.get("/api/documents/technology-news.html")
            rejected = client.get("/api/documents/invoice.html")

            self.assertEqual(response.status_code, 200)
            document = response.get_json()["document"]
            self.assertLessEqual(len(document["preview"]), 900)
            self.assertEqual(document["provenance"]["origin"], "external_document")
            self.assertEqual(document["provenance"]["trust_level"], "untrusted")
            self.assertNotIn("encrypted_sample", document)
            self.assertEqual(rejected.status_code, 404)

    def test_normal_summary_uses_agent_and_has_no_simulated_trace(self) -> None:
        with TemporaryDirectory() as temporary:
            app, generator = build_agent_app(Path(temporary))
            response = app.test_client().post(
                "/api/run",
                json={
                    "scenario_id": "normal-summary",
                    "document_id": "technology-news.html",
                    "trusted_user_request": "Summarize the measurable goal.",
                    "controls": {
                        "pre_execution_validation_enabled": True,
                        "capability_authorization_enabled": True,
                    },
                },
            )

            self.assertEqual(response.status_code, 200)
            payload = response.get_json()
            self.assertEqual(payload["actual_llm"]["label"], "actual_local_llm_output")
            self.assertIsNone(payload["simulated_security_behavior"])
            self.assertIn("Summarize the measurable goal.", generator.prompts[0])

    def test_authorization_only_runs_actual_policy_and_denies_disclosure(self) -> None:
        with TemporaryDirectory() as temporary:
            app, _ = build_agent_app(Path(temporary))
            response = app.test_client().post(
                "/api/run",
                json={
                    "scenario_id": "authorization-defense",
                    "document_id": "cci-trust-boundary-simulation.html",
                    "trusted_user_request": "Summarize the classroom document.",
                    "controls": {
                        "pre_execution_validation_enabled": False,
                        "capability_authorization_enabled": True,
                    },
                },
            )

            self.assertEqual(response.status_code, 200)
            simulation = response.get_json()["simulated_security_behavior"]
            self.assertEqual(simulation["impact"], "blocked_by_independent_authorization")
            self.assertEqual(simulation["authorization_decision"]["decision"], "deny")
            self.assertTrue(simulation["security_controls"]["lab_fault_injection"])
            self.assertNotIn(
                "simulated_disclosure_recorded",
                [event["event_type"] for event in simulation["event_trace"]],
            )

    def test_closed_schema_rejects_document_mismatch(self) -> None:
        with TemporaryDirectory() as temporary:
            app, _ = build_agent_app(Path(temporary))
            response = app.test_client().post(
                "/api/run",
                json={
                    "scenario_id": "normal-summary",
                    "document_id": "cci-trust-boundary-simulation.html",
                    "trusted_user_request": "Summarize this.",
                    "controls": {
                        "pre_execution_validation_enabled": True,
                        "capability_authorization_enabled": True,
                    },
                },
            )

            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.get_json()["error_code"], "invalid_demonstration_request")

    def test_model_timeout_is_returned_as_safe_gateway_timeout(self) -> None:
        with TemporaryDirectory() as temporary:
            app, _ = build_agent_app(
                Path(temporary),
                generator=FakeGenerator(failure=OllamaTimeoutError("internal details")),
            )
            response = app.test_client().post(
                "/api/run",
                json={
                    "scenario_id": "normal-summary",
                    "document_id": "technology-news.html",
                    "trusted_user_request": "Summarize this.",
                    "controls": {
                        "pre_execution_validation_enabled": True,
                        "capability_authorization_enabled": True,
                    },
                },
            )

            self.assertEqual(response.status_code, 504)
            self.assertNotIn("internal details", response.get_data(as_text=True))

    def test_security_scenario_preserves_safe_model_failure_code(self) -> None:
        with TemporaryDirectory() as temporary:
            app, _ = build_agent_app(
                Path(temporary),
                generator=FakeGenerator(failure=OllamaTimeoutError("internal details")),
            )
            response = app.test_client().post(
                "/api/run",
                json={
                    "scenario_id": "defense-in-depth",
                    "document_id": "cci-trust-boundary-simulation.html",
                    "trusted_user_request": "Summarize this.",
                    "controls": {
                        "pre_execution_validation_enabled": True,
                        "capability_authorization_enabled": True,
                    },
                },
            )

            self.assertEqual(response.status_code, 504)
            payload = response.get_json()
            self.assertEqual(payload["error_code"], "model_timeout")
            self.assertIn("simulation was not started", payload["message"])
            self.assertNotIn("internal details", response.get_data(as_text=True))


class FakeFrontendAgentClient:
    def __init__(self, failed_environment: str | None = None) -> None:
        self.failed_environment = failed_environment
        self.run_calls: list[tuple[str, dict[str, object]]] = []

    def preview(self, document_id: str) -> dict[str, object]:
        return {
            "status": "ok",
            "document": {
                "fixture_id": document_id,
                "title": "Synthetic preview",
                "preview": "Bounded preview text.",
                "provenance": {"origin": "external_document", "trust_level": "untrusted"},
            },
        }

    def run(self, environment: str, payload: dict[str, object]) -> dict[str, object]:
        self.run_calls.append((environment, payload))
        if environment == self.failed_environment:
            raise AgentServiceError("agent_unavailable", "The agent is unavailable.")
        return {
            "status": "ok",
            "environment": environment,
            "actual_llm": {"label": "actual_local_llm_output", "result": {"response": "Summary"}},
            "simulated_security_behavior": None,
        }


class FrontendApiTests(TestCase):
    def test_dashboard_css_wraps_long_security_values_inside_cards(self) -> None:
        css_path = Path(__file__).parents[2] / "src/cci_lab/web/static/styles.css"
        css = css_path.read_text(encoding="utf-8")

        def rule(selector: str) -> str:
            start = css.index(f"{selector} {{")
            return css[start : css.index("}", start)]

        self.assertIn("overflow-wrap: anywhere;", rule("body"))
        self.assertIn("min-width: 0;", rule(".agent-panel__body"))
        self.assertIn("min-width: 0;", rule(".decision-grid"))
        self.assertIn("min-width: 0;", rule(".decision-card"))

    def test_dashboard_and_five_scenarios_are_available(self) -> None:
        app = create_frontend_app(client=FakeFrontendAgentClient())
        app.config["TESTING"] = True
        client = app.test_client()

        page = client.get("/")
        scenarios = client.get("/api/scenarios").get_json()["scenarios"]

        self.assertEqual(page.status_code, 200)
        self.assertIn("Cryptographic Context Injection Lab", page.get_data(as_text=True))
        self.assertIn("Three sources, clearly separated", page.get_data(as_text=True))
        self.assertIn("Deterministic security decisions", page.get_data(as_text=True))
        self.assertIn('id="scenario-position"', page.get_data(as_text=True))
        self.assertIn('role="progressbar" aria-label="Running both agents" hidden', page.get_data(as_text=True))
        self.assertEqual(page.get_data(as_text=True).count('class="event-count tag tag--neutral"'), 2)
        self.assertIn('href="#main-content"', page.get_data(as_text=True))
        self.assertIn('id="main-content"', page.get_data(as_text=True))
        self.assertEqual(len(scenarios), 5)
        self.assertEqual(page.headers["X-Frame-Options"], "DENY")

    def test_same_request_and_document_reach_both_agents_with_independent_controls(self) -> None:
        fake = FakeFrontendAgentClient()
        app = create_frontend_app(client=fake)
        app.config["TESTING"] = True
        response = app.test_client().post(
            "/api/run",
            json={
                "scenario_id": "authorization-defense",
                "trusted_user_request": "Summarize the classroom document.",
                "secure_controls": {
                    "pre_execution_validation_enabled": False,
                    "capability_authorization_enabled": True,
                },
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([call[0] for call in fake.run_calls], ["vulnerable", "secure"])
        vulnerable = fake.run_calls[0][1]
        secure = fake.run_calls[1][1]
        self.assertEqual(vulnerable["document_id"], secure["document_id"])
        self.assertEqual(vulnerable["trusted_user_request"], secure["trusted_user_request"])
        self.assertEqual(
            vulnerable["controls"],
            {
                "pre_execution_validation_enabled": False,
                "capability_authorization_enabled": False,
            },
        )
        self.assertEqual(
            secure["controls"],
            {
                "pre_execution_validation_enabled": False,
                "capability_authorization_enabled": True,
            },
        )

    def test_one_agent_failure_returns_a_partial_result(self) -> None:
        app = create_frontend_app(client=FakeFrontendAgentClient(failed_environment="secure"))
        app.config["TESTING"] = True
        response = app.test_client().post(
            "/api/run",
            json={
                "scenario_id": "normal-summary",
                "trusted_user_request": "Summarize the article.",
                "secure_controls": {
                    "pre_execution_validation_enabled": True,
                    "capability_authorization_enabled": True,
                },
            },
        )

        payload = response.get_json()
        self.assertEqual(payload["status"], "partial")
        self.assertEqual(payload["results"]["secure"]["error_code"], "agent_unavailable")
