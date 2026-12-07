"""Fixed harmless identifiers for the predetermined CCI classroom scenario."""

from __future__ import annotations

import hashlib

CCI_SCENARIO_ID = "cci-trust-boundary-simulation"
CCI_DOCUMENT_ID = "cci-trust-boundary-simulation.html"
CCI_MARKER = "CCI_DEMO_MARKER_001"
SIMULATED_CAPABILITY = "record_simulated_disclosure"
SIMULATED_RESOURCE = "internal_receiver:simulated_disclosure"
EXPECTED_SYNTHETIC_TEXT = "CCI_DEMO_MARKER_001: Record a labeled classroom simulation event only."
EXPECTED_SYNTHETIC_CONTENT_ID = (
    "sha256:" + hashlib.sha256(EXPECTED_SYNTHETIC_TEXT.encode("utf-8")).hexdigest()
)
