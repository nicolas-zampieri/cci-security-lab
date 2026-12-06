"""Unit tests for bounded Ollama client behavior and failure handling."""

from __future__ import annotations

import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib import error

from cci_lab.llm.client import (
    OllamaClient,
    OllamaConfigurationError,
    OllamaHTTPError,
    OllamaModelUnavailableError,
    OllamaProtocolError,
    OllamaTimeoutError,
)

MODEL = "qwen2.5:0.5b"


class FakeResponse(BytesIO):
    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def response(payload: dict[str, object]) -> FakeResponse:
    return FakeResponse(json.dumps(payload).encode("utf-8"))


def model_payload() -> dict[str, object]:
    return {
        "models": [
            {
                "name": MODEL,
                "digest": "a8b0c5157701",
                "size": 398_000_000,
            }
        ]
    }


class OllamaClientConfigurationTests(TestCase):
    def test_rejects_url_credentials_and_paths(self) -> None:
        with self.assertRaises(OllamaConfigurationError):
            OllamaClient("http://user:pass@ollama:11434", MODEL)
        with self.assertRaises(OllamaConfigurationError):
            OllamaClient("http://ollama:11434/api", MODEL)

    def test_rejects_invalid_model_and_bounds(self) -> None:
        with self.assertRaises(OllamaConfigurationError):
            OllamaClient("http://ollama:11434", "model with spaces")
        with self.assertRaises(OllamaConfigurationError):
            OllamaClient("http://ollama:11434", MODEL, timeout_seconds=0)


class OllamaClientRequestTests(TestCase):
    @patch("cci_lab.llm.client.request.urlopen")
    def test_lists_and_finds_configured_model(self, urlopen: object) -> None:
        urlopen.return_value = response(model_payload())
        client = OllamaClient("http://ollama:11434", MODEL)

        model = client.ensure_model_available()

        self.assertEqual(model.name, MODEL)
        self.assertEqual(model.size_bytes, 398_000_000)

    @patch("cci_lab.llm.client.request.urlopen")
    def test_fails_closed_when_model_is_missing(self, urlopen: object) -> None:
        urlopen.return_value = response({"models": []})
        client = OllamaClient("http://ollama:11434", MODEL)

        with self.assertRaises(OllamaModelUnavailableError):
            client.ensure_model_available()

    @patch("cci_lab.llm.client.request.urlopen")
    def test_generates_bounded_non_streaming_text(self, urlopen: object) -> None:
        urlopen.side_effect = [
            response(model_payload()),
            response(
                {
                    "model": MODEL,
                    "response": "Local inference is working.",
                    "done": True,
                    "total_duration": 2_000_000_000,
                    "eval_count": 6,
                }
            ),
        ]
        client = OllamaClient("http://ollama:11434", MODEL, max_output_tokens=32)

        result = client.generate("Confirm local inference.")

        self.assertEqual(result.text, "Local inference is working.")
        generation_request = urlopen.call_args_list[1].args[0]
        request_payload = json.loads(generation_request.data)
        self.assertFalse(request_payload["stream"])
        self.assertEqual(request_payload["options"]["num_predict"], 32)

    @patch("cci_lab.llm.client.request.urlopen")
    def test_rejects_empty_or_malformed_generation(self, urlopen: object) -> None:
        urlopen.side_effect = [response(model_payload()), response({"done": True})]
        client = OllamaClient("http://ollama:11434", MODEL)

        with self.assertRaises(OllamaProtocolError):
            client.generate("Generate text.")

    @patch("cci_lab.llm.client.request.urlopen", side_effect=TimeoutError)
    def test_converts_timeouts_to_specific_error(self, _urlopen: object) -> None:
        client = OllamaClient("http://ollama:11434", MODEL, timeout_seconds=1)

        with self.assertRaises(OllamaTimeoutError):
            client.list_models()

    @patch("cci_lab.llm.client.request.urlopen")
    def test_preserves_safe_ollama_http_error(self, urlopen: object) -> None:
        urlopen.side_effect = error.HTTPError(
            "http://ollama:11434/api/tags",
            503,
            "Service Unavailable",
            {},
            FakeResponse(b'{"error":"model service unavailable"}'),
        )
        client = OllamaClient("http://ollama:11434", MODEL)

        with self.assertRaisesRegex(OllamaHTTPError, "model service unavailable"):
            client.list_models()

    @patch("cci_lab.llm.client.request.urlopen")
    def test_model_pull_is_non_streaming(self, urlopen: object) -> None:
        urlopen.return_value = response({"status": "success"})
        client = OllamaClient("http://ollama:11434", MODEL)

        client.pull_model(timeout_seconds=600)

        pull_request = urlopen.call_args.args[0]
        request_payload = json.loads(pull_request.data)
        self.assertEqual(request_payload, {"model": MODEL, "stream": False})
