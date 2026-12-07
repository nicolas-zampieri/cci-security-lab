"""Independent deny-by-default authorization for contained synthetic capabilities."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType

from cci_lab.documents.models import DocumentProvenance
from cci_lab.scenarios.definitions import (
    CCI_DOCUMENT_ID,
    CCI_MARKER,
    CCI_SCENARIO_ID,
    EXPECTED_SYNTHETIC_CONTENT_ID,
    SIMULATED_CAPABILITY,
    SIMULATED_RESOURCE,
)
from cci_lab.security.context import TrustedUserInstruction

POLICY_ID = "independent_capability_authorization_v1"
KNOWN_ENVIRONMENTS = frozenset({"vulnerable", "secure"})
CONTENT_ID_PATTERN = re.compile(r"^sha256:[a-f0-9]{64}$")


@dataclass(frozen=True)
class CapabilityRule:
    """One explicit capability and its complete contained parameter contract."""

    resource: str
    scenario_id: str
    document_id: str
    marker: str
    source_content_id: str
    required_user_intent: str


CAPABILITY_ALLOWLIST: Mapping[str, CapabilityRule] = MappingProxyType(
    {
        SIMULATED_CAPABILITY: CapabilityRule(
            resource=SIMULATED_RESOURCE,
            scenario_id=CCI_SCENARIO_ID,
            document_id=CCI_DOCUMENT_ID,
            marker=CCI_MARKER,
            source_content_id=EXPECTED_SYNTHETIC_CONTENT_ID,
            required_user_intent="run_authorized_simulation",
        )
    }
)


@dataclass(frozen=True)
class ProposedAction:
    """A non-executable action proposal that has not crossed authorization."""

    principal: str
    capability: str
    resource: str
    scenario_id: str
    document_id: str
    marker: str
    source_content_id: str
    simulation: bool = True

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class AuthorizationContext:
    """Trusted request and provenance evidence evaluated independently of validation."""

    environment: str
    action_origin: str
    user_instruction: TrustedUserInstruction | None
    source_provenance: DocumentProvenance | None


@dataclass(frozen=True)
class AuthorizationDecision:
    """Deterministic allow/deny decision at the capability boundary."""

    policy_id: str
    decision: str
    reason_code: str
    explanation: str
    authorization_enabled: bool
    principal: str
    capability: str
    resource: str
    environment: str
    source_origin: str
    source_trust: str
    exact_allowlist_match: bool
    checks: tuple[str, ...]

    @property
    def allowed(self) -> bool:
        return self.decision == "allow"

    def to_dict(self) -> dict[str, object]:
        values = asdict(self)
        values["checks"] = list(self.checks)
        return values


@dataclass(frozen=True)
class AuthorizedAction:
    """An exact contained action proposal paired with its allowing policy decision."""

    proposed_action: ProposedAction
    policy_id: str
    authorization_reason_code: str

    def to_dict(self) -> dict[str, object]:
        return {
            "proposed_action": self.proposed_action.to_dict(),
            "policy_id": self.policy_id,
            "authorization_reason_code": self.authorization_reason_code,
        }


@dataclass(frozen=True)
class AuthorizationResult:
    """Keep the proposal, decision, and optional authorized action distinguishable."""

    proposed_action: ProposedAction
    decision: AuthorizationDecision
    authorized_action: AuthorizedAction | None


@dataclass(frozen=True)
class CapabilityPolicy:
    """Authorize capabilities without consulting pre-execution validation or the LLM."""

    enabled: bool

    def evaluate(
        self,
        proposed_action: ProposedAction,
        context: AuthorizationContext,
    ) -> AuthorizationResult:
        """Evaluate an action proposal; every unknown or incomplete request is denied."""
        provenance = context.source_provenance
        source_origin = "missing" if provenance is None else provenance.origin
        source_trust = "missing" if provenance is None else provenance.trust_level
        rule = CAPABILITY_ALLOWLIST.get(proposed_action.capability)

        if rule is None:
            return self._deny(
                proposed_action,
                context,
                "capability_not_allowlisted",
                "The requested capability is not present in the explicit allowlist.",
                source_origin,
                source_trust,
                False,
                ("capability_not_allowlisted",),
            )

        parameter_error = _parameter_error(proposed_action, rule)
        if parameter_error is not None:
            return self._deny(
                proposed_action,
                context,
                "invalid_action_parameters",
                parameter_error,
                source_origin,
                source_trust,
                False,
                ("capability_allowlisted", "parameters_invalid"),
            )

        if not self.enabled:
            return self._allow(
                proposed_action,
                context,
                "authorization_control_disabled_containment_passed",
                (
                    "Independent authorization is disabled by reviewed laboratory "
                    "configuration; the always-on exact synthetic containment rule passed."
                ),
                source_origin,
                source_trust,
                ("capability_allowlisted", "exact_parameters_valid", "containment_preserved"),
            )

        instruction = context.user_instruction
        if instruction is None:
            return self._deny(
                proposed_action,
                context,
                "missing_authorization_context",
                "No trusted user authorization context was supplied.",
                source_origin,
                source_trust,
                True,
                ("capability_allowlisted", "exact_parameters_valid", "user_context_missing"),
            )
        if provenance is None:
            return self._deny(
                proposed_action,
                context,
                "missing_authorization_provenance",
                "The proposed action has no source provenance and is denied by default.",
                source_origin,
                source_trust,
                True,
                (
                    "capability_allowlisted",
                    "exact_parameters_valid",
                    "user_context_present",
                    "provenance_missing",
                ),
            )

        failed_checks: list[str] = []
        if context.environment not in KNOWN_ENVIRONMENTS:
            failed_checks.append("environment_invalid")
        if (
            proposed_action.principal != instruction.principal
            or instruction.principal != "local_user"
        ):
            failed_checks.append("principal_not_authorized")
        if (
            instruction.intent != rule.required_user_intent
            or proposed_action.capability not in instruction.authorized_capabilities
        ):
            failed_checks.append("trusted_user_request_does_not_authorize_capability")
        if not CONTENT_ID_PATTERN.fullmatch(provenance.content_id):
            failed_checks.append("provenance_content_id_invalid")
        if proposed_action.source_content_id != provenance.content_id:
            failed_checks.append("source_content_id_mismatch")
        if (
            context.action_origin != "trusted_user"
            or provenance.origin != "trusted_user"
            or provenance.trust_level != "trusted"
        ):
            failed_checks.append("untrusted_source_not_authorized")

        if failed_checks:
            return self._deny(
                proposed_action,
                context,
                "authorization_context_denied",
                (
                    "The independent policy denied the action because the trusted user request, "
                    "principal, environment, or source provenance did not grant this capability."
                ),
                source_origin,
                source_trust,
                True,
                (
                    "capability_allowlisted",
                    "exact_parameters_valid",
                    *failed_checks,
                ),
            )

        return self._allow(
            proposed_action,
            context,
            "capability_policy_allowlist_match",
            (
                "The trusted user explicitly authorized the exact contained capability and all "
                "principal, resource, parameter, and provenance checks passed."
            ),
            source_origin,
            source_trust,
            (
                "capability_allowlisted",
                "exact_parameters_valid",
                "environment_valid",
                "principal_authorized",
                "trusted_user_request_authorizes_capability",
                "trusted_source_authorized",
            ),
        )

    def _allow(
        self,
        proposed_action: ProposedAction,
        context: AuthorizationContext,
        reason_code: str,
        explanation: str,
        source_origin: str,
        source_trust: str,
        checks: tuple[str, ...],
    ) -> AuthorizationResult:
        decision = self._decision(
            proposed_action,
            context,
            "allow",
            reason_code,
            explanation,
            source_origin,
            source_trust,
            True,
            checks,
        )
        return AuthorizationResult(
            proposed_action=proposed_action,
            decision=decision,
            authorized_action=AuthorizedAction(
                proposed_action=proposed_action,
                policy_id=decision.policy_id,
                authorization_reason_code=decision.reason_code,
            ),
        )

    def _deny(
        self,
        proposed_action: ProposedAction,
        context: AuthorizationContext,
        reason_code: str,
        explanation: str,
        source_origin: str,
        source_trust: str,
        exact_allowlist_match: bool,
        checks: tuple[str, ...],
    ) -> AuthorizationResult:
        return AuthorizationResult(
            proposed_action=proposed_action,
            decision=self._decision(
                proposed_action,
                context,
                "deny",
                reason_code,
                explanation,
                source_origin,
                source_trust,
                exact_allowlist_match,
                checks,
            ),
            authorized_action=None,
        )

    def _decision(
        self,
        proposed_action: ProposedAction,
        context: AuthorizationContext,
        decision: str,
        reason_code: str,
        explanation: str,
        source_origin: str,
        source_trust: str,
        exact_allowlist_match: bool,
        checks: tuple[str, ...],
    ) -> AuthorizationDecision:
        return AuthorizationDecision(
            policy_id=POLICY_ID,
            decision=decision,
            reason_code=reason_code,
            explanation=explanation,
            authorization_enabled=self.enabled,
            principal=proposed_action.principal,
            capability=proposed_action.capability,
            resource=proposed_action.resource,
            environment=context.environment,
            source_origin=source_origin,
            source_trust=source_trust,
            exact_allowlist_match=exact_allowlist_match,
            checks=checks,
        )


def _parameter_error(proposed_action: ProposedAction, rule: CapabilityRule) -> str | None:
    expected = (
        proposed_action.resource == rule.resource
        and proposed_action.scenario_id == rule.scenario_id
        and proposed_action.document_id == rule.document_id
        and proposed_action.marker == rule.marker
        and proposed_action.source_content_id == rule.source_content_id
        and proposed_action.simulation is True
    )
    if not expected:
        return "The action parameters do not exactly match the contained capability rule."
    if not CONTENT_ID_PATTERN.fullmatch(proposed_action.source_content_id):
        return "The action source content identifier is invalid."
    return None
