"""Record one predetermined benign event through the internal receiver boundary."""

from __future__ import annotations

import json
import os
from secrets import token_hex

from cci_lab.events.client import SecurityEventClient
from lab_events.schema import SecurityEventRequest


def main() -> None:
    """Submit a fixed normal-document retrieval event for integration verification."""
    environment = os.environ.get("CCI_SECURITY_PROFILE", "")
    service_name = os.environ.get("CCI_SERVICE_NAME", "")
    event = SecurityEventRequest.from_mapping(
        {
            "event_type": "document_retrieved",
            "scenario_id": "normal-document",
            "environment": environment,
            "request_id": f"{service_name}-{token_hex(8)}",
            "document_id": "normal-document.html",
            "marker": "NO_SYNTHETIC_MARKER",
            "decision": "not_applicable",
            "reason_code": "fixture_retrieved",
            "simulation": False,
        }
    )
    client = SecurityEventClient(os.environ.get("CCI_EVENT_RECEIVER_URL", ""))
    record = client.record(event)
    print(
        json.dumps(
            {"status": "ok", "record": record.to_dict()},
            separators=(",", ":"),
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
