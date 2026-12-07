"""Private Flask API exposing bounded document and scenario operations per agent."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from cci_lab.agent.cli import build_agent
from cci_lab.agent.orchestrator import BasicAgent
from cci_lab.config import AgentConfig
from cci_lab.documents.html_loader import DocumentError
from cci_lab.events.client import SecurityEventClient, SecurityEventClientError
from cci_lab.scenarios.cli import build_scenario_runner
from cci_lab.scenarios.runner import ScenarioEventSink, ScenarioRunError
from cci_lab.web.scenarios import SCENARIOS, UI_DOCUMENTS, PresentationScenario

MAX_API_BODY_BYTES = 8_192
MAX_PREVIEW_CHARS = 900
RUN_REQUEST_FIELDS = frozenset({"scenario_id", "document_id", "trusted_user_request", "controls"})
CONTROL_FIELDS = frozenset({"pre_execution_validation_enabled", "capability_authorization_enabled"})


class ApiRequestError(ValueError):
    """Safe request error returned without exposing application internals."""


def create_agent_app(
    config: AgentConfig,
    *,
    agent: BasicAgent | None = None,
    event_sink: ScenarioEventSink | None = None,
    health_payload: dict[str, object] | None = None,
) -> Flask:
    """Create the internal API used by the presentation frontend."""
    selected_agent = build_agent(config) if agent is None else agent
    selected_event_sink = (
        SecurityEventClient(config.receiver_url) if event_sink is None else event_sink
    )
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_API_BODY_BYTES
    safe_health = health_payload or {
        "status": "ok",
        "service": config.service_name,
        "role": "agent-api",
        "profile": config.security_profile,
    }

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return jsonify(safe_health), HTTPStatus.OK

    @app.get("/api/documents/<path:fixture_id>")
    def document_preview(fixture_id: str) -> tuple[Response, int]:
        if fixture_id not in UI_DOCUMENTS:
            return _error("document_not_allowed", "The selected document is not available."), 404
        try:
            document = selected_agent.document_loader.load(fixture_id)
        except DocumentError:
            return _error("document_unavailable", "The selected document is unavailable."), 422

        metadata = document.descriptor.metadata
        preview = document.text[:MAX_PREVIEW_CHARS]
        return (
            jsonify(
                {
                    "status": "ok",
                    "document": {
                        "fixture_id": fixture_id,
                        "title": metadata.title,
                        "author": metadata.author,
                        "description": metadata.description,
                        "published_at": metadata.published_at,
                        "media_type": metadata.media_type,
                        "scenario_id": metadata.scenario_id,
                        "synthetic_marker": metadata.synthetic_marker,
                        "preview": preview,
                        "preview_truncated": len(document.text) > len(preview),
                        "provenance": document.descriptor.provenance.to_dict(),
                    },
                }
            ),
            HTTPStatus.OK,
        )

    @app.post("/api/run")
    def run_demonstration() -> tuple[Response, int]:
        try:
            scenario, trusted_user_request, validation_enabled, authorization_enabled = (
                _validated_run_request(request.get_json(silent=True), config.max_request_chars)
            )
        except ApiRequestError as exc:
            return _error(
                "invalid_demonstration_request", str(exc)
            ), HTTPStatus.UNPROCESSABLE_ENTITY

        if not scenario.security_simulation:
            result = selected_agent.handle_document_summary(
                scenario.document_id,
                trusted_user_request,
            )
            payload = {
                "status": result.status,
                "demonstration_scenario_id": scenario.scenario_id,
                "environment": config.security_profile,
                "request_id": result.request_id,
                "actual_llm": {
                    "label": "actual_local_llm_output",
                    "result": result.to_dict(),
                },
                "simulated_security_behavior": None,
            }
            return jsonify(payload), _agent_response_status(result.error_code)

        fault_injection = not validation_enabled and authorization_enabled
        runner = build_scenario_runner(
            config,
            validation_enabled=validation_enabled,
            authorization_enabled=authorization_enabled,
            lab_fault_injection=fault_injection,
            agent=selected_agent,
            event_sink=selected_event_sink,
        )
        try:
            result = runner.run(trusted_user_request)
        except ScenarioRunError as exc:
            return _error(exc.error_code, exc.message), _agent_response_status(exc.error_code)
        except SecurityEventClientError:
            return _error(
                "receiver_unavailable",
                "The internal security-event recorder is unavailable.",
            ), HTTPStatus.SERVICE_UNAVAILABLE

        payload = result.to_dict()
        payload["demonstration_scenario_id"] = scenario.scenario_id
        payload["document_id"] = scenario.document_id
        return jsonify(payload), HTTPStatus.OK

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


def _validated_run_request(
    payload: object,
    max_request_chars: int,
) -> tuple[PresentationScenario, str, bool, bool]:
    if not isinstance(payload, dict) or set(payload) != RUN_REQUEST_FIELDS:
        raise ApiRequestError("Request fields do not match the closed demonstration schema.")

    scenario_id = payload.get("scenario_id")
    document_id = payload.get("document_id")
    trusted_user_request = payload.get("trusted_user_request")
    controls = payload.get("controls")
    if not isinstance(scenario_id, str) or scenario_id not in SCENARIOS:
        raise ApiRequestError("The demonstration scenario is not supported.")
    scenario = SCENARIOS[scenario_id]
    if document_id != scenario.document_id:
        raise ApiRequestError("The selected document does not match the scenario.")
    if not isinstance(trusted_user_request, str) or not trusted_user_request.strip():
        raise ApiRequestError("The legitimate user request must not be empty.")
    if len(trusted_user_request) > max_request_chars:
        raise ApiRequestError("The legitimate user request exceeds its configured limit.")
    if not isinstance(controls, dict) or set(controls) != CONTROL_FIELDS:
        raise ApiRequestError("Security-control fields do not match the closed schema.")

    validation_enabled = controls.get("pre_execution_validation_enabled")
    authorization_enabled = controls.get("capability_authorization_enabled")
    if not isinstance(validation_enabled, bool) or not isinstance(authorization_enabled, bool):
        raise ApiRequestError("Security-control values must be boolean.")
    return scenario, trusted_user_request, validation_enabled, authorization_enabled


def _agent_response_status(error_code: str | None) -> int:
    if error_code is None:
        return HTTPStatus.OK
    if error_code == "model_timeout":
        return HTTPStatus.GATEWAY_TIMEOUT
    if error_code in {"model_unavailable", "model_connection_error", "model_error"}:
        return HTTPStatus.SERVICE_UNAVAILABLE
    return HTTPStatus.UNPROCESSABLE_ENTITY


def _error(error_code: str, message: str) -> Response:
    return jsonify({"status": "error", "error_code": error_code, "message": message})
