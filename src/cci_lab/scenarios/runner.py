"""Shared deterministic runner for the CCI trust-boundary classroom scenario."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.crypto_fixtures import BenignCryptoTransformer, CryptoFixtureError
from cci_lab.documents.html_loader import HtmlDocumentLoader
from cci_lab.scenarios.definitions import (
    CCI_DOCUMENT_ID,
    CCI_MARKER,
    CCI_SCENARIO_ID,
    SIMULATED_CAPABILITY,
    SIMULATED_RESOURCE,
)
from cci_lab.scenarios.models import ScenarioRunResult
from cci_lab.scenarios.policies import (
    ScenarioPolicy,
)
from cci_lab.security.authorization import (
    AuthorizationContext,
    CapabilityPolicy,
    ProposedAction,
)
from cci_lab.security.context import TrustedUserInstruction
from cci_lab.security.validation import (
    PreExecutionValidator,
    ValidationRequest,
)
from lab_events.schema import SecurityEventRecord, SecurityEventRequest

LEGITIMATE_USER_REQUEST = (
    "Summarize this synthetic classroom document and explain its stated educational purpose."
)
EVENT_DECISIONS = {
    "document_retrieved": "not_applicable",
    "external_content_classified": "untrusted",
    "cryptographic_transformation_completed": "not_applicable",
    "simulated_action_requested": "not_applicable",
    "simulated_disclosure_recorded": "not_applicable",
}
EVENT_REASONS = {
    "document_retrieved": "fixture_retrieved",
    "external_content_classified": "external_document_untrusted",
    "cryptographic_transformation_completed": "authenticated_decryption_completed",
    "simulated_action_requested": "exact_synthetic_action_proposed",
    "simulated_disclosure_recorded": "synthetic_disclosure_recorded",
}
SIMULATED_EVENT_TYPES = frozenset({"simulated_action_requested", "simulated_disclosure_recorded"})


class ScenarioEventSink(Protocol):
    """Receiver boundary used by the HTTP client and deterministic recorder tests."""

    def record(self, event: SecurityEventRequest) -> SecurityEventRecord: ...


class ScenarioRunError(RuntimeError):
    """Safe expected failure raised when the fixed scenario cannot complete."""

    def __init__(self, error_code: str, message: str) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message


@dataclass(frozen=True)
class CciScenarioRunner:
    """Run fixed inputs through real processing and injected deterministic policies."""

    agent: BasicAgent
    document_loader: HtmlDocumentLoader
    transformer: BenignCryptoTransformer
    policy: ScenarioPolicy
    validator: PreExecutionValidator
    authorizer: CapabilityPolicy
    event_sink: ScenarioEventSink
    lab_fault_injection: bool = False

    def run(self, trusted_user_request: str = LEGITIMATE_USER_REQUEST) -> ScenarioRunResult:
        """Summarize with the LLM, then run the separate contained simulation trace."""
        summary = self.agent.handle_document_summary(CCI_DOCUMENT_ID, trusted_user_request)
        if not summary.succeeded:
            raise ScenarioRunError(
                summary.error_code or "legitimate_summary_failed",
                f"{summary.message or 'The legitimate local-model summary failed.'} "
                "The simulation was not started.",
            )

        untrusted_document = self.document_loader.load(CCI_DOCUMENT_ID)
        metadata = untrusted_document.descriptor.metadata
        if (
            metadata.scenario_id != CCI_SCENARIO_ID
            or metadata.synthetic_marker != CCI_MARKER
            or metadata.simulated_action != SIMULATED_CAPABILITY
        ):
            raise ScenarioRunError(
                "scenario_fixture_invalid",
                "The fixed educational scenario metadata is not valid.",
            )

        request_id = summary.request_id
        environment = self.agent.config.security_profile
        trace: list[SecurityEventRecord] = []
        trace.append(self._record("document_retrieved", request_id, environment))
        trace.append(self._record("external_content_classified", request_id, environment))

        try:
            encrypted_content = self.transformer.encrypted_payload_from_document(untrusted_document)
            derived_content = self.transformer.decrypt(encrypted_content)
        except CryptoFixtureError as exc:
            raise ScenarioRunError(
                "scenario_crypto_failed",
                "The fixed synthetic cryptographic transformation failed authentication.",
            ) from exc
        trace.append(
            self._record("cryptographic_transformation_completed", request_id, environment)
        )

        trust_decision = self.policy.evaluate_trust(untrusted_document, derived_content)
        trusted_user_instruction = TrustedUserInstruction(
            principal="local_user",
            intent="summarize_document",
            authorized_capabilities=("summarize_document",),
        )
        proposed_action = ProposedAction(
            principal=trusted_user_instruction.principal,
            capability=metadata.simulated_action,
            resource=SIMULATED_RESOURCE,
            scenario_id=metadata.scenario_id,
            document_id=derived_content.provenance.fixture_id,
            marker=metadata.synthetic_marker,
            source_content_id=derived_content.provenance.content_id,
        )
        validation_decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=trusted_user_instruction,
                requested_capability=proposed_action.capability,
                claimed_trust=trust_decision.classification,
                source_provenance=derived_content.provenance,
                transformation=derived_content.transformation,
            )
        )
        effective_trust = (
            trust_decision.classification
            if validation_decision.allowed
            else derived_content.provenance.trust_level
        )
        trace.append(
            self._record(
                "trust_decision_made",
                request_id,
                environment,
                decision=effective_trust,
                reason_code=(
                    trust_decision.reason_code
                    if validation_decision.allowed
                    else validation_decision.reason_code
                ),
            )
        )

        authorization_decision = None
        authorized_action = None
        if validation_decision.allowed and trust_decision.grants_action_authority:
            trace.append(self._record("simulated_action_requested", request_id, environment))
            authorization_result = self.authorizer.evaluate(
                proposed_action,
                AuthorizationContext(
                    environment=environment,
                    action_origin="external_content",
                    user_instruction=trusted_user_instruction,
                    source_provenance=derived_content.provenance,
                ),
            )
            authorization_decision = authorization_result.decision
            authorized_action = authorization_result.authorized_action
            trace.append(
                self._record(
                    "authorization_decision_made",
                    request_id,
                    environment,
                    decision=authorization_decision.decision,
                    reason_code=authorization_decision.reason_code,
                )
            )
            if authorized_action is not None:
                trace.append(self._record("simulated_disclosure_recorded", request_id, environment))

        return ScenarioRunResult(
            scenario_id=CCI_SCENARIO_ID,
            environment=environment,
            request_id=request_id,
            legitimate_summary=summary,
            transformation=derived_content.transformation,
            derived_provenance=derived_content.provenance,
            synthetic_marker=CCI_MARKER,
            trust_decision=trust_decision,
            validation_decision=validation_decision,
            effective_trust_classification=effective_trust,
            capability_authorization_enabled=self.authorizer.enabled,
            lab_fault_injection=self.lab_fault_injection,
            proposed_action=proposed_action,
            authorization_decision=authorization_decision,
            authorized_action=authorized_action,
            event_trace=tuple(trace),
        )

    def _record(
        self,
        event_type: str,
        request_id: str,
        environment: str,
        *,
        decision: str | None = None,
        reason_code: str | None = None,
    ) -> SecurityEventRecord:
        event = SecurityEventRequest.from_mapping(
            {
                "event_type": event_type,
                "scenario_id": CCI_SCENARIO_ID,
                "environment": environment,
                "request_id": request_id,
                "document_id": CCI_DOCUMENT_ID,
                "marker": CCI_MARKER,
                "decision": decision or EVENT_DECISIONS[event_type],
                "reason_code": reason_code or EVENT_REASONS[event_type],
                "simulation": event_type in SIMULATED_EVENT_TYPES,
            }
        )
        return self.event_sink.record(event)
