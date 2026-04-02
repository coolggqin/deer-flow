from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from deerflow.compound.router import CompoundRouter, RoutingContext
from deerflow.config.app_config import get_app_config, reset_app_config


def _write_extensions_config(path: Path) -> None:
    path.write_text(json.dumps({"mcpServers": {}, "skills": {}}), encoding="utf-8")


def _write_config(path: Path, *, compound: dict | None = None) -> None:
    data = {
        "sandbox": {"use": "deerflow.sandbox.local:LocalSandboxProvider"},
        "models": [
            {
                "name": "test-model",
                "use": "langchain_openai:ChatOpenAI",
                "model": "gpt-test",
            }
        ],
    }
    if compound is not None:
        data["compound"] = compound
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


class CompoundRouterTests(unittest.TestCase):
    def tearDown(self) -> None:
        reset_app_config()
        os.environ.pop("DEER_FLOW_CONFIG_PATH", None)
        os.environ.pop("DEER_FLOW_EXTENSIONS_CONFIG_PATH", None)

    def test_router_prefers_label_rules_over_path_and_diff_fallback(self):
        router = CompoundRouter.from_default_rules()

        decision = router.route(
            RoutingContext(
                labels=["compound:lite"],
                changed_paths=["backend/packages/harness/deerflow/agents/lead_agent/agent.py"],
                diff_size=1200,
            )
        )

        self.assertEqual(decision.mode, "lite")
        self.assertEqual(decision.matched_rule, "lite-label")

    def test_router_uses_path_rules_when_no_label_matches(self):
        router = CompoundRouter.from_default_rules()

        decision = router.route(
            RoutingContext(
                labels=[],
                changed_paths=["backend/packages/harness/deerflow/config/app_config.py"],
                diff_size=40,
            )
        )

        self.assertEqual(decision.mode, "deep")
        self.assertEqual(decision.matched_rule, "deep-core-paths")

    def test_router_falls_back_to_diff_thresholds(self):
        router = CompoundRouter.from_default_rules()

        self.assertEqual(router.route(RoutingContext(diff_size=20)).mode, "lite")
        self.assertEqual(router.route(RoutingContext(diff_size=220)).mode, "standard")
        self.assertEqual(router.route(RoutingContext(diff_size=900)).mode, "deep")

    def test_router_uses_explicit_default_mode_when_no_rule_matches(self):
        router = CompoundRouter.from_default_rules()
        router.default_mode = "deep"

        decision = router.route(
            RoutingContext(
                changed_paths=["docs/notes.md"],
                diff_size=20,
            )
        )

        self.assertEqual(decision.mode, "deep")
        self.assertEqual(decision.matched_rule, "default-mode")

    def test_app_config_loads_compound_defaults_and_custom_routing_path(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="compound-router-"))
        self.addCleanup(lambda: shutil.rmtree(tmp_dir, ignore_errors=True))

        config_path = tmp_dir / "config.yaml"
        extensions_path = tmp_dir / "extensions_config.json"
        routing_path = tmp_dir / "routing.yaml"

        _write_extensions_config(extensions_path)
        routing_path.write_text(
            yaml.safe_dump(
                {
                    "default_mode": "deep",
                    "diff_thresholds": {"lite_max": 10, "standard_max": 50},
                    "rules": [{"name": "standard-label", "mode": "standard", "labels_any": ["compound:standard"]}],
                }
            ),
            encoding="utf-8",
        )
        _write_config(
            config_path,
            compound={
                "enabled": True,
                "default_mode": "deep",
                "routing_rules_path": str(routing_path),
            },
        )

        os.environ["DEER_FLOW_CONFIG_PATH"] = str(config_path)
        os.environ["DEER_FLOW_EXTENSIONS_CONFIG_PATH"] = str(extensions_path)

        app_config = get_app_config()
        self.assertTrue(app_config.compound.enabled)
        self.assertEqual(app_config.compound.default_mode, "deep")
        self.assertEqual(app_config.compound.resolve_routing_rules_path(), routing_path.resolve())

        router = CompoundRouter.from_config(app_config.compound)
        decision = router.route(RoutingContext(labels=["compound:standard"], diff_size=5))
        self.assertEqual(decision.mode, "standard")
        self.assertEqual(decision.matched_rule, "standard-label")
