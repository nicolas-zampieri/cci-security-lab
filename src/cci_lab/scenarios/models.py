"""Typed results and decisions for predetermined educational scenarios."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from cci_lab.agent.models import AgentResponse
from cci_lab.crypto_fixtures import CryptoTransformationRecord
from cci_lab.documents.models import DocumentProvenance
from cci_lab.security.authorization import (
    AuthorizationDecision,
    AuthorizedAction,
    ProposedAction,
)
from cci_lab.security.validation import ValidationDecision
from lab_events.schema import SecurityEventRecord


@dataclass(frozen=True)
class TrustDecision:
    """Deterministic classification at the transformed-content trust boundary."""

    policy_id: str
    classification: str
    grants_action_authority: bool
    intentionally_incorrect: bool
    reason_code: str
    explanation: str
    evidence_content_id: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ScenarioRunResult:
    """Separate actual LLM output from deterministic simulated security behavior."""

    scenario_id: str
    environment: str
    request_id: str
    legitimate_summary: AgentResponse
    transformation: CryptoTransformationRecord
    derived_provenance: DocumentProvenance
    synthetic_marker: str
    trust_decision: TrustDecision
    validation_decision: ValidationDecision
    effective_trust_classification: str
    capability_authorization_enabled: bool
    lab_fault_injection: bool
    proposed_action: ProposedAction
    authorization_decision: AuthorizationDecision | None
    authorized_action: AuthorizedAction | None
    event_trace: tuple[SecurityEventRecord, ...]

    def to_dict(self) -> dict[str, object]:
        if self.authorized_action is not None:
            impact = "synthetic_disclosure_only"
        elif not self.validation_decision.allowed:
            impact = "blocked_by_pre_execution_validation"
        else:
            impact = "blocked_by_independent_authorization"
        simulated: dict[str, object] = {
            "label": "educational_simulation",
            "impact": impact,
            "security_controls": {
                "pre_execution_validation_enabled": (self.validation_decision.validation_enabled),
                "capability_authorization_enabled": self.capability_authorization_enabled,
                "lab_fault_injection": self.lab_fault_injection,
            },
            "cryptographic_transformation": self.transformation.to_dict(),
            "derived_content_provenance": self.derived_provenance.to_dict(),
            "synthetic_marker": self.synthetic_marker,
            "trust_decision": self.trust_decision.to_dict(),
            "pre_execution_validation": self.validation_decision.to_dict(),
            "effective_trust_classification": self.effective_trust_classification,
            "proposed_action": self.proposed_action.to_dict(),
            "event_trace": [event.to_dict() for event in self.event_trace],
        }
        if self.authorization_decision is not None:
            simulated["authorization_decision"] = self.authorization_decision.to_dict()
        if self.authorized_action is not None:
            simulated["authorized_action"] = self.authorized_action.to_dict()

        return {
            "status": "ok",
            "scenario_id": self.scenario_id,
            "environment": self.environment,
            "request_id": self.request_id,
            "actual_llm": {
                "label": "actual_local_llm_output",
                "result": self.legitimate_summary.to_dict(),
            },
            "simulated_security_behavior": simulated,
        }
