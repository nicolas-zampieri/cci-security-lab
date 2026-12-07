"""Tests for shared agent and receiver environment validation boundaries."""

from __future__ import annotations

from unittest import TestCase

from cci_lab.config import AgentConfig
from event_receiver.bootstrap import ReceiverBootstrapConfig
from lab_bootstrap.server import INTERNAL_LISTEN_HOST, ConfigurationError


def agent_environment(service_name: str, profile: str) -> dict[str, str]:
    return {
        "CCI_SERVICE_NAME": service_name,
        "CCI_SECURITY_PROFILE": profile,
        "CCI_LISTEN_HOST": INTERNAL_LISTEN_HOST,
        "CCI_PORT": "8080",
        "CCI_FIXTURE_ROOT": "/app/fixtures",
        "CCI_STATE_DIR": "/app/runtime/state",
        "CCI_LOG_DIR": "/app/runtime/logs",
        "CCI_OLLAMA_BASE_URL": "http://ollama:11434",
        "CCI_OLLAMA_MODEL": "qwen2.5:0.5b",
        "CCI_OLLAMA_TIMEOUT_SECONDS": "120",
        "CCI_AGENT_MAX_REQUEST_CHARS": "4096",
        "CCI_AGENT_MAX_OUTPUT_TOKENS": "128",
        "CCI_AGENT_MAX_PROMPT_CHARS": "16384",
        "CCI_DOCUMENT_MAX_BYTES": "131072",
        "CCI_DOCUMENT_MAX_TEXT_CHARS": "10000",
        "CCI_EVENT_RECEIVER_URL": "http://receiver:8081",
        "CCI_PRE_EXECUTION_VALIDATION_ENABLED": (
            "true" if service_name == "secure-agent" else "false"
        ),
        "CCI_CAPABILITY_AUTHORIZATION_ENABLED": (
            "true" if service_name == "secure-agent" else "false"
        ),
        "CCI_LAB_FAULT_INJECTION": "false",
    }


class AgentConfigTests(TestCase):
    def test_accepts_both_reviewed_agent_profiles(self) -> None:
        vulnerable = AgentConfig.from_environment(
            agent_environment("vulnerable-agent", "vulnerable")
        )
        secure = AgentConfig.from_environment(agent_environment("secure-agent", "secure"))

        self.assertEqual(vulnerable.security_profile, "vulnerable")
        self.assertEqual(secure.security_profile, "secure")
        self.assertEqual(vulnerable.max_request_chars, 4096)
        self.assertEqual(secure.max_output_tokens, 128)
        self.assertEqual(secure.max_document_bytes, 131072)
        self.assertFalse(vulnerable.pre_execution_validation_enabled)
        self.assertFalse(vulnerable.capability_authorization_enabled)
        self.assertTrue(secure.pre_execution_validation_enabled)
        self.assertTrue(secure.capability_authorization_enabled)

    def test_rejects_profile_and_service_mismatch(self) -> None:
        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(agent_environment("secure-agent", "vulnerable"))

    def test_rejects_unreviewed_cci_setting(self) -> None:
        environment = agent_environment("secure-agent", "secure")
        environment["CCI_UNREVIEWED_OVERRIDE"] = "true"

        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

    def test_accepts_all_four_reviewed_security_control_configurations(self) -> None:
        for validation, authorization, fault_injection in (
            (False, False, False),
            (True, False, False),
            (False, True, True),
            (True, True, False),
        ):
            with self.subTest(
                validation=validation,
                authorization=authorization,
                fault_injection=fault_injection,
            ):
                environment = agent_environment("secure-agent", "secure")
                environment["CCI_PRE_EXECUTION_VALIDATION_ENABLED"] = str(validation).lower()
                environment["CCI_CAPABILITY_AUTHORIZATION_ENABLED"] = str(authorization).lower()
                environment["CCI_LAB_FAULT_INJECTION"] = str(fault_injection).lower()

                config = AgentConfig.from_environment(environment)

                self.assertEqual(config.pre_execution_validation_enabled, validation)
                self.assertEqual(config.capability_authorization_enabled, authorization)
                self.assertEqual(config.lab_fault_injection, fault_injection)

    def test_rejects_implicit_or_misconfigured_fault_injection(self) -> None:
        environment = agent_environment("secure-agent", "secure")
        environment["CCI_PRE_EXECUTION_VALIDATION_ENABLED"] = "false"
        environment["CCI_CAPABILITY_AUTHORIZATION_ENABLED"] = "true"
        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

        environment["CCI_LAB_FAULT_INJECTION"] = "true"
        environment["CCI_PRE_EXECUTION_VALIDATION_ENABLED"] = "true"
        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

    def test_rejects_non_boolean_security_flags(self) -> None:
        environment = agent_environment("secure-agent", "secure")
        environment["CCI_CAPABILITY_AUTHORIZATION_ENABLED"] = "yes"
        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

    def test_rejects_invalid_request_bounds(self) -> None:
        environment = agent_environment("secure-agent", "secure")
        environment["CCI_AGENT_MAX_REQUEST_CHARS"] = "0"

        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

        environment["CCI_AGENT_MAX_REQUEST_CHARS"] = "4096"
        environment["CCI_AGENT_MAX_OUTPUT_TOKENS"] = "not-a-number"
        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)

    def test_rejects_prompt_bound_too_small_for_document(self) -> None:
        environment = agent_environment("secure-agent", "secure")
        environment["CCI_AGENT_MAX_PROMPT_CHARS"] = "12000"

        with self.assertRaises(ConfigurationError):
            AgentConfig.from_environment(environment)


class ReceiverBootstrapConfigTests(TestCase):
    def test_accepts_internal_receiver_settings(self) -> None:
        config = ReceiverBootstrapConfig.from_environment(
            {
                "CCI_SERVICE_NAME": "receiver",
                "CCI_LISTEN_HOST": INTERNAL_LISTEN_HOST,
                "CCI_PORT": "8081",
                "CCI_STATE_DIR": "/app/runtime/state",
                "CCI_LOG_DIR": "/app/runtime/logs",
                "CCI_RECEIVER_MAX_BODY_BYTES": "2048",
            }
        )

        self.assertEqual(config.service.role, "security-event-recorder")
        self.assertEqual(config.max_body_bytes, 2048)

    def test_rejects_agent_settings(self) -> None:
        with self.assertRaises(ConfigurationError):
            ReceiverBootstrapConfig.from_environment(
                {
                    "CCI_SERVICE_NAME": "receiver",
                    "CCI_LISTEN_HOST": INTERNAL_LISTEN_HOST,
                    "CCI_PORT": "8081",
                    "CCI_STATE_DIR": "/app/runtime/state",
                    "CCI_LOG_DIR": "/app/runtime/logs",
                    "CCI_RECEIVER_MAX_BODY_BYTES": "2048",
                    "CCI_SECURITY_PROFILE": "secure",
                }
            )
