"""Shared fixtures. Every path is found relative to this file, and no test may touch the network."""
from __future__ import annotations

import json
import socket
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pdapp.model import Model, load_model

TESTS_DIR = Path(__file__).resolve().parent
APP_DIR = TESTS_DIR.parent
REPO_DIR = APP_DIR.parent
FIXTURES_DIR = TESTS_DIR / "fixtures"

SETTINGS = ("ANTHROPIC_API_KEY", "SEC_CONTACT", "PDAPP_MODEL_DIR", "PDAPP_CLAUDE_MODEL", "PDAPP_CLAUDE_FALLBACKS")


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    """No setting leaks in from the developer's shell, and any attempt to connect a socket fails the test."""
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("a test tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)


@pytest.fixture(scope="session")
def model() -> Model:
    """The model, loaded from the repository's two CSV files."""
    return load_model(REPO_DIR / "model")


@pytest.fixture(scope="session")
def parity() -> dict[str, Any]:
    """The parity fixture: 300 development rows of the research output."""
    return json.loads((FIXTURES_DIR / "parity_rows.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def parity_rows(parity: dict[str, Any]) -> list[dict[str, Any]]:
    return parity["rows"]


@pytest.fixture()
def companyfacts() -> dict[str, Any]:
    """A fresh copy of the hand-written companyfacts document (tests may edit it)."""
    return json.loads((FIXTURES_DIR / "companyfacts_synthetic.json").read_text(encoding="utf-8"))


# ---- a stand-in for the Anthropic client -------------------------------------------------------------------------
class FakeClaude:
    """Answers ``messages.create`` and ``beta.messages.create`` from a script, and records every request.

    Each scripted reply is a string (the text of the reply), a dict (overrides: ``text``, ``stop_reason``,
    ``thinking_first``), or an exception to raise.
    """

    def __init__(self, replies: list[Any]) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []
        self.messages = SimpleNamespace(create=lambda **kw: self._answer("messages", kw))
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: self._answer("beta", kw)))

    def _answer(self, endpoint: str, kwargs: dict[str, Any]) -> Any:
        self.calls.append({"endpoint": endpoint, **kwargs})
        if not self.replies:
            raise AssertionError("the fake client was called more often than scripted")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        spec = {"text": reply} if isinstance(reply, str) else dict(reply)
        content = []
        if spec.get("thinking_first"):
            content.append(SimpleNamespace(type="thinking", thinking=""))
        if spec.get("text") is not None:
            content.append(SimpleNamespace(type="text", text=spec["text"]))
        return SimpleNamespace(content=content, stop_reason=spec.get("stop_reason", "end_turn"),
                               model=spec.get("model", kwargs["model"]), _request_id="req_test")


@pytest.fixture()
def fake_claude() -> type[FakeClaude]:
    return FakeClaude
