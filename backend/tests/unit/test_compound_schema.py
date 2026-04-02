from __future__ import annotations

from contextlib import ExitStack, contextmanager
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Annotated, NotRequired, get_args, get_origin, get_type_hints

from pydantic import ValidationError


BACKEND_ROOT = Path(__file__).resolve().parents[2]
HARNESS_ROOT = BACKEND_ROOT / "packages" / "harness" / "deerflow"


def _load_module(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Could not load spec for {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@contextmanager
def _loaded_module(module_name: str, file_path: Path):
    original = sys.modules.get(module_name)
    existing_module_names = set(sys.modules)
    try:
        yield _load_module(module_name, file_path)
    finally:
        created_module_names = [
            name
            for name in sys.modules
            if name not in existing_module_names and (name == module_name or name.startswith(f"{module_name}."))
        ]
        for name in created_module_names:
            sys.modules.pop(name, None)
        if original is None:
            sys.modules.pop(module_name, None)
        else:
            sys.modules[module_name] = original


@contextmanager
def _temporary_modules(overrides: dict[str, types.ModuleType]):
    original = {name: sys.modules.get(name) for name in overrides}
    try:
        sys.modules.update(overrides)
        yield
    finally:
        for name, module in original.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def _make_langchain_stub() -> dict[str, types.ModuleType]:
    langchain_module = types.ModuleType("langchain")
    agents_module = types.ModuleType("langchain.agents")
    agents_module.AgentState = dict
    langchain_module.agents = agents_module
    return {
        "langchain": langchain_module,
        "langchain.agents": agents_module,
    }


def _make_deerflow_package_stub() -> dict[str, types.ModuleType]:
    deerflow_module = types.ModuleType("deerflow")
    deerflow_module.__path__ = [str(HARNESS_ROOT)]  # type: ignore[attr-defined]
    return {"deerflow": deerflow_module}


class CompoundSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        stack = ExitStack()
        cls.addClassCleanup(stack.close)

        stack.enter_context(_temporary_modules(_make_langchain_stub()))
        cls.thread_state_module = stack.enter_context(
            _loaded_module(
                "test_thread_state_module",
                HARNESS_ROOT / "agents" / "thread_state.py",
            )
        )
        cls.compound_schema_module = stack.enter_context(
            _loaded_module(
                "test_compound_schema_module",
                HARNESS_ROOT / "artifacts" / "compound_schema.py",
            )
        )

    def test_plan_artifact_round_trips_through_model_dump(self):
        artifact = self.compound_schema_module.PlanArtifact(
            id="plan_task-1",
            task_id="task-1",
            goal="Add compound schema support",
            constraints=["Keep harness-owned contracts", "Do not widen artifacts storage yet"],
            blast_radius=self.compound_schema_module.BlastRadius(
                paths=[
                    "backend/packages/harness/deerflow/artifacts/compound_schema.py",
                    "backend/packages/harness/deerflow/agents/thread_state.py",
                ],
                components=["artifacts", "thread_state"],
                risk_level="medium",
            ),
            acceptance_criteria=["PlanArtifact validates", "ThreadState stays reducer-compatible"],
            proposed_checks=["python3 -m unittest discover -s tests/unit -p 'test_compound_schema.py' -v"],
            knowledge_refs=["knowledge_repo-contracts"],
        )

        dumped = artifact.model_dump()
        loaded = self.compound_schema_module.PlanArtifact.model_validate(dumped)

        self.assertEqual(loaded, artifact)
        self.assertEqual(loaded.blast_radius.risk_level, "medium")
        self.assertEqual(loaded.knowledge_refs, ["knowledge_repo-contracts"])

    def test_plan_artifact_rejects_unexpected_fields(self):
        with self.assertRaises(ValidationError) as exc_info:
            self.compound_schema_module.PlanArtifact.model_validate(
                {
                    "id": "plan_task-1",
                    "task_id": "task-1",
                    "goal": "Add compound schema support",
                    "blast_radius": {"risk_level": "low", "unexpected": "value"},
                    "unexpected": "top-level",
                }
            )

        self.assertIn("extra_forbidden", str(exc_info.exception))

    def test_thread_state_keeps_artifact_reducer_and_adds_compound_fields(self):
        hints = get_type_hints(self.thread_state_module.ThreadState, include_extras=True)

        artifacts_hint = hints["artifacts"]
        self.assertIs(get_origin(artifacts_hint), Annotated)
        self.assertEqual(get_args(artifacts_hint)[0], list[str])
        self.assertIn(self.thread_state_module.merge_artifacts, get_args(artifacts_hint)[1:])

        compound_mode_hint = hints["compound_mode"]
        self.assertIs(get_origin(compound_mode_hint), NotRequired)
        self.assertEqual(get_args(compound_mode_hint), (str | None,))

        knowledge_refs_hint = hints["project_knowledge_refs"]
        self.assertIs(get_origin(knowledge_refs_hint), NotRequired)
        self.assertEqual(get_args(knowledge_refs_hint), (list[str] | None,))

        self.assertEqual(
            self.thread_state_module.merge_artifacts(
                ["/mnt/user-data/outputs/a.txt"],
                ["/mnt/user-data/outputs/a.txt", "/mnt/user-data/outputs/b.txt"],
            ),
            ["/mnt/user-data/outputs/a.txt", "/mnt/user-data/outputs/b.txt"],
        )

    def test_artifacts_package_exports_expected_symbols(self):
        self.assertNotIn("deerflow.artifacts.compound_schema", sys.modules)

        with _temporary_modules(_make_deerflow_package_stub()):
            with _loaded_module("deerflow.artifacts", HARNESS_ROOT / "artifacts" / "__init__.py") as artifacts_module:
                package_schema_module = sys.modules["deerflow.artifacts.compound_schema"]

                self.assertIn("PlanArtifact", artifacts_module.__all__)
                self.assertIn("ReviewArtifact", artifacts_module.__all__)
                self.assertIn("KnowledgeArtifact", artifacts_module.__all__)
                self.assertIs(artifacts_module.PlanArtifact, package_schema_module.PlanArtifact)
                self.assertIs(artifacts_module.BlastRadius, package_schema_module.BlastRadius)
                self.assertIs(artifacts_module.ReviewArtifact, package_schema_module.ReviewArtifact)
                self.assertIs(artifacts_module.EvidenceArtifact, package_schema_module.EvidenceArtifact)
                self.assertIs(artifacts_module.KnowledgeArtifact, package_schema_module.KnowledgeArtifact)

            self.assertNotIn("deerflow.artifacts.compound_schema", sys.modules)
