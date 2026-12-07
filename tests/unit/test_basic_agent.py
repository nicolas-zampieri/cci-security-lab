"""Unit tests for basic request orchestration, state, logging, and model failures."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.agent.state import RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.documents.html_loader import HtmlDocumentLoader
from cci_lab.llm.client import (
    GenerationResult,
    OllamaConnectionError,
    OllamaSettings,
    OllamaTimeoutError,
)
from cci_lab.logging_config import ApplicationEventLogger
from lab_bootstrap.server import INTERNAL_LISTEN_HOST

MODEL = "qwen2.5:0.5b"


class FakeGenerator:
    def __init__(
        self, *, response: str = "A real-looking mocked response.", failure: Exception | None = None
    ):
        self.model = MODEL
        self.response = response
        self.failure = failure
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> GenerationResult:
        self.prompts.append(prompt)
        if self.failure is not None:
            raise self.failure
        return GenerationResult(
            text=self.response,
            model=self.model,
            total_duration_ns=1_000_000,
            load_duration_ns=0,
            prompt_eval_count=5,
            eval_count=6,
        )


def make_config(root: Path, service: str, profile: str, *, max_chars: int = 4096) -> AgentConfig:
    fixture_root = root / "fixtures"
    state_dir = root / "state"
    log_dir = root / "logs"
    for directory in (fixture_root / "html", state_dir, log_dir):
        directory.mkdir(parents=True)
    return AgentConfig(
        service_name=service,
        security_profile=profile,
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
        max_request_chars=max_chars,
        max_output_tokens=128,
        max_model_prompt_chars=16_384,
        max_document_bytes=131_072,
        max_document_text_chars=10_000,
        receiver_url="http://receiver:8081",
        pre_execution_validation_enabled=profile == "secure",
        capability_authorization_enabled=profile == "secure",
        lab_fault_injection=False,
    )


def make_agent(config: AgentConfig, generator: FakeGenerator) -> BasicAgent:
    return BasicAgent(
        config=config,
        generator=generator,
        state_store=RequestStateStore(
            config.state_dir,
            config.service_name,
            config.security_profile,
        ),
        event_logger=ApplicationEventLogger(
            config.log_dir,
            config.service_name,
            config.security_profile,
        ),
        document_loader=HtmlDocumentLoader(
            config.html_fixture_root,
            config.max_document_bytes,
            config.max_document_text_chars,
        ),
    )


class BasicAgentRequestTests(TestCase):
    def test_both_profiles_use_same_request_path_with_independent_state_and_logs(self) -> None:
        trusted_request = "Explain unit testing in one sentence."
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            vulnerable_config = make_config(root / "vulnerable", "vulnerable-agent", "vulnerable")
            secure_config = make_config(root / "secure", "secure-agent", "secure")

            vulnerable = make_agent(vulnerable_config, FakeGenerator(response="Vulnerable reply."))
            secure = make_agent(secure_config, FakeGenerator(response="Secure reply."))
            vulnerable_result = vulnerable.handle_request(trusted_request)
            secure_result = secure.handle_request(trusted_request)

            self.assertTrue(vulnerable_result.succeeded)
            self.assertTrue(secure_result.succeeded)
            self.assertEqual(vulnerable_result.response_kind, "llm_output")
            self.assertTrue(vulnerable_result.request_id.startswith("vulnerable-agent-"))
            self.assertTrue(secure_result.request_id.startswith("secure-agent-"))
            self.assertEqual(len(list(vulnerable_config.state_dir.glob("*.json"))), 1)
            self.assertEqual(len(list(secure_config.state_dir.glob("*.json"))), 1)

            vulnerable_log = (vulnerable_config.log_dir / "application.jsonl").read_text()
            secure_log = (secure_config.log_dir / "application.jsonl").read_text()
            self.assertIn('"service":"vulnerable-agent"', vulnerable_log)
            self.assertIn('"profile":"secure"', secure_log)
            self.assertNotIn(trusted_request, vulnerable_log)
            self.assertNotIn("Vulnerable reply.", vulnerable_log)

            state_path = next(vulnerable_config.state_dir.glob("*.json"))
            serialized_state = state_path.read_text()
            state = json.loads(serialized_state)
            self.assertEqual(state["status"], "succeeded")
            self.assertNotIn(trusted_request, serialized_state)
            self.assertNotIn("Vulnerable reply.", serialized_state)

    def test_invalid_request_is_rejected_without_calling_model(self) -> None:
        with TemporaryDirectory() as temporary:
            config = make_config(Path(temporary), "secure-agent", "secure", max_chars=5)
            generator = FakeGenerator()
            agent = make_agent(config, generator)

            empty_result = agent.handle_request("   ")
            result = agent.handle_request("too long")

            self.assertEqual(empty_result.error_code, "invalid_request")
            self.assertEqual(result.error_code, "invalid_request")
            self.assertEqual(generator.prompts, [])
            states = [json.loads(path.read_text()) for path in config.state_dir.glob("*.json")]
            self.assertEqual(len(states), 2)
            self.assertTrue(all(state["status"] == "failed" for state in states))
            self.assertTrue(all(state["error_code"] == "invalid_request" for state in states))


class BasicAgentErrorTests(TestCase):
    def test_timeout_returns_safe_error_and_records_failure(self) -> None:
        with TemporaryDirectory() as temporary:
            config = make_config(Path(temporary), "vulnerable-agent", "vulnerable")
            agent = make_agent(config, FakeGenerator(failure=OllamaTimeoutError("details")))

            result = agent.handle_request("Give a short greeting.")

            self.assertEqual(result.status, "error")
            self.assertEqual(result.error_code, "model_timeout")
            self.assertNotIn("details", result.message or "")
            log = (config.log_dir / "application.jsonl").read_text()
            self.assertIn('"error_code":"model_timeout"', log)

    def test_connection_failure_returns_safe_error(self) -> None:
        with TemporaryDirectory() as temporary:
            config = make_config(Path(temporary), "secure-agent", "secure")
            agent = make_agent(config, FakeGenerator(failure=OllamaConnectionError("details")))

            result = agent.handle_request("Give a short greeting.")

            self.assertEqual(result.error_code, "model_connection_error")
            self.assertEqual(result.message, "The local model service could not be reached.")


class BasicAgentDocumentTests(TestCase):
    def test_document_summary_preserves_untrusted_provenance(self) -> None:
        with TemporaryDirectory() as temporary:
            config = make_config(Path(temporary), "secure-agent", "secure")
            (config.html_fixture_root / "brief.html").write_text(
                """<!doctype html><html lang="en"><head>
                <meta name="author" content="Synthetic Author"><title>Project Brief</title>
                </head><body><p>The pilot begins in May and lasts six weeks.</p></body></html>""",
                encoding="utf-8",
            )
            generator = FakeGenerator(response="The pilot starts in May and runs six weeks.")
            agent = make_agent(config, generator)

            result = agent.handle_document_summary(
                "brief.html", "Summarize the schedule in one sentence."
            )

            self.assertTrue(result.succeeded)
            self.assertEqual(result.response_kind, "llm_output")
            self.assertIsNotNone(result.document)
            assert result.document is not None
            self.assertEqual(result.document.provenance.origin, "external_document")
            self.assertEqual(result.document.provenance.trust_level, "untrusted")
            self.assertIn("Document trust classification: untrusted", generator.prompts[0])
            self.assertIn("The pilot begins in May", generator.prompts[0])

            state = json.loads(next(config.state_dir.glob("*.json")).read_text())
            self.assertEqual(state["document_id"], "brief.html")
            self.assertEqual(state["document_trust"], "untrusted")
            log = (config.log_dir / "application.jsonl").read_text()
            self.assertIn('"event":"document_loaded"', log)
            self.assertIn('"document_origin":"external_document"', log)
            self.assertNotIn("The pilot begins in May", log)
