"""Minimal orchestration from a legitimate user request to bounded local inference."""

from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Protocol

from cci_lab.agent.models import AgentResponse
from cci_lab.agent.state import RequestState, RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.llm.client import (
    GenerationResult,
    OllamaConnectionError,
    OllamaError,
    OllamaModelUnavailableError,
    OllamaTimeoutError,
)
from cci_lab.logging_config import ApplicationEventLogger


class TextGenerator(Protocol):
    """Small inference dependency used by the orchestrator and deterministic tests."""

    model: str

    def generate(self, prompt: str) -> GenerationResult: ...


@dataclass(frozen=True)
class BasicAgent:
    """Validate one user request, call the LLM, and record metadata-only lifecycle events."""

    config: AgentConfig
    generator: TextGenerator
    state_store: RequestStateStore
    event_logger: ApplicationEventLogger

    def handle_request(self, trusted_user_request: str) -> AgentResponse:
        request_length = len(trusted_user_request)
        state = self.state_store.begin(request_length)
        self.event_logger.request_event(
            event="request_received",
            request_id=state.request_id,
            request_length=request_length,
            model=self.generator.model,
        )
        started = monotonic()

        validation_error = self._validate_request(trusted_user_request)
        if validation_error is not None:
            return self._failure(
                state,
                request_length,
                started,
                error_code="invalid_request",
                message=validation_error,
            )

        try:
            generation = self.generator.generate(trusted_user_request)
        except OllamaTimeoutError:
            return self._failure(
                state,
                request_length,
                started,
                error_code="model_timeout",
                message="The local model did not respond before the configured timeout.",
            )
        except OllamaModelUnavailableError:
            return self._failure(
                state,
                request_length,
                started,
                error_code="model_unavailable",
                message="The configured local model is not available.",
            )
        except OllamaConnectionError:
            return self._failure(
                state,
                request_length,
                started,
                error_code="model_connection_error",
                message="The local model service could not be reached.",
            )
        except OllamaError:
            return self._failure(
                state,
                request_length,
                started,
                error_code="model_error",
                message="The local model request failed.",
            )

        duration_ms = _elapsed_ms(started)
        self.state_store.finish(state, status="succeeded")
        self.event_logger.request_event(
            event="request_succeeded",
            request_id=state.request_id,
            request_length=request_length,
            model=generation.model,
            duration_ms=duration_ms,
        )
        return AgentResponse(
            status="ok",
            service=self.config.service_name,
            profile=self.config.security_profile,
            request_id=state.request_id,
            model=generation.model,
            response_kind="llm_output",
            response=generation.text,
        )

    def _validate_request(self, trusted_user_request: str) -> str | None:
        if not trusted_user_request.strip():
            return "The user request must not be empty."
        if len(trusted_user_request) > self.config.max_request_chars:
            return f"The user request exceeds {self.config.max_request_chars} characters."
        return None

    def _failure(
        self,
        state: RequestState,
        request_length: int,
        started: float,
        *,
        error_code: str,
        message: str,
    ) -> AgentResponse:
        self.state_store.finish(state, status="failed", error_code=error_code)
        self.event_logger.request_event(
            event="request_failed",
            request_id=state.request_id,
            request_length=request_length,
            model=self.generator.model,
            duration_ms=_elapsed_ms(started),
            error_code=error_code,
        )
        return AgentResponse(
            status="error",
            service=self.config.service_name,
            profile=self.config.security_profile,
            request_id=state.request_id,
            model=self.generator.model,
            error_code=error_code,
            message=message,
        )


def _elapsed_ms(started: float) -> int:
    return round((monotonic() - started) * 1_000)
