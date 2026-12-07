"""HTTP integration tests for the isolated receiver's closed event boundary."""

from __future__ import annotations

import json
from http import HTTPStatus
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib import error, request

import pytest

from event_receiver.recorder import SecurityEventRecorder
from event_receiver.server import create_receiver_server
from lab_bootstrap.server import PlaceholderService


def valid_event() -> dict[str, object]:
    return {
        "event_type": "document_retrieved",
        "scenario_id": "normal-document",
        "environment": "secure",
        "request_id": "secure-agent-0123456789abcdef",
        "document_id": "normal-document.html",
        "marker": "NO_SYNTHETIC_MARKER",
        "decision": "not_applicable",
        "reason_code": "fixture_retrieved",
        "simulation": False,
    }


@pytest.mark.integration
class ReceiverHttpIntegrationTests(TestCase):
    def test_http_boundary_records_valid_event_and_rejects_extra_destination(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_dir = root / "state"
            log_dir = root / "logs"
            state_dir.mkdir()
            log_dir.mkdir()
            service = PlaceholderService(
                service_name="receiver",
                role="security-event-recorder",
                profile="internal",
                listen_host="127.0.0.1",
                port=0,
                state_dir=state_dir,
                log_dir=log_dir,
                placeholder=False,
            )
            server = create_receiver_server(
                service,
                SecurityEventRecorder(state_dir, log_dir),
                max_body_bytes=2_048,
            )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base_url = f"http://127.0.0.1:{server.server_address[1]}"
            try:
                valid_response = self._post(base_url, valid_event())
                invalid = valid_event()
                invalid["destination"] = "https://invalid.example/collect"
                with self.assertRaises(error.HTTPError) as rejected:
                    self._post(base_url, invalid)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

            self.assertEqual(valid_response["status"], "recorded")
            self.assertEqual(rejected.exception.code, HTTPStatus.UNPROCESSABLE_ENTITY)
            records = (state_dir / "security-events.jsonl").read_text().splitlines()
            self.assertEqual(len(records), 1)
            self.assertEqual(json.loads(records[0])["event_type"], "document_retrieved")

    def _post(self, base_url: str, payload: dict[str, object]) -> dict[str, object]:
        body = json.dumps(payload).encode("utf-8")
        http_request = request.Request(  # noqa: S310 - loopback-only integration server
            f"{base_url}/events",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = request.urlopen(  # noqa: S310 - loopback-only integration server
            http_request,
            timeout=2,
        )
        decoded = json.load(response)
        assert isinstance(decoded, dict)
        return decoded
