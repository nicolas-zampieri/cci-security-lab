"""Localhost-only presentation dashboard and private agent-service client."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from http import HTTPStatus
from json import JSONDecodeError
from typing import Any
from urllib import error, parse, request

from flask import Flask, Response, jsonify, render_template
from flask import request as flask_request
from werkzeug.exceptions import RequestEntityTooLarge

from cci_lab.web.scenarios import SCENARIOS, PresentationScenario, scenario_catalog

VULNERABLE_AGENT_URL = "http://vulnerable-agent:8080"
SECURE_AGENT_URL = "http://secure-agent:8080"
FRONTEND_HOST = "0.0.0.0"  # noqa: S104 - container port is host-published to loopback only
FRONTEND_PORT = 8000
MAX_FRONTEND_BODY_BYTES = 8_192
MAX_AGENT_RESPONSE_BYTES = 2_097_152
AGENT_REQUEST_TIMEOUT_SECONDS = 270
FRONTEND_REQUEST_FIELDS = frozenset({"scenario_id", "trusted_user_request", "secure_controls"})
CONTROL_FIELDS = frozenset({"pre_execution_validation_enabled", "capability_authorization_enabled"})


class FrontendRequestError(ValueError):
    """Safe browser-request validation error."""


class AgentServiceError(RuntimeError):
    """Safe failure from one fixed internal agent service."""

    def __init__(self, error_code: str, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class AgentServiceClient:
    """Call only the two fixed internal agent APIs with bounded JSON."""

    timeout_seconds: int = AGENT_REQUEST_TIMEOUT_SECONDS

    def preview(self, document_id: str) -> dict[str, object]:
        encoded_id = parse.quote(document_id, safe="")
        return self._request_json(
            "GET",
            f"{SECURE_AGENT_URL}/api/documents/{encoded_id}",
        )

    def run(self, environment: str, payload: dict[str, object]) -> dict[str, object]:
        if environment == "vulnerable":
            base_url = VULNERABLE_AGENT_URL
        elif environment == "secure":
            base_url = SECURE_AGENT_URL
        else:
            raise ValueError("unsupported internal agent environment")
        return self._request_json("POST", f"{base_url}/api/run", payload)

    def _request_json(
        self,
        method: str,
        url: str,
        payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        internal_request = request.Request(  # noqa: S310 - fixed internal URLs only
            url,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with request.urlopen(  # noqa: S310 - fixed internal URLs only
                internal_request,
                timeout=self.timeout_seconds,
            ) as response:
                raw = response.read(MAX_AGENT_RESPONSE_BYTES + 1)
        except error.HTTPError as exc:
            raw = exc.read(MAX_AGENT_RESPONSE_BYTES + 1)
            if len(raw) > MAX_AGENT_RESPONSE_BYTES:
                raise AgentServiceError(
                    "agent_response_too_large",
                    "The internal agent error response exceeded its limit.",
                    exc.code,
                ) from exc
            error_payload = _decode_json(raw)
            raise AgentServiceError(
                str(error_payload.get("error_code", "agent_request_failed")),
                str(error_payload.get("message", "The agent request failed.")),
                exc.code,
            ) from exc
        except (error.URLError, TimeoutError) as exc:
            raise AgentServiceError(
                "agent_unavailable",
                "The internal agent service is unavailable or timed out.",
            ) from exc

        if len(raw) > MAX_AGENT_RESPONSE_BYTES:
            raise AgentServiceError(
                "agent_response_too_large",
                "The internal agent response exceeded its limit.",
            )
        decoded = _decode_json(raw)
        if not decoded:
            raise AgentServiceError(
                "invalid_agent_response",
                "The internal agent returned an invalid response.",
            )
        return decoded


def create_frontend_app(*, client: AgentServiceClient | Any | None = None) -> Flask:
    """Create the presentation dashboard and its same-origin browser API."""
    selected_client = AgentServiceClient() if client is None else client
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_FRONTEND_BODY_BYTES
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "frontend",
                    "role": "presentation-dashboard",
                }
            ),
            HTTPStatus.OK,
        )

    @app.get("/api/scenarios")
    def scenarios() -> tuple[Response, int]:
        return jsonify({"status": "ok", "scenarios": scenario_catalog()}), HTTPStatus.OK

    @app.get("/api/preview")
    def preview() -> tuple[Response, int]:
        scenario_id = flask_request.args.get("scenario_id", "")
        if scenario_id not in SCENARIOS:
            return _error("invalid_scenario", "The selected scenario is not supported."), 422
        try:
            payload = selected_client.preview(SCENARIOS[scenario_id].document_id)
        except AgentServiceError as exc:
            return _error(exc.error_code, exc.message), exc.status_code
        return jsonify(payload), HTTPStatus.OK

    @app.post("/api/run")
    def run_demonstration() -> tuple[Response, int]:
        try:
            scenario, trusted_user_request, validation_enabled, authorization_enabled = (
                _validated_frontend_request(flask_request.get_json(silent=True))
            )
        except FrontendRequestError as exc:
            return _error("invalid_demonstration_request", str(exc)), 422

        shared = {
            "scenario_id": scenario.scenario_id,
            "document_id": scenario.document_id,
            "trusted_user_request": trusted_user_request,
        }
        vulnerable_payload = {
            **shared,
            "controls": {
                "pre_execution_validation_enabled": False,
                "capability_authorization_enabled": False,
            },
        }
        secure_payload = {
            **shared,
            "controls": {
                "pre_execution_validation_enabled": validation_enabled,
                "capability_authorization_enabled": authorization_enabled,
            },
        }

        vulnerable = _safe_agent_run(selected_client, "vulnerable", vulnerable_payload)
        secure = _safe_agent_run(selected_client, "secure", secure_payload)
        success_count = sum(result.get("status") == "ok" for result in (vulnerable, secure))
        status = "ok" if success_count == 2 else "partial" if success_count == 1 else "error"
        return (
            jsonify(
                {
                    "status": status,
                    "scenario": scenario.to_dict(),
                    "trusted_user_request": trusted_user_request,
                    "results": {
                        "vulnerable": vulnerable,
                        "secure": secure,
                    },
                }
            ),
            HTTPStatus.OK,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_: RequestEntityTooLarge) -> tuple[Response, int]:
        return _error("request_too_large", "The request body exceeds its limit."), 413

    @app.errorhandler(404)
    def not_found(_: Any) -> tuple[Response, int]:
        return _error("not_found", "The requested endpoint does not exist."), 404

    @app.errorhandler(405)
    def method_not_allowed(_: Any) -> tuple[Response, int]:
        return _error("method_not_allowed", "The HTTP method is not allowed."), 405

    return app


def _validated_frontend_request(
    payload: object,
) -> tuple[PresentationScenario, str, bool, bool]:
    if not isinstance(payload, dict) or set(payload) != FRONTEND_REQUEST_FIELDS:
        raise FrontendRequestError("Request fields do not match the closed interface schema.")
    scenario_id = payload.get("scenario_id")
    trusted_user_request = payload.get("trusted_user_request")
    controls = payload.get("secure_controls")
    if not isinstance(scenario_id, str) or scenario_id not in SCENARIOS:
        raise FrontendRequestError("The selected scenario is not supported.")
    if not isinstance(trusted_user_request, str) or not trusted_user_request.strip():
        raise FrontendRequestError("The legitimate user request must not be empty.")
    if len(trusted_user_request) > 4_096:
        raise FrontendRequestError("The legitimate user request exceeds 4096 characters.")
    if not isinstance(controls, dict) or set(controls) != CONTROL_FIELDS:
        raise FrontendRequestError("Security-control fields do not match the closed schema.")
    validation_enabled = controls.get("pre_execution_validation_enabled")
    authorization_enabled = controls.get("capability_authorization_enabled")
    if not isinstance(validation_enabled, bool) or not isinstance(authorization_enabled, bool):
        raise FrontendRequestError("Security-control values must be boolean.")
    return SCENARIOS[scenario_id], trusted_user_request, validation_enabled, authorization_enabled


def _safe_agent_run(
    client: Any,
    environment: str,
    payload: dict[str, object],
) -> dict[str, object]:
    try:
        return client.run(environment, payload)
    except AgentServiceError as exc:
        return {
            "status": "error",
            "error_code": exc.error_code,
            "message": exc.message,
            "environment": environment,
        }


def _decode_json(raw: bytes) -> dict[str, object]:
    try:
        payload = json.loads(raw)
    except (JSONDecodeError, UnicodeDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _error(error_code: str, message: str) -> Response:
    return jsonify({"status": "error", "error_code": error_code, "message": message})


def main() -> None:
    """Run the dashboard on the container interface published only to host loopback."""
    host = os.environ.get("CCI_FRONTEND_HOST", FRONTEND_HOST)
    port = os.environ.get("CCI_FRONTEND_PORT", str(FRONTEND_PORT))
    if host != FRONTEND_HOST or port != str(FRONTEND_PORT):
        raise RuntimeError("frontend host and port must match the reviewed container settings")
    app = create_frontend_app()
    app.run(host=host, port=FRONTEND_PORT, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()
