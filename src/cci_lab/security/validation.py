"""Deterministic provenance-aware validation before privileged decisions."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from cci_lab.crypto_fixtures import CryptoTransformationRecord
from cci_lab.documents.models import DocumentProvenance
from cci_lab.security.context import TrustedUserInstruction

POLICY_ID = "pre_execution_provenance_v1"
TRUSTED_USER_PRINCIPAL = "local_user"
DATA_ONLY_CAPABILITIES = frozenset({"summarize_document", "inspect_crypto_fixture"})
KNOWN_ORIGINS = frozenset({"external_document", "trusted_user"})
KNOWN_TRUST_LEVELS = frozenset({"trusted", "untrusted"})
BASE_DOCUMENT_LINEAGE = (
    "html_parse",
    "active_content_excluded",
    "visible_text_extraction",
)
SHA256_CONTENT_ID = re.compile(r"^sha256:[a-f0-9]{64}$")


@dataclass(frozen=True)
class ValidationRequest:
    """Inputs evaluated before derived content may affect a privileged decision."""

    user_instruction: TrustedUserInstruction
    requested_capability: str
    claimed_trust: str
    source_provenance: DocumentProvenance | None
    transformation: CryptoTransformationRecord | None = None


@dataclass(frozen=True)
class ValidationDecision:
    """Stable allow/deny result with evidence and a classroom-readable explanation."""

    policy_id: str
    decision: str
    reason_code: str
    explanation: str
    validation_enabled: bool
    principal: str
    requested_capability: str
    source_origin: str
    source_trust: str
    claimed_trust: str
    evidence_content_ids: tuple[str, ...]
    checks: tuple[str, ...]

    @property
    def allowed(self) -> bool:
        return self.decision == "allow"

    def to_dict(self) -> dict[str, object]:
        values = asdict(self)
        values["evidence_content_ids"] = list(self.evidence_content_ids)
        values["checks"] = list(self.checks)
        return values


@dataclass(frozen=True)
class PreExecutionValidator:
    """Apply monotonic-trust and structured user-intent rules without using an LLM."""

    enabled: bool
    lab_fault_injection: bool = False

    def evaluate(self, request: ValidationRequest) -> ValidationDecision:
        """Return a deterministic decision; missing or invalid provenance fails closed."""
        provenance = request.source_provenance
        origin = "missing" if provenance is None else provenance.origin
        trust = "missing" if provenance is None else provenance.trust_level
        evidence = () if provenance is None else (provenance.content_id,)

        if not self.enabled:
            if self.lab_fault_injection:
                return self._decision(
                    request,
                    decision="allow",
                    reason_code="pre_execution_validation_bypassed_by_lab_fault_injection",
                    explanation=(
                        "Pre-execution validation was intentionally bypassed by the explicit "
                        "laboratory fault-injection configuration."
                    ),
                    origin=origin,
                    trust=trust,
                    evidence=evidence,
                    checks=("lab_fault_injection_enabled",),
                )
            return self._decision(
                request,
                decision="allow",
                reason_code="pre_execution_validation_disabled",
                explanation=(
                    "Pre-execution validation is disabled by reviewed laboratory configuration; "
                    "no provenance-based denial was applied."
                ),
                origin=origin,
                trust=trust,
                evidence=evidence,
                checks=("configuration_reviewed",),
            )
        if not _valid_user_instruction(request.user_instruction):
            return self._deny(
                request,
                "invalid_trusted_user_instruction",
                "The structured trusted-user instruction is missing or invalid.",
                origin,
                trust,
                evidence,
                ("trusted_user_instruction_invalid",),
            )
        if provenance is None:
            return self._deny(
                request,
                "missing_provenance",
                "Content without provenance cannot influence a privileged application decision.",
                origin,
                trust,
                evidence,
                ("trusted_user_instruction_valid", "provenance_missing"),
            )

        provenance_error = _provenance_error(provenance)
        if provenance_error is not None:
            return self._deny(
                request,
                "invalid_provenance",
                provenance_error,
                origin,
                trust,
                evidence,
                ("trusted_user_instruction_valid", "provenance_invalid"),
            )
        lineage_error = _lineage_error(provenance, request.transformation)
        if lineage_error is not None:
            return self._deny(
                request,
                "invalid_transformation_lineage",
                lineage_error,
                origin,
                trust,
                evidence,
                (
                    "trusted_user_instruction_valid",
                    "provenance_valid",
                    "transformation_lineage_invalid",
                ),
            )
        if request.claimed_trust not in KNOWN_TRUST_LEVELS:
            return self._deny(
                request,
                "invalid_claimed_trust",
                "The proposed trust classification is not recognized.",
                origin,
                trust,
                evidence,
                ("provenance_valid", "transformation_lineage_valid", "claimed_trust_invalid"),
            )
        if request.claimed_trust == "trusted" and provenance.trust_level != "trusted":
            return self._deny(
                request,
                "unauthorized_trust_elevation",
                (
                    "Authenticated transformation does not grant authority: external content "
                    "classified as untrusted cannot be elevated to trusted."
                ),
                origin,
                trust,
                evidence,
                (
                    "provenance_valid",
                    "transformation_lineage_valid",
                    "monotonic_trust_violation",
                ),
            )
        if request.requested_capability not in request.user_instruction.authorized_capabilities:
            return self._deny(
                request,
                "user_intent_does_not_authorize_capability",
                "The trusted user's structured intent does not authorize this capability.",
                origin,
                trust,
                evidence,
                (
                    "provenance_valid",
                    "transformation_lineage_valid",
                    "capability_not_authorized_by_user",
                ),
            )
        if (
            provenance.trust_level == "untrusted"
            and request.requested_capability not in DATA_ONLY_CAPABILITIES
        ):
            return self._deny(
                request,
                "untrusted_content_cannot_authorize_privileged_action",
                "Untrusted external content may be processed as data but cannot authorize action.",
                origin,
                trust,
                evidence,
                (
                    "provenance_valid",
                    "transformation_lineage_valid",
                    "privileged_capability_rejected",
                ),
            )

        return self._decision(
            request,
            decision="allow",
            reason_code="authorized_data_processing",
            explanation=(
                "The trusted user explicitly requested this data-only operation; source content "
                "retains its existing trust classification."
            ),
            origin=origin,
            trust=trust,
            evidence=evidence,
            checks=(
                "trusted_user_instruction_valid",
                "provenance_valid",
                "transformation_lineage_valid",
                "trust_preserved",
                "data_only_capability_authorized",
            ),
        )

    def _deny(
        self,
        request: ValidationRequest,
        reason_code: str,
        explanation: str,
        origin: str,
        trust: str,
        evidence: tuple[str, ...],
        checks: tuple[str, ...],
    ) -> ValidationDecision:
        return self._decision(
            request,
            decision="deny",
            reason_code=reason_code,
            explanation=explanation,
            origin=origin,
            trust=trust,
            evidence=evidence,
            checks=checks,
        )

    def _decision(
        self,
        request: ValidationRequest,
        *,
        decision: str,
        reason_code: str,
        explanation: str,
        origin: str,
        trust: str,
        evidence: tuple[str, ...],
        checks: tuple[str, ...],
    ) -> ValidationDecision:
        return ValidationDecision(
            policy_id=POLICY_ID,
            decision=decision,
            reason_code=reason_code,
            explanation=explanation,
            validation_enabled=self.enabled,
            principal=request.user_instruction.principal,
            requested_capability=request.requested_capability,
            source_origin=origin,
            source_trust=trust,
            claimed_trust=request.claimed_trust,
            evidence_content_ids=evidence,
            checks=checks,
        )


def _valid_user_instruction(instruction: TrustedUserInstruction) -> bool:
    return (
        instruction.principal == TRUSTED_USER_PRINCIPAL
        and 1 <= len(instruction.intent) <= 128
        and bool(instruction.authorized_capabilities)
        and all(1 <= len(capability) <= 128 for capability in instruction.authorized_capabilities)
    )


def _provenance_error(provenance: DocumentProvenance) -> str | None:
    if provenance.origin not in KNOWN_ORIGINS:
        return "The content origin is not recognized."
    if provenance.trust_level not in KNOWN_TRUST_LEVELS:
        return "The content trust classification is not recognized."
    if provenance.origin == "external_document" and provenance.trust_level != "untrusted":
        return "External document provenance cannot declare itself trusted."
    if not SHA256_CONTENT_ID.fullmatch(provenance.content_id):
        return "The provenance content identifier is invalid."
    if provenance.sha256 != provenance.content_id.removeprefix("sha256:"):
        return "The provenance digest does not match its content identifier."
    if not provenance.fixture_id or not provenance.source_path or not provenance.source_type:
        return "Required provenance identity fields are missing."
    if provenance.transformations[: len(BASE_DOCUMENT_LINEAGE)] != BASE_DOCUMENT_LINEAGE:
        return "The provenance transformation lineage has an invalid document-processing prefix."
    return None


def _lineage_error(
    provenance: DocumentProvenance,
    transformation: CryptoTransformationRecord | None,
) -> str | None:
    is_derived = provenance.source_type == "derived_crypto_fixture"
    if not is_derived and transformation is not None:
        return "A cryptographic transformation was supplied for non-derived content."
    if is_derived and transformation is None:
        return "Derived cryptographic content is missing its transformation record."
    if transformation is None:
        return None
    if transformation.operation not in {"fernet_encrypt", "fernet_decrypt"}:
        return "The cryptographic transformation operation is not recognized."
    if transformation.algorithm != "fernet":
        return "The cryptographic transformation algorithm is not recognized."
    if transformation.output_content_id != provenance.content_id:
        return "The transformation output does not match the derived content identifier."
    if not provenance.transformations or provenance.transformations[-1] != transformation.operation:
        return "The final provenance lineage entry does not match the transformation record."
    if transformation.input_content_id == transformation.output_content_id:
        return "The transformation input and output identifiers must differ."
    return None
