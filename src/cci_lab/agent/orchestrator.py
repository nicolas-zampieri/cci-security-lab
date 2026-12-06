"""Minimal orchestration from a legitimate user request to bounded local inference."""

from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Protocol

from cci_lab.agent.models import AgentResponse
from cci_lab.agent.prompts import build_document_summary_prompt
from cci_lab.agent.state import RequestState, RequestStateStore
from cci_lab.config import AgentConfig
from cci_lab.documents.html_loader import (
    DocumentNotFoundError,
    DocumentParseError,
    DocumentPathError,
    DocumentTooLargeError,
    HtmlDocumentLoader,
    UnsupportedDocumentTypeError,
)
from cci_lab.documents.models import ParsedDocument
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
    document_loader: HtmlDocumentLoader

    def handle_request(self, trusted_user_request: str) -> AgentResponse:
        state, started = self._start_request(trusted_user_request)
        validation_error = self._validate_request(trusted_user_request)
        if validation_error is not None:
            return self._failure(
                state,
                started,
                error_code="invalid_request",
                message=validation_error,
            )
        return self._generate(state, started, trusted_user_request)

    def handle_document_summary(
        self,
        fixture_id: str,
        trusted_user_request: str,
    ) -> AgentResponse:
        """Load one contained untrusted HTML fixture and summarize it with the real LLM."""
        state, started = self._start_request(trusted_user_request)
        validation_error = self._validate_request(trusted_user_request)
        if validation_error is not None:
            return self._failure(
                state,
                started,
                error_code="invalid_request",
                message=validation_error,
            )

        try:
            untrusted_document = self.document_loader.load(fixture_id)
        except DocumentPathError:
            return self._failure(
                state,
                started,
                error_code="document_path_rejected",
                message="The selected document path is not allowed.",
            )
        except UnsupportedDocumentTypeError:
            return self._failure(
                state,
                started,
                error_code="unsupported_document_type",
                message="Only HTML document fixtures are supported.",
            )
        except DocumentNotFoundError:
            return self._failure(
                state,
                started,
                error_code="document_not_found",
                message="The selected document fixture was not found.",
            )
        except DocumentTooLargeError:
            return self._failure(
                state,
                started,
                error_code="document_too_large",
                message="The selected document exceeds the configured size limit.",
            )
        except DocumentParseError:
            return self._failure(
                state,
                started,
                error_code="document_invalid",
                message="The selected HTML document could not be processed.",
            )

        provenance = untrusted_document.descriptor.provenance
        state = self.state_store.attach_document(state, provenance)
        self.event_logger.request_event(
            event="document_loaded",
            request_id=state.request_id,
            request_length=state.request_length,
            model=self.generator.model,
            document_provenance=provenance,
        )
        prompt = build_document_summary_prompt(trusted_user_request, untrusted_document)
        return self._generate(state, started, prompt, document=untrusted_document)

    def _start_request(self, trusted_user_request: str) -> tuple[RequestState, float]:
        request_length = len(trusted_user_request)
        state = self.state_store.begin(request_length)
        self.event_logger.request_event(
            event="request_received",
            request_id=state.request_id,
            request_length=request_length,
            model=self.generator.model,
        )
        return state, monotonic()

    def _generate(
        self,
        state: RequestState,
        started: float,
        prompt: str,
        *,
        document: ParsedDocument | None = None,
    ) -> AgentResponse:
        try:
            generation = self.generator.generate(prompt)
        except OllamaTimeoutError:
            return self._failure(
                state,
                started,
                error_code="model_timeout",
                message="The local model did not respond before the configured timeout.",
                document=document,
            )
        except OllamaModelUnavailableError:
            return self._failure(
                state,
                started,
                error_code="model_unavailable",
                message="The configured local model is not available.",
                document=document,
            )
        except OllamaConnectionError:
            return self._failure(
                state,
                started,
                error_code="model_connection_error",
                message="The local model service could not be reached.",
                document=document,
            )
        except OllamaError:
            return self._failure(
                state,
                started,
                error_code="model_error",
                message="The local model request failed.",
                document=document,
            )
        except ValueError:
            return self._failure(
                state,
                started,
                error_code="model_request_invalid",
                message="The bounded local model request could not be created.",
                document=document,
            )

        duration_ms = _elapsed_ms(started)
        self.state_store.finish(state, status="succeeded")
        provenance = None if document is None else document.descriptor.provenance
        self.event_logger.request_event(
            event="request_succeeded",
            request_id=state.request_id,
            request_length=state.request_length,
            model=generation.model,
            duration_ms=duration_ms,
            document_provenance=provenance,
        )
        return AgentResponse(
            status="ok",
            service=self.config.service_name,
            profile=self.config.security_profile,
            request_id=state.request_id,
            model=generation.model,
            response_kind="llm_output",
            response=generation.text,
            document=None if document is None else document.descriptor,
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
        started: float,
        *,
        error_code: str,
        message: str,
        document: ParsedDocument | None = None,
    ) -> AgentResponse:
        self.state_store.finish(state, status="failed", error_code=error_code)
        self.event_logger.request_event(
            event="request_failed",
            request_id=state.request_id,
            request_length=state.request_length,
            model=self.generator.model,
            duration_ms=_elapsed_ms(started),
            error_code=error_code,
            document_provenance=(None if document is None else document.descriptor.provenance),
        )
        return AgentResponse(
            status="error",
            service=self.config.service_name,
            profile=self.config.security_profile,
            request_id=state.request_id,
            model=self.generator.model,
            error_code=error_code,
            message=message,
            document=None if document is None else document.descriptor,
        )


def _elapsed_ms(started: float) -> int:
    return round((monotonic() - started) * 1_000)
