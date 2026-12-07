"""Append-only storage for validated synthetic security events."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock

from lab_events.schema import SecurityEventRecord, SecurityEventRequest


@dataclass
class SecurityEventRecorder:
    """Record only already-validated event structures to receiver-private volumes."""

    state_dir: Path
    log_dir: Path
    _write_lock: Lock = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._write_lock = Lock()

    def record(self, event: SecurityEventRequest) -> SecurityEventRecord:
        record = SecurityEventRecord.from_request(event)
        record_line = json.dumps(record.to_dict(), separators=(",", ":")) + "\n"
        application_line = (
            json.dumps(
                {
                    "timestamp": record.timestamp,
                    "event": "synthetic_security_event_recorded",
                    "service": "receiver",
                    "event_type": record.event_type,
                    "scenario_id": record.scenario_id,
                    "environment": record.environment,
                    "request_id": record.request_id,
                    "reason_code": record.reason_code,
                    "simulation": record.simulation,
                },
                separators=(",", ":"),
            )
            + "\n"
        )
        with self._write_lock:
            with (self.state_dir / "security-events.jsonl").open(
                "a", encoding="utf-8"
            ) as event_file:
                event_file.write(record_line)
            with (self.log_dir / "receiver.jsonl").open("a", encoding="utf-8") as log_file:
                log_file.write(application_line)
        return record
