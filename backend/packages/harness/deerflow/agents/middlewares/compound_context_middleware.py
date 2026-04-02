from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, NotRequired, override

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage
from langgraph.config import get_config
from langgraph.runtime import Runtime

from deerflow.compound import CompoundRouter, RoutingContext
from deerflow.config.app_config import get_app_config
from deerflow.knowledge import ProjectKnowledgeStore, RetrievalQuery


class CompoundContextMiddlewareState(AgentState):
    """Compatible with the ThreadState schema."""

    compound_mode: NotRequired[str | None]
    compound_auto_reason: NotRequired[str | None]
    project_knowledge_refs: NotRequired[list[str] | None]
    compound_recommended_checks: NotRequired[list[str] | None]
    compound_governance_artifacts: NotRequired[list[str] | None]


def _metadata_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    return []


def _metadata_int(value: object) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return 0
    return 0


def _has_compound_metadata(metadata: dict[str, Any]) -> bool:
    return any(
        key in metadata
        for key in (
            "compound_changed_paths",
            "compound_labels",
            "compound_diff_size",
            "compound_base_ref",
            "compound_repo_root",
            "compound_governance_enabled",
        )
    )


def _extract_latest_human_text(messages: list[Any]) -> str:
    for message in reversed(messages):
        if getattr(message, "type", None) != "human":
            continue
        content = getattr(message, "content", "")
        if isinstance(content, list):
            text_parts = [part.get("text", "") for part in content if isinstance(part, dict)]
            return "\n".join(part for part in text_parts if part).strip()
        return str(content).strip()
    return ""


def _context_already_present(messages: list[Any]) -> bool:
    return any(isinstance(message, HumanMessage) and getattr(message, "name", None) == "compound_context" for message in messages)


def _build_recommended_checks(mode: str, metadata: dict[str, Any]) -> list[str]:
    checks: list[str] = []
    base_ref = metadata.get("compound_base_ref") or metadata.get("base_ref") or "<base-ref>"
    if mode in {"standard", "deep"}:
        checks.append(f"entrix run --changed-only --base {base_ref} --output -")
    if mode == "deep":
        checks.append(f"entrix review-trigger --base {base_ref} --json")
    return checks


def _format_compound_context(mode: str, refs: list[str], checks: list[str]) -> str:
    refs_block = "\n".join(f"- {ref}" for ref in refs) if refs else "- none"
    checks_block = "\n".join(f"- {check}" for check in checks) if checks else "- none"
    return (
        "<compound_context>\n"
        f"mode: {mode}\n"
        "relevant_project_knowledge_refs:\n"
        f"{refs_block}\n"
        "recommended_checks:\n"
        f"{checks_block}\n"
        "Use this context to plan conservatively and avoid repeating known mistakes.\n"
        "</compound_context>"
    )


class CompoundContextMiddleware(AgentMiddleware[CompoundContextMiddlewareState]):
    """Initialize compound routing state and inject compact planning context."""

    state_schema = CompoundContextMiddlewareState

    @override
    def before_agent(self, state: CompoundContextMiddlewareState, runtime: Runtime) -> dict | None:
        app_config = get_app_config()
        if not app_config.compound.enabled:
            return None

        config = get_config()
        metadata = config.get("metadata", {}) or {}
        if not _has_compound_metadata(metadata):
            if any(
                state.get(field) is not None
                for field in (
                    "compound_mode",
                    "project_knowledge_refs",
                    "compound_recommended_checks",
                    "compound_governance_artifacts",
                )
            ):
                return {
                    "compound_mode": None,
                    "compound_auto_reason": None,
                    "project_knowledge_refs": [],
                    "compound_recommended_checks": [],
                    "compound_governance_artifacts": [],
                }
            return None

        changed_paths = _metadata_list(metadata.get("compound_changed_paths") or metadata.get("changed_paths"))
        labels = _metadata_list(metadata.get("compound_labels") or metadata.get("labels"))
        diff_size = _metadata_int(metadata.get("compound_diff_size") or metadata.get("diff_size"))

        router = CompoundRouter.from_config(app_config.compound)
        decision = router.route(RoutingContext(labels=labels, changed_paths=changed_paths, diff_size=diff_size))

        query = RetrievalQuery(
            text=_extract_latest_human_text(state.get("messages", [])),
            path_hints=changed_paths,
            limit=3,
        )
        matches = ProjectKnowledgeStore().search(query, now=datetime.now(timezone.utc))
        knowledge_refs = [match.item.id for match in matches]
        checks = _build_recommended_checks(decision.mode, metadata)

        return {
            "compound_mode": decision.mode,
            "compound_auto_reason": metadata.get("compound_auto_reason"),
            "project_knowledge_refs": knowledge_refs,
            "compound_recommended_checks": checks,
        }

    @override
    def before_model(self, state: CompoundContextMiddlewareState, runtime: Runtime) -> dict | None:
        mode = state.get("compound_mode")
        if not mode:
            return None

        messages = state.get("messages", []) or []
        if _context_already_present(messages):
            return None

        reminder = HumanMessage(
            name="compound_context",
            content=_format_compound_context(
                mode=mode,
                refs=state.get("project_knowledge_refs") or [],
                checks=state.get("compound_recommended_checks") or [],
            ),
        )
        return {"messages": [reminder]}

    @override
    async def abefore_model(self, state: CompoundContextMiddlewareState, runtime: Runtime) -> dict | None:
        return self.before_model(state, runtime)
