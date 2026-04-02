from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import unittest

from deerflow.agents.middlewares.compound_governance_middleware import CompoundGovernanceMiddleware
from deerflow.config.compound_config import CompoundConfig, CompoundGovernancePolicyConfig
from deerflow.governance import EntrixAdapterError


class CompoundGovernanceMiddlewareTests(unittest.TestCase):
    def test_after_agent_noops_when_governance_not_enabled(self):
        middleware = CompoundGovernanceMiddleware()
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True))
        with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": {}}):
                result = middleware.after_agent({"thread_data": {}}, runtime=MagicMock(context={}))

        self.assertIsNone(result)

    def test_after_agent_runs_changed_only_and_writes_report(self):
        middleware = CompoundGovernanceMiddleware()
        outputs_dir = Path("/tmp/compound-governance-standard")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True))
        metadata = {
            "compound_governance_enabled": True,
            "compound_repo_root": "/repo",
            "compound_base_ref": "origin/main",
            "changed_paths": ["backend/packages/harness/deerflow/compound/router.py"],
            "thread_id": "thread-123",
        }
        run_raw = {"status": "ok", "findings": []}

        with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_governance_middleware.EntrixCliAdapter") as adapter_cls:
                    adapter = adapter_cls.return_value
                    adapter.run_changed_only.return_value = run_raw
                    result = middleware.after_agent(
                        {
                            "compound_mode": "standard",
                            "thread_data": {"outputs_path": str(outputs_dir)},
                        },
                        runtime=MagicMock(context={"thread_id": "thread-123"}),
                    )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result["compound_governance_artifacts"]), 1)
        self.assertEqual(
            result["compound_governance_artifacts"][0],
            "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
        )
        report_path = outputs_dir / "governance" / "entrix-run-changed-only.json"
        self.assertTrue(report_path.exists())
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["raw"]["status"], "ok")
        self.assertEqual(
            payload["evidence"]["command"],
            "entrix run --changed-only --base origin/main --output - --files backend/packages/harness/deerflow/compound/router.py",
        )
        self.assertEqual(
            payload["evidence"]["raw_ref"],
            "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
        )
        adapter.run_changed_only.assert_called_once_with(
            "/repo",
            base_ref="origin/main",
            files=["backend/packages/harness/deerflow/compound/router.py"],
        )

    def test_after_agent_runs_review_trigger_for_deep_mode(self):
        middleware = CompoundGovernanceMiddleware()
        outputs_dir = Path("/tmp/compound-governance-deep")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        app_config = SimpleNamespace(compound=CompoundConfig(enabled=True))
        metadata = {
            "compound_governance_enabled": True,
            "compound_repo_root": "/repo",
            "compound_base_ref": "origin/main",
            "thread_id": "thread-456",
        }

        with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_governance_middleware.EntrixCliAdapter") as adapter_cls:
                    adapter = adapter_cls.return_value
                    adapter.run_changed_only.return_value = {"status": "ok", "findings": []}
                    adapter.review_trigger.return_value = {"status": "warn", "findings": [{"severity": "high", "message": "review"}]}
                    result = middleware.after_agent(
                        {
                            "compound_mode": "deep",
                            "thread_data": {"outputs_path": str(outputs_dir)},
                        },
                        runtime=MagicMock(context={"thread_id": "thread-456"}),
                    )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result["compound_governance_artifacts"]), 2)
        self.assertEqual(
            result["compound_governance_artifacts"],
            [
                "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
                "/mnt/user-data/outputs/governance/entrix-review-trigger.json",
            ],
        )
        trigger_report = json.loads((outputs_dir / "governance" / "entrix-review-trigger.json").read_text(encoding="utf-8"))
        self.assertEqual(
            trigger_report["evidence"]["raw_ref"],
            "/mnt/user-data/outputs/governance/entrix-review-trigger.json",
        )
        adapter.review_trigger.assert_called_once_with("/repo", base_ref="origin/main")

    def test_after_agent_blocks_on_fail_closed_category(self):
        middleware = CompoundGovernanceMiddleware()
        outputs_dir = Path("/tmp/compound-governance-blocked")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        app_config = SimpleNamespace(
            compound=CompoundConfig(
                enabled=True,
                governance=CompoundGovernancePolicyConfig(),
            )
        )
        metadata = {
            "compound_governance_enabled": True,
            "compound_repo_root": "/repo",
            "compound_base_ref": "origin/main",
            "thread_id": "thread-999",
        }

        with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_governance_middleware.EntrixCliAdapter") as adapter_cls:
                    adapter = adapter_cls.return_value
                    adapter.run_changed_only.return_value = {
                        "status": "fail",
                        "findings": [{"severity": "high", "category": "security", "message": "blocked"}],
                    }

                    with self.assertRaises(RuntimeError):
                        middleware.after_agent(
                            {
                                "compound_mode": "standard",
                                "thread_data": {"outputs_path": str(outputs_dir)},
                            },
                            runtime=MagicMock(context={"thread_id": "thread-999"}),
                        )

        report = json.loads((outputs_dir / "governance" / "entrix-run-changed-only.json").read_text(encoding="utf-8"))
        self.assertEqual(report["policy"]["action"], "fail_closed")

    def test_after_agent_allows_adapter_error_when_policy_is_fail_open(self):
        middleware = CompoundGovernanceMiddleware()
        outputs_dir = Path("/tmp/compound-governance-adapter-open")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        app_config = SimpleNamespace(
            compound=CompoundConfig(
                enabled=True,
                governance=CompoundGovernancePolicyConfig(adapter_error_action="fail_open"),
            )
        )
        metadata = {
            "compound_governance_enabled": True,
            "compound_repo_root": "/repo",
            "compound_base_ref": "origin/main",
            "thread_id": "thread-open",
        }

        with patch("deerflow.agents.middlewares.compound_governance_middleware.get_app_config", return_value=app_config):
            with patch("deerflow.agents.middlewares.compound_governance_middleware.get_config", return_value={"metadata": metadata}):
                with patch("deerflow.agents.middlewares.compound_governance_middleware.EntrixCliAdapter") as adapter_cls:
                    adapter = adapter_cls.return_value
                    adapter.run_changed_only.side_effect = EntrixAdapterError("bad config")

                    result = middleware.after_agent(
                        {
                            "compound_mode": "standard",
                            "thread_data": {"outputs_path": str(outputs_dir)},
                        },
                        runtime=MagicMock(context={"thread_id": "thread-open"}),
                    )

        self.assertEqual(
            result,
            {"compound_governance_artifacts": ["/mnt/user-data/outputs/governance/entrix-run-changed-only.json"]},
        )
        report = json.loads((outputs_dir / "governance" / "entrix-run-changed-only.json").read_text(encoding="utf-8"))
        self.assertEqual(report["policy"]["action"], "fail_open")
        self.assertEqual(report["evidence"]["status"], "adapter_error")
