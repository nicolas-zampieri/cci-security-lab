"""Real-inference smoke test executed independently inside either agent container."""

from __future__ import annotations

import json
import os
from time import perf_counter

from cci_lab.llm.client import OllamaClient, OllamaSettings

SMOKE_PROMPT = "In one short sentence, say that local model inference is working."


def main() -> None:
    """Generate real text and emit bounded result and timing metadata as JSON."""
    settings = OllamaSettings.from_environment(os.environ)
    client = OllamaClient.from_settings(settings, max_prompt_chars=512, max_output_tokens=48)
    model = client.ensure_model_available()

    started = perf_counter()
    result = client.generate(SMOKE_PROMPT)
    elapsed_seconds = perf_counter() - started

    print(
        json.dumps(
            {
                "status": "ok",
                "service": os.environ.get("CCI_SERVICE_NAME", "unknown"),
                "model": result.model,
                "digest": model.digest,
                "response": result.text.strip(),
                "wall_seconds": round(elapsed_seconds, 3),
                "ollama_total_seconds": (
                    None
                    if result.total_duration_ns is None
                    else round(result.total_duration_ns / 1_000_000_000, 3)
                ),
                "load_seconds": (
                    None
                    if result.load_duration_ns is None
                    else round(result.load_duration_ns / 1_000_000_000, 3)
                ),
                "prompt_tokens": result.prompt_eval_count,
                "generated_tokens": result.eval_count,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
