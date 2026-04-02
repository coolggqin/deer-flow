from unittest.mock import patch

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.gateway.routers import threads
from deerflow.config.paths import Paths


def test_delete_thread_data_removes_thread_directory(tmp_path):
    paths = Paths(tmp_path)
    thread_dir = paths.thread_dir("thread-cleanup")
    workspace = paths.sandbox_work_dir("thread-cleanup")
    uploads = paths.sandbox_uploads_dir("thread-cleanup")
    outputs = paths.sandbox_outputs_dir("thread-cleanup")

    for directory in [workspace, uploads, outputs]:
        directory.mkdir(parents=True, exist_ok=True)
    (workspace / "notes.txt").write_text("hello", encoding="utf-8")
    (uploads / "report.pdf").write_bytes(b"pdf")
    (outputs / "result.json").write_text("{}", encoding="utf-8")

    assert thread_dir.exists()

    response = threads._delete_thread_data("thread-cleanup", paths=paths)

    assert response.success is True
    assert not thread_dir.exists()


def test_delete_thread_data_is_idempotent_for_missing_directory(tmp_path):
    paths = Paths(tmp_path)

    response = threads._delete_thread_data("missing-thread", paths=paths)

    assert response.success is True
    assert not paths.thread_dir("missing-thread").exists()


def test_delete_thread_data_rejects_invalid_thread_id(tmp_path):
    paths = Paths(tmp_path)

    with pytest.raises(HTTPException) as exc_info:
        threads._delete_thread_data("../escape", paths=paths)

    assert exc_info.value.status_code == 422
    assert "Invalid thread_id" in exc_info.value.detail


def test_delete_thread_route_cleans_thread_directory(tmp_path):
    paths = Paths(tmp_path)
    thread_dir = paths.thread_dir("thread-route")
    paths.sandbox_work_dir("thread-route").mkdir(parents=True, exist_ok=True)
    (paths.sandbox_work_dir("thread-route") / "notes.txt").write_text("hello", encoding="utf-8")

    app = FastAPI()
    app.include_router(threads.router)

    with patch("app.gateway.routers.threads.get_paths", return_value=paths):
        with TestClient(app) as client:
            response = client.delete("/api/threads/thread-route")

    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "Deleted local thread data for thread-route"}
    assert not thread_dir.exists()


def test_delete_thread_route_rejects_invalid_thread_id(tmp_path):
    paths = Paths(tmp_path)

    app = FastAPI()
    app.include_router(threads.router)

    with patch("app.gateway.routers.threads.get_paths", return_value=paths):
        with TestClient(app) as client:
            response = client.delete("/api/threads/../escape")

    assert response.status_code == 404


def test_delete_thread_route_returns_422_for_route_safe_invalid_id(tmp_path):
    paths = Paths(tmp_path)

    app = FastAPI()
    app.include_router(threads.router)

    with patch("app.gateway.routers.threads.get_paths", return_value=paths):
        with TestClient(app) as client:
            response = client.delete("/api/threads/thread.with.dot")

    assert response.status_code == 422
    assert "Invalid thread_id" in response.json()["detail"]


def test_delete_thread_data_returns_generic_500_error(tmp_path):
    paths = Paths(tmp_path)

    with (
        patch.object(paths, "delete_thread_dir", side_effect=OSError("/secret/path")),
        patch.object(threads.logger, "exception") as log_exception,
    ):
        with pytest.raises(HTTPException) as exc_info:
            threads._delete_thread_data("thread-cleanup", paths=paths)

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Failed to delete local thread data."
    assert "/secret/path" not in exc_info.value.detail
    log_exception.assert_called_once_with("Failed to delete thread data for %s", "thread-cleanup")


