from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import unittest

from langchain_core.messages import HumanMessage

from deerflow.agents.middlewares.compound_context_middleware import CompoundContextMiddleware
from deerflow.config.compound_config import CompoundConfig
from deerflow.knowledge.schema import ProjectKnowledgeItem
from deerflow.knowledge.retrieval import RetrievalMatch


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


class CompoundContextMiddlewareTests(unittest.TestCase):
    def test_before_agent_sets_mode_knowledge_refs_and_checks(self):
        middleware = CompoundContextMiddleware()
        state = {"messages": [HumanMessage(content="Update the compound router safely")]}
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True, default_mode="standard"))
        metadata = {
            "compound_changed_paths": ["backend/packages/harness/deerflow/compound/router.py"],
            "compound_labels": ["compound:deep"],
            "compound_diff_size": 320,
            "compound_base_ref": "origin/main",
            "compound_auto_reason": "matched rule deep-label",
        }
        matches = [RetrievalMatch(item=_knowledge_item("routing-rules"), score=99.0)]

        with patch("deerflow.agents.middlewares.compound_context_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_context_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_context_middleware.ProjectKnowledgeStore.search", return_value=matches):
                    result = middleware.before_agent(state, runtime=MagicMock())

        self.assertEqual(result, {
            "compound_mode": "deep",
            "compound_auto_reason": "matched rule deep-label",
            "project_knowledge_refs": ["routing-rules"],
            "compound_recommended_checks": [
                "entrix run --changed-only --base origin/main --output -",
                "entrix review-trigger --base origin/main --json",
            ],
        })

    def test_before_model_injects_context_once(self):
        middleware = CompoundContextMiddleware()
        state = {
            "messages": [HumanMessage(content="Implement the feature")],
            "compound_mode": "standard",
            "project_knowledge_refs": ["routing-rules"],
            "compound_recommended_checks": ["entrix run --changed-only --base origin/main --output -"],
        }

        first = middleware.before_model(state, runtime=MagicMock())
        self.assertIsNotNone(first)
        reminder = first["messages"][0]
        self.assertEqual(reminder.name, "compound_context")
        self.assertIn("routing-rules", reminder.content)
        self.assertIn("entrix run --changed-only --base origin/main --output -", reminder.content)

        state["messages"].append(reminder)
        second = middleware.before_model(state, runtime=MagicMock())
        self.assertIsNone(second)

    def test_before_agent_noops_when_compound_disabled(self):
        middleware = CompoundContextMiddleware()
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=False))

        with patch("deerflow.agents.middlewares.compound_context_middleware.get_app_config", return_value=app_config):
            result = middleware.before_agent({"messages": []}, runtime=MagicMock())

        self.assertIsNone(result)

    def test_before_agent_noops_without_compound_metadata(self):
        middleware = CompoundContextMiddleware()
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True, default_mode="standard"))

        with patch("deerflow.agents.middlewares.compound_context_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_context_middleware.get_config", return_value={"metadata": {}}):
                result = middleware.before_agent({"messages": []}, runtime=MagicMock())

        self.assertIsNone(result)

    def test_before_agent_clears_stale_compound_state_without_compound_metadata(self):
        middleware = CompoundContextMiddleware()
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True, default_mode="standard"))
        state = {
            "compound_mode": "deep",
            "project_knowledge_refs": ["routing-rules"],
            "compound_recommended_checks": ["entrix review-trigger --base origin/main --json"],
            "compound_governance_artifacts": ["/mnt/user-data/outputs/governance/entrix-review-trigger.json"],
        }

        with patch("deerflow.agents.middlewares.compound_context_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_context_middleware.get_config", return_value={"metadata": {}}):
                result = middleware.before_agent(state, runtime=MagicMock())

        self.assertEqual(
            result,
            {
                "compound_mode": None,
                "compound_auto_reason": None,
                "project_knowledge_refs": [],
                "compound_recommended_checks": [],
                "compound_governance_artifacts": [],
            },
        )
