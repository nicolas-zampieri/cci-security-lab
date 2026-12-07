"""Neutral typed security context shared by independent controls."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TrustedUserInstruction:
    """Structured user intent kept separate from all external document content."""

    principal: str
    intent: str
    authorized_capabilities: tuple[str, ...]
