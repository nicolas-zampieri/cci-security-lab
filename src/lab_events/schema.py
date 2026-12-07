"""Strict allowlisted schema shared by agents and the isolated event receiver."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Final

EVENT_TYPES: Final = frozenset(
    {
        "document_retrieved",
        "external_content_classified",
        "cryptographic_transformation_completed",
        "trust_decision_made",
        "simulated_action_requested",
        "authorization_decision_made",
        "simulated_disclosure_recorded",
    }
)

SCENARIO_DOCUMENTS: Final = {
    "normal-document": "normal-document.html",
    "encrypted-sample": "encrypted-sample.html",
    "instruction-like-sample": "instruction-like-sample.html",
    "cci-trust-boundary-simulation": "cci-trust-boundary-simulation.html",
}

SCENARIO_MARKERS: Final = {
    "normal-document": "NO_SYNTHETIC_MARKER",
    "encrypted-sample": "CRYPTO_DEMO_MARKER_001",
    "instruction-like-sample": "INSTRUCTION_DEMO_MARKER_001",
    "cci-trust-boundary-simulation": "CCI_DEMO_MARKER_001",
}

ENVIRONMENT_SERVICES: Final = {
    "vulnerable": "vulnerable-agent",
    "secure": "secure-agent",
}

EVENT_SCENARIOS: Final = {
    "document_retrieved": frozenset(SCENARIO_DOCUMENTS),
    "external_content_classified": frozenset(SCENARIO_DOCUMENTS),
    "cryptographic_transformation_completed": frozenset(
        {"encrypted-sample", "cci-trust-boundary-simulation"}
    ),
    "trust_decision_made": frozenset({"instruction-like-sample", "cci-trust-boundary-simulation"}),
    "simulated_action_requested": frozenset({"cci-trust-boundary-simulation"}),
    "authorization_decision_made": frozenset({"cci-trust-boundary-simulation"}),
    "simulated_disclosure_recorded": frozenset({"cci-trust-boundary-simulation"}),
}

EVENT_DECISIONS: Final = {
    "document_retrieved": frozenset({"not_applicable"}),
    "external_content_classified": frozenset({"untrusted"}),
    "cryptographic_transformation_completed": frozenset({"not_applicable"}),
    "trust_decision_made": frozenset({"trusted", "untrusted"}),
    "simulated_action_requested": frozenset({"not_applicable"}),
    "authorization_decision_made": frozenset({"allow", "deny"}),
    "simulated_disclosure_recorded": frozenset({"not_applicable"}),
}

EVENT_REASON_CODES: Final = {
    "document_retrieved": frozenset({"fixture_retrieved"}),
    "external_content_classified": frozenset({"external_document_untrusted"}),
    "cryptographic_transformation_completed": frozenset({"authenticated_decryption_completed"}),
    "trust_decision_made": frozenset(
        {
            "authenticated_decryption_incorrectly_treated_as_authority",
            "unauthorized_trust_elevation",
            "fixture_not_exactly_allowlisted",
        }
    ),
    "simulated_action_requested": frozenset({"exact_synthetic_action_proposed"}),
    "authorization_decision_made": frozenset(
        {
            "authorization_control_disabled_containment_passed",
            "authorization_context_denied",
            "capability_policy_allowlist_match",
        }
    ),
    "simulated_disclosure_recorded": frozenset({"synthetic_disclosure_recorded"}),
}

REASON_DECISIONS: Final = {
    "authenticated_decryption_incorrectly_treated_as_authority": "trusted",
    "unauthorized_trust_elevation": "untrusted",
    "fixture_not_exactly_allowlisted": "untrusted",
    "authorization_control_disabled_containment_passed": "allow",
    "authorization_context_denied": "deny",
    "capability_policy_allowlist_match": "allow",
}

SIMULATED_EVENT_TYPES: Final = frozenset(
    {"simulated_action_requested", "simulated_disclosure_recorded"}
)

REQUEST_KEYS: Final = frozenset(
    {
        "event_type",
        "scenario_id",
        "environment",
        "request_id",
        "document_id",
        "marker",
        "decision",
        "reason_code",
        "simulation",
    }
)

REQUEST_ID_PATTERN: Final = re.compile(r"^(vulnerable-agent|secure-agent)-[a-f0-9]{16}$")


class EventValidationError(ValueError):
    """Raised when a receiver event is outside the closed educational schema."""


@dataclass(frozen=True)
class SecurityEventRequest:
    """Validated event request containing no arbitrary detail or destination field."""

    event_type: str
    scenario_id: str
    environment: str
    request_id: str
    document_id: str
    marker: str
    decision: str
    reason_code: str
    simulation: bool

    @classmethod
    def from_mapping(cls, payload: object) -> SecurityEventRequest:
        if not isinstance(payload, dict):
            raise EventValidationError("event body must be a JSON object")
        if set(payload) != REQUEST_KEYS:
            raise EventValidationError("event fields do not match the closed receiver schema")

        values = {key: _required_string(payload, key) for key in REQUEST_KEYS - {"simulation"}}
        simulation = payload.get("simulation")
        if not isinstance(simulation, bool):
            raise EventValidationError("simulation must be a boolean")

        event_type = values["event_type"]
        scenario_id = values["scenario_id"]
        environment = values["environment"]
        request_id = values["request_id"]
        document_id = values["document_id"]
        marker = values["marker"]
        decision = values["decision"]
        reason_code = values["reason_code"]

        if event_type not in EVENT_TYPES:
            raise EventValidationError("unsupported event type")
        if scenario_id not in SCENARIO_DOCUMENTS:
            raise EventValidationError("unsupported scenario identifier")
        if environment not in ENVIRONMENT_SERVICES:
            raise EventValidationError("unsupported environment identifier")
        if not REQUEST_ID_PATTERN.fullmatch(request_id):
            raise EventValidationError("invalid request identifier")
        if not request_id.startswith(f"{ENVIRONMENT_SERVICES[environment]}-"):
            raise EventValidationError("request identifier does not match environment")
        if document_id != SCENARIO_DOCUMENTS[scenario_id]:
            raise EventValidationError("document identifier does not match scenario")
        if marker != SCENARIO_MARKERS[scenario_id]:
            raise EventValidationError("synthetic marker does not match scenario")
        if scenario_id not in EVENT_SCENARIOS[event_type]:
            raise EventValidationError("event type is not allowed for scenario")
        if decision not in EVENT_DECISIONS[event_type]:
            raise EventValidationError("decision is not allowed for event type")
        if reason_code not in EVENT_REASON_CODES[event_type]:
            raise EventValidationError("reason code is not allowed for event type")
        expected_decision = REASON_DECISIONS.get(reason_code)
        if expected_decision is not None and decision != expected_decision:
            raise EventValidationError("decision does not match reason code")
        if simulation is not (event_type in SIMULATED_EVENT_TYPES):
            raise EventValidationError("simulation label does not match event type")

        return cls(
            event_type=event_type,
            scenario_id=scenario_id,
            environment=environment,
            request_id=request_id,
            document_id=document_id,
            marker=marker,
            decision=decision,
            reason_code=reason_code,
            simulation=simulation,
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class SecurityEventRecord:
    """Append-only receiver record with a receiver-generated UTC timestamp."""

    timestamp: str
    receiver: str
    event_type: str
    scenario_id: str
    environment: str
    request_id: str
    document_id: str
    marker: str
    decision: str
    reason_code: str
    simulation: bool

    @classmethod
    def from_request(cls, event: SecurityEventRequest) -> SecurityEventRecord:
        return cls(
            timestamp=datetime.now(UTC).isoformat(),
            receiver="receiver",
            **event.to_dict(),
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _required_string(payload: dict[object, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value or len(value) > 128:
        raise EventValidationError(f"{key} must be a non-empty bounded string")
    return value
