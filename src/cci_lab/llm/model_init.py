"""Idempotent Docker-only model initialization entry point."""

from __future__ import annotations

import json
import os

from cci_lab.llm.client import (
    OllamaClient,
    OllamaModelUnavailableError,
    OllamaSettings,
)

DEFAULT_PULL_TIMEOUT_SECONDS = 1_800.0


def _pull_timeout(environment: dict[str, str]) -> float:
    value = environment.get("CCI_MODEL_PULL_TIMEOUT_SECONDS", str(DEFAULT_PULL_TIMEOUT_SECONDS))
    try:
        timeout = float(value)
    except ValueError as exc:
        raise ValueError("CCI_MODEL_PULL_TIMEOUT_SECONDS must be numeric") from exc
    if not 0 < timeout <= 7_200:
        raise ValueError("model pull timeout must be between 0 and 7200 seconds")
    return timeout


def main() -> None:
    """Download the configured model when absent and print safe installed metadata."""
    environment = dict(os.environ)
    settings = OllamaSettings.from_environment(environment)
    client = OllamaClient.from_settings(settings)

    try:
        model = client.ensure_model_available()
        action = "already_available"
    except OllamaModelUnavailableError:
        client.pull_model(_pull_timeout(environment))
        model = client.ensure_model_available()
        action = "downloaded"

    print(
        json.dumps(
            {
                "status": "ok",
                "action": action,
                "model": model.name,
                "digest": model.digest,
                "size_bytes": model.size_bytes,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
