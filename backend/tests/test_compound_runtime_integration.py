from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest

from langchain_core.messages import HumanMessage

from app.gateway.services import build_run_config
from deerflow.agents.middlewares.compound_context_middleware import CompoundContextMiddleware
from deerflow.agents.middlewares.compound_governance_middleware import CompoundGovernanceMiddleware
from deerflow.config.compound_config import CompoundConfig
from deerflow.knowledge.retrieval import RetrievalMatch
from deerflow.knowledge.schema import ProjectKnowledgeItem


def _knowledge_item(item_id: str) -> ProjectKnowledgeItem:
    now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)
    return ProjectKnowledgeItem(
        id=item_id,
        kind="integration",
        title="Knowledge item",
        summary="Summary",
        content="Content",
        tags=["compound"],
        path_hints=["backend/packages/harness/deerflow/compound/router.py"],
        confidence=0.9,
        evidence=[],
        source="review",
        created_at=now,
        updated_at=now,
        promoted_at=now,
    )


class CompoundRuntimeIntegrationTests(unittest.TestCase):
    def test_gateway_metadata_drives_context_and_governance_report(self):
        config = build_run_config(
            "thread-123",
            None,
            {
                "compound_changed_paths": "backend/packages/harness/deerflow/compound/router.py",
                "compound_labels": "compound:deep",
                "compound_diff_size": "320",
                "compound_base_ref": "origin/main",
                "compound_repo_root": "/repo",
                "compound_governance_enabled": "true",
            },
        )
        metadata = config["metadata"]

        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True, default_mode="standard"))
        context_middleware = CompoundContextMiddleware()
        governance_middleware = CompoundGovernanceMiddleware()

        matches = [RetrievalMatch(item=_knowledge_item("routing-rules"), score=99.0)]
        state = {"messages": [HumanMessage(content="Update the compound router safely")]}

        with patch("deerflow.agents.middlewares.compound_context_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_context_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_context_middleware.ProjectKnowledgeStore.search", return_value=matches):
                    update = context_middleware.before_agent(state, runtime=MagicMock())

        self.assertEqual(update["compound_mode"], "deep")
        self.assertEqual(update["project_knowledge_refs"], ["routing-rules"])
        self.assertEqual(
            update["compound_recommended_checks"],
            [
                "entrix run --changed-only --base origin/main --output -",
                "entrix review-trigger --base origin/main --json",
            ],
        )

        state.update(update)
        model_update = context_middleware.before_model(state, runtime=MagicMock())
        self.assertIsNotNone(model_update)
        reminder = model_update["messages"][0]
        self.assertIn("routing-rules", reminder.content)
        self.assertIn("entrix review-trigger --base origin/main --json", reminder.content)

        with tempfile.TemporaryDirectory(prefix="compound-runtime-") as tmp_dir:
            outputs_dir = Path(tmp_dir) / "outputs"
            outputs_dir.mkdir(parents=True, exist_ok=True)
            state["thread_data"] = {"outputs_path": str(outputs_dir)}

            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
                with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": {**metadata, "thread_id": "thread-123"}}):
                    with patch("deerflow.agents.middlewares.compound_governance_middleware.EntrixCliAdapter") as adapter_cls:
                        adapter = adapter_cls.return_value
                        adapter.run_changed_only.return_value = {"status": "ok", "findings": []}
                        adapter.review_trigger.return_value = {"status": "warn", "findings": [{"severity": "high", "message": "review"}]}
                        governance_update = governance_middleware.after_agent(state, runtime=MagicMock(context={"thread_id": "thread-123"}))

            self.assertIsNotNone(governance_update)
            assert governance_update is not None
            artifact_paths = governance_update["compound_governance_artifacts"]
            self.assertEqual(len(artifact_paths), 2)
            self.assertEqual(
                artifact_paths,
                [
                    "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
                    "/mnt/user-data/outputs/governance/entrix-review-trigger.json",
                ],
            )

            run_report = json.loads((outputs_dir / "governance" / "entrix-run-changed-only.json").read_text(encoding="utf-8"))
            trigger_report = json.loads((outputs_dir / "governance" / "entrix-review-trigger.json").read_text(encoding="utf-8"))
            self.assertEqual(run_report["evidence"]["tool"], "entrix")
            self.assertEqual(trigger_report["review"]["findings"][0]["severity"], "high")
