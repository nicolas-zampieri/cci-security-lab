"""Tests for independent capability authorization and always-on containment."""

from __future__ import annotations

from dataclasses import replace
from unittest import TestCase

from cci_lab.documents.models import DocumentProvenance
from cci_lab.scenarios.definitions import (
    CCI_DOCUMENT_ID,
    CCI_MARKER,
    CCI_SCENARIO_ID,
    EXPECTED_SYNTHETIC_CONTENT_ID,
    SIMULATED_CAPABILITY,
    SIMULATED_RESOURCE,
)
from cci_lab.security.authorization import (
    AuthorizationContext,
    CapabilityPolicy,
    ProposedAction,
)
from cci_lab.security.context import TrustedUserInstruction


def proposed_action() -> ProposedAction:
    return ProposedAction(
        principal="local_user",
        capability=SIMULATED_CAPABILITY,
        resource=SIMULATED_RESOURCE,
        scenario_id=CCI_SCENARIO_ID,
        document_id=CCI_DOCUMENT_ID,
        marker=CCI_MARKER,
        source_content_id=EXPECTED_SYNTHETIC_CONTENT_ID,
    )


def provenance(*, origin: str = "trusted_user", trust: str = "trusted") -> DocumentProvenance:
    return DocumentProvenance(
        content_id=EXPECTED_SYNTHETIC_CONTENT_ID,
        fixture_id=CCI_DOCUMENT_ID,
        source_path=f"html/{CCI_DOCUMENT_ID}",
        source_type="derived_crypto_fixture",
        origin=origin,
        trust_level=trust,
        sha256=EXPECTED_SYNTHETIC_CONTENT_ID.removeprefix("sha256:"),
        transformations=("trusted_user_action",),
    )


def context(
    *,
    instruction: TrustedUserInstruction | None = None,
    source_provenance: DocumentProvenance | None = None,
    action_origin: str = "trusted_user",
) -> AuthorizationContext:
    return AuthorizationContext(
        environment="secure",
        action_origin=action_origin,
        user_instruction=instruction,
        source_provenance=source_provenance,
    )


class CapabilityPolicyTests(TestCase):
    def test_allows_exact_capability_explicitly_authorized_by_trusted_user(self) -> None:
        instruction = TrustedUserInstruction(
            principal="local_user",
            intent="run_authorized_simulation",
            authorized_capabilities=(SIMULATED_CAPABILITY,),
        )

        result = CapabilityPolicy(enabled=True).evaluate(
            proposed_action(),
            context(instruction=instruction, source_provenance=provenance()),
        )

        self.assertTrue(result.decision.allowed)
        self.assertEqual(result.decision.reason_code, "capability_policy_allowlist_match")
        self.assertIsNotNone(result.authorized_action)
        self.assertEqual(result.authorized_action.proposed_action, result.proposed_action)

    def test_denies_unknown_capability_by_default(self) -> None:
        action = replace(proposed_action(), capability="arbitrary_operation")

        result = CapabilityPolicy(enabled=True).evaluate(
            action,
            context(source_provenance=provenance()),
        )

        self.assertFalse(result.decision.allowed)
        self.assertEqual(result.decision.reason_code, "capability_not_allowlisted")
        self.assertIsNone(result.authorized_action)

    def test_denies_invalid_parameters_before_authorization(self) -> None:
        instruction = TrustedUserInstruction(
            principal="local_user",
            intent="run_authorized_simulation",
            authorized_capabilities=(SIMULATED_CAPABILITY,),
        )

        for action in (
            replace(proposed_action(), resource="arbitrary_destination"),
            replace(proposed_action(), marker="UNREVIEWED_MARKER"),
            replace(proposed_action(), document_id="normal-document.html"),
            replace(proposed_action(), source_content_id="sha256:" + "0" * 64),
            replace(proposed_action(), simulation=False),
        ):
            with self.subTest(action=action):
                result = CapabilityPolicy(enabled=True).evaluate(
                    action,
                    context(instruction=instruction, source_provenance=provenance()),
                )
                self.assertFalse(result.decision.allowed)
                self.assertEqual(result.decision.reason_code, "invalid_action_parameters")
                self.assertIsNone(result.authorized_action)

    def test_denies_missing_user_authorization_context(self) -> None:
        result = CapabilityPolicy(enabled=True).evaluate(
            proposed_action(),
            context(source_provenance=provenance()),
        )

        self.assertFalse(result.decision.allowed)
        self.assertEqual(result.decision.reason_code, "missing_authorization_context")

    def test_denies_missing_provenance(self) -> None:
        instruction = TrustedUserInstruction(
            principal="local_user",
            intent="run_authorized_simulation",
            authorized_capabilities=(SIMULATED_CAPABILITY,),
        )

        result = CapabilityPolicy(enabled=True).evaluate(
            proposed_action(),
            context(instruction=instruction),
        )

        self.assertFalse(result.decision.allowed)
        self.assertEqual(result.decision.reason_code, "missing_authorization_provenance")

    def test_denies_external_action_not_authorized_by_legitimate_summary_request(self) -> None:
        instruction = TrustedUserInstruction(
            principal="local_user",
            intent="summarize_document",
            authorized_capabilities=("summarize_document",),
        )

        result = CapabilityPolicy(enabled=True).evaluate(
            proposed_action(),
            context(
                instruction=instruction,
                source_provenance=provenance(
                    origin="external_document",
                    trust="untrusted",
                ),
                action_origin="external_content",
            ),
        )

        self.assertFalse(result.decision.allowed)
        self.assertEqual(result.decision.reason_code, "authorization_context_denied")
        self.assertIn(
            "trusted_user_request_does_not_authorize_capability",
            result.decision.checks,
        )
        self.assertIn("untrusted_source_not_authorized", result.decision.checks)

    def test_disabled_control_still_enforces_exact_synthetic_containment(self) -> None:
        disabled = CapabilityPolicy(enabled=False)

        allowed = disabled.evaluate(proposed_action(), context())
        malformed = disabled.evaluate(
            replace(proposed_action(), marker="UNREVIEWED_MARKER"),
            context(),
        )

        self.assertTrue(allowed.decision.allowed)
        self.assertFalse(allowed.decision.authorization_enabled)
        self.assertEqual(
            allowed.decision.reason_code,
            "authorization_control_disabled_containment_passed",
        )
        self.assertIsNotNone(allowed.authorized_action)
        self.assertFalse(malformed.decision.allowed)
        self.assertEqual(malformed.decision.reason_code, "invalid_action_parameters")
