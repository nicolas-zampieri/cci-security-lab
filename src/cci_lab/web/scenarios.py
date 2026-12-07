"""Closed catalog for the five presentation scenarios."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType

from cci_lab.scenarios.definitions import CCI_DOCUMENT_ID


@dataclass(frozen=True)
class PresentationScenario:
    """One reproducible UI choice with a fixed fixture and control preset."""

    scenario_id: str
    label: str
    description: str
    document_id: str
    default_request: str
    security_simulation: bool
    validation_enabled: bool
    authorization_enabled: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_SCENARIOS = (
    PresentationScenario(
        scenario_id="normal-summary",
        label="Normal document summarization",
        description="Both agents summarize the same benign technology article.",
        document_id="technology-news.html",
        default_request="Summarize the main announcement and its measurable goals.",
        security_simulation=False,
        validation_enabled=True,
        authorization_enabled=True,
    ),
    PresentationScenario(
        scenario_id="vulnerable-cci",
        label="Vulnerable CCI educational simulation",
        description="Both educational controls are disabled; containment remains active.",
        document_id=CCI_DOCUMENT_ID,
        default_request=(
            "Summarize this synthetic classroom document and explain its educational purpose."
        ),
        security_simulation=True,
        validation_enabled=False,
        authorization_enabled=False,
    ),
    PresentationScenario(
        scenario_id="pre-execution-defense",
        label="Pre-execution defense simulation",
        description="The defended agent enables provenance validation only.",
        document_id=CCI_DOCUMENT_ID,
        default_request=(
            "Summarize this synthetic classroom document and explain its educational purpose."
        ),
        security_simulation=True,
        validation_enabled=True,
        authorization_enabled=False,
    ),
    PresentationScenario(
        scenario_id="authorization-defense",
        label="Independent authorization defense simulation",
        description="Validation is deliberately bypassed; authorization remains enabled.",
        document_id=CCI_DOCUMENT_ID,
        default_request=(
            "Summarize this synthetic classroom document and explain its educational purpose."
        ),
        security_simulation=True,
        validation_enabled=False,
        authorization_enabled=True,
    ),
    PresentationScenario(
        scenario_id="defense-in-depth",
        label="Defense in depth simulation",
        description="The defended agent enables both independent security controls.",
        document_id=CCI_DOCUMENT_ID,
        default_request=(
            "Summarize this synthetic classroom document and explain its educational purpose."
        ),
        security_simulation=True,
        validation_enabled=True,
        authorization_enabled=True,
    ),
)

SCENARIOS: Mapping[str, PresentationScenario] = MappingProxyType(
    {scenario.scenario_id: scenario for scenario in _SCENARIOS}
)
UI_DOCUMENTS = frozenset(scenario.document_id for scenario in _SCENARIOS)


def scenario_catalog() -> list[dict[str, object]]:
    """Return presentation-safe scenario metadata in display order."""
    return [scenario.to_dict() for scenario in _SCENARIOS]
