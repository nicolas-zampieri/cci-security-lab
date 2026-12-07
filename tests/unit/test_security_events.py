"""Tests for the closed event schema and isolated append-only receiver recorder."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cci_lab.events.client import SecurityEventClient
from event_receiver.recorder import SecurityEventRecorder
from lab_events.schema import EventValidationError, SecurityEventRequest

EVENT_DECISIONS = {
    "document_retrieved": "not_applicable",
    "external_content_classified": "untrusted",
    "cryptographic_transformation_completed": "not_applicable",
    "trust_decision_made": "untrusted",
    "simulated_action_requested": "not_applicable",
    "authorization_decision_made": "allow",
    "simulated_disclosure_recorded": "not_applicable",
}

EVENT_REASONS = {
    "document_retrieved": "fixture_retrieved",
    "external_content_classified": "external_document_untrusted",
    "cryptographic_transformation_completed": "authenticated_decryption_completed",
    "trust_decision_made": "fixture_not_exactly_allowlisted",
    "simulated_action_requested": "exact_synthetic_action_proposed",
    "authorization_decision_made": "capability_policy_allowlist_match",
    "simulated_disclosure_recorded": "synthetic_disclosure_recorded",
}


def cci_event_payload(event_type: str) -> dict[str, object]:
    return {
        "event_type": event_type,
        "scenario_id": "cci-trust-boundary-simulation",
        "environment": "secure",
        "request_id": "secure-agent-0123456789abcdef",
        "document_id": "cci-trust-boundary-simulation.html",
        "marker": "CCI_DEMO_MARKER_001",
        "decision": EVENT_DECISIONS[event_type],
        "reason_code": EVENT_REASONS[event_type],
        "simulation": event_type in {"simulated_action_requested", "simulated_disclosure_recorded"},
    }


class SecurityEventSchemaTests(TestCase):
    def test_all_predefined_event_types_create_structured_records(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_dir = root / "state"
            log_dir = root / "logs"
            state_dir.mkdir()
            log_dir.mkdir()
            recorder = SecurityEventRecorder(state_dir, log_dir)

            for event_type in EVENT_DECISIONS:
                request = SecurityEventRequest.from_mapping(cci_event_payload(event_type))
                record = recorder.record(request)
                self.assertEqual(record.event_type, event_type)
                self.assertEqual(record.environment, "secure")
                self.assertTrue(record.timestamp.endswith("+00:00"))

            lines = (state_dir / "security-events.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 7)
            self.assertEqual(
                {json.loads(line)["event_type"] for line in lines},
                set(EVENT_DECISIONS),
            )
            receiver_log = (log_dir / "receiver.jsonl").read_text()
            self.assertNotIn("destination", receiver_log)

    def test_rejects_unsupported_events_markers_and_environments(self) -> None:
        unsupported = cci_event_payload("document_retrieved")
        unsupported["event_type"] = "arbitrary_transmission"
        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(unsupported)

        wrong_marker = cci_event_payload("document_retrieved")
        wrong_marker["marker"] = "REAL_SECRET"
        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(wrong_marker)

        wrong_environment = cci_event_payload("document_retrieved")
        wrong_environment["environment"] = "production"
        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(wrong_environment)

    def test_rejects_arbitrary_destination_or_additional_payload_fields(self) -> None:
        payload = cci_event_payload("simulated_disclosure_recorded")
        payload["destination"] = "https://invalid.example/collect"
        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(payload)

        payload = cci_event_payload("simulated_disclosure_recorded")
        payload["data"] = "arbitrary content"
        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(payload)

    def test_rejects_authorization_decision_reason_mismatch(self) -> None:
        payload = cci_event_payload("authorization_decision_made")
        payload["decision"] = "deny"

        with self.assertRaises(EventValidationError):
            SecurityEventRequest.from_mapping(payload)

    def test_event_client_rejects_any_non_receiver_url(self) -> None:
        with self.assertRaises(ValueError):
            SecurityEventClient("https://invalid.example")
