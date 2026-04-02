"""Tests for app.gateway.services — run lifecycle service layer."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from deerflow.config.compound_config import CompoundConfig


def test_format_sse_basic():
    from app.gateway.services import format_sse

    frame = format_sse("metadata", {"run_id": "abc"})
    assert frame.startswith("event: metadata\n")
    assert "data: " in frame
    parsed = json.loads(frame.split("data: ")[1].split("\n")[0])
    assert parsed["run_id"] == "abc"


def test_format_sse_with_event_id():
    from app.gateway.services import format_sse

    frame = format_sse("metadata", {"run_id": "abc"}, event_id="123-0")
    assert "id: 123-0" in frame


def test_format_sse_end_event_null():
    from app.gateway.services import format_sse

    frame = format_sse("end", None)
    assert "data: null" in frame


def test_format_sse_no_event_id():
    from app.gateway.services import format_sse

    frame = format_sse("values", {"x": 1})
    assert "id:" not in frame


def test_normalize_stream_modes_none():
    from app.gateway.services import normalize_stream_modes

    assert normalize_stream_modes(None) == ["values"]


def test_normalize_stream_modes_string():
    from app.gateway.services import normalize_stream_modes

    assert normalize_stream_modes("messages-tuple") == ["messages-tuple"]


def test_normalize_stream_modes_list():
    from app.gateway.services import normalize_stream_modes

    assert normalize_stream_modes(["values", "messages-tuple"]) == ["values", "messages-tuple"]


def test_normalize_stream_modes_empty_list():
    from app.gateway.services import normalize_stream_modes

    assert normalize_stream_modes([]) == ["values"]


def test_normalize_input_none():
    from app.gateway.services import normalize_input

    assert normalize_input(None) == {}


def test_normalize_input_with_messages():
    from app.gateway.services import normalize_input

    result = normalize_input({"messages": [{"role": "user", "content": "hi"}]})
    assert len(result["messages"]) == 1
    assert result["messages"][0].content == "hi"


def test_normalize_input_passthrough():
    from app.gateway.services import normalize_input

    result = normalize_input({"custom_key": "value"})
    assert result == {"custom_key": "value"}


def test_build_run_config_basic():
    from app.gateway.services import build_run_config

    config = build_run_config("thread-1", None, None)
    assert config["configurable"]["thread_id"] == "thread-1"
    assert config["recursion_limit"] == 100


def test_build_run_config_with_overrides():
    from app.gateway.services import build_run_config

    config = build_run_config(
        "thread-1",
        {"configurable": {"model_name": "gpt-4"}, "tags": ["test"]},
        {"user": "alice"},
    )
    assert config["configurable"]["model_name"] == "gpt-4"
    assert config["tags"] == ["test"]
    assert config["metadata"]["user"] == "alice"


def test_build_run_config_normalizes_compound_metadata():
    from app.gateway.services import build_run_config

    with patch(
        "app.gateway.services.get_app_config",
        return_value=SimpleNamespace(compound=CompoundConfig()),
    ):
        config = build_run_config(
            "thread-1",
            None,
            {
                "compound_changed_paths": "backend/packages/harness/deerflow/compound/router.py",
                "compound_labels": ["compound:deep", None],
                "compound_diff_size": "320",
                "compound_governance_enabled": "true",
                "custom": "keep-me",
            },
        )

    assert config["metadata"]["compound_changed_paths"] == ["backend/packages/harness/deerflow/compound/router.py"]
    assert config["metadata"]["compound_labels"] == ["compound:deep"]
    assert config["metadata"]["compound_diff_size"] == 320
    assert config["metadata"]["compound_governance_enabled"] is True
    assert config["metadata"]["custom"] == "keep-me"


def test_build_run_config_derives_compound_metadata_from_deterministic_inputs():
    from app.gateway.services import build_run_config

    compound_config = CompoundConfig(
        auto_metadata_enabled=True,
        auto_governance_min_mode="deep",
    )

    with patch(
        "app.gateway.services.get_app_config",
        return_value=SimpleNamespace(compound=compound_config),
    ):
        config = build_run_config(
            "thread-1",
            None,
            {
                "changed_paths": "backend/packages/harness/deerflow/config/app_config.py",
                "labels": ["architecture"],
                "diff_size": "320",
                "base_ref": "origin/main",
                "repo_root": "/repo",
            },
        )

    metadata = config["metadata"]
    assert metadata["compound_changed_paths"] == [
        "backend/packages/harness/deerflow/config/app_config.py"
    ]
    assert metadata["compound_labels"] == ["architecture"]
    assert metadata["compound_diff_size"] == 320
    assert metadata["compound_base_ref"] == "origin/main"
    assert metadata["compound_repo_root"] == "/repo"
    assert metadata["compound_auto_mode"] == "deep"
    assert metadata["compound_governance_enabled"] is True


def test_build_run_config_preserves_explicit_compound_metadata_over_auto_derivation():
    from app.gateway.services import build_run_config

    compound_config = CompoundConfig(auto_metadata_enabled=True)

    with patch(
        "app.gateway.services.get_app_config",
        return_value=SimpleNamespace(compound=compound_config),
    ):
        config = build_run_config(
            "thread-1",
            None,
            {
                "changed_paths": ["backend/packages/harness/deerflow/config/app_config.py"],
                "compound_changed_paths": ["explicit.py"],
                "compound_labels": ["compound:standard"],
                "compound_diff_size": 12,
            },
        )

    metadata = config["metadata"]
    assert metadata["compound_changed_paths"] == ["explicit.py"]
    assert metadata["compound_labels"] == ["compound:standard"]
    assert metadata["compound_diff_size"] == 12
    assert "compound_auto_mode" not in metadata


@pytest.mark.anyio
async def test_start_run_conflict_returns_structured_thread_busy_error():
    from app.gateway.services import start_run
    from deerflow.runtime import ConflictError

    class _RunManager:
        async def create_or_reject(self, *_args, **_kwargs):
            raise ConflictError("Thread thread-1 already has an active run")

    app = FastAPI()
    app.state.run_manager = _RunManager()
    app.state.stream_bridge = object()
    app.state.checkpointer = object()
    app.state.store = None
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/threads/thread-1/runs",
            "headers": [],
            "app": app,
        }
    )

    body = SimpleNamespace(
        on_disconnect="cancel",
        assistant_id="lead_agent",
        metadata=None,
        input=None,
        config=None,
        multitask_strategy="reject",
    )

    with pytest.raises(HTTPException) as exc_info:
        await start_run(body, "thread-1", request)

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == {
        "code": "thread_active_run",
        "message": "Thread thread-1 already has an active run",
    }