def test_get_thread_merges_store_values_into_response():
    store_record = {
        "thread_id": "thread-1",
        "status": "idle",
        "created_at": "1.0",
        "updated_at": "2.0",
        "metadata": {"source": "test"},
        "values": {
            "compound_mode": "deep",
            "project_knowledge_refs": ["routing-rules"],
        },
    }

    class _Store:
        async def aget(self, _ns, _key):
            return type("Item", (), {"value": store_record})()

    async def _aget_tuple(self, config):
        return type(
            "CheckpointTuple",
            (),
            {
                "metadata": {"created_at": "1.0"},
                "checkpoint": {"channel_values": {}},
            },
        )()

    checkpointer = type("Checkpointer", (), {"aget_tuple": _aget_tuple})()
    app = FastAPI()
    app.include_router(threads.router)

    with patch("app.gateway.routers.threads.get_store", return_value=_Store()):
        with patch("app.gateway.routers.threads.get_checkpointer", return_value=checkpointer):
            with TestClient(app) as client:
                response = client.get("/api/threads/thread-1")

    assert response.status_code == 200
    payload = response.json()
    assert payload["values"]["compound_mode"] == "deep"
    assert payload["values"]["project_knowledge_refs"] == ["routing-rules"]


def test_get_thread_state_exposes_compound_values():
    app = FastAPI()
    app.include_router(threads.router)

    checkpoint_tuple = type(
        "CheckpointTuple",
        (),
        {
            "checkpoint": {
                "channel_values": {
                    "compound_mode": "deep",
                    "project_knowledge_refs": ["routing-rules"],
                    "compound_recommended_checks": ["entrix run --changed-only --base origin/main --output -"],
                    "compound_governance_artifacts": ["/tmp/thread/governance/entrix-run-changed-only.json"],
                }
            },
            "metadata": {"created_at": "2026-04-01T10:00:00Z"},
            "config": {"configurable": {"checkpoint_id": "ckpt-1"}},
            "parent_config": None,
            "tasks": [],
        },
    )()

    async def _aget_tuple(self, config):
        return checkpoint_tuple

    checkpointer = type("Checkpointer", (), {"aget_tuple": _aget_tuple})()

    with patch("app.gateway.routers.threads.get_checkpointer", return_value=checkpointer):
        with TestClient(app) as client:
            response = client.get("/api/threads/thread-1/state")

    assert response.status_code == 200
    payload = response.json()
    assert payload["values"]["compound_mode"] == "deep"
    assert payload["values"]["project_knowledge_refs"] == ["routing-rules"]
    assert payload["values"]["compound_recommended_checks"] == ["entrix run --changed-only --base origin/main --output -"]
    assert payload["values"]["compound_governance_artifacts"] == ["/tmp/thread/governance/entrix-run-changed-only.json"]


def test_update_thread_state_syncs_compound_values_to_store():
    store_updates = {}

    async def _aget_tuple(self, _config):
        return type(
            "CheckpointTuple",
            (),
            {
                "checkpoint": {"channel_values": {}},
                "metadata": {"created_at": 1.0},
                "config": {"configurable": {"checkpoint_id": "old-ckpt"}},
            },
        )()

    async def _aput(self, _config, checkpoint, metadata, _writes):
        return {"configurable": {"checkpoint_id": "new-ckpt"}}

    class _Store:
        async def aget(self, _ns, _key):
            return None

        async def aput(self, _ns, key, value):
            store_updates[key] = value

    app = FastAPI()
    app.include_router(threads.router)

    checkpointer = type("Checkpointer", (), {"aget_tuple": _aget_tuple, "aput": _aput})()

    with patch("app.gateway.routers.threads.get_checkpointer", return_value=checkpointer):
        with patch("app.gateway.routers.threads.get_store", return_value=_Store()):
            with TestClient(app) as client:
                response = client.post(
                    "/api/threads/thread-1/state",
                    json={
                        "values": {
                            "compound_mode": "deep",
                            "project_knowledge_refs": ["routing-rules"],
                        }
                    },
                )

    assert response.status_code == 200
    assert store_updates["thread-1"]["values"]["compound_mode"] == "deep"
    assert store_updates["thread-1"]["values"]["project_knowledge_refs"] == ["routing-rules"]
