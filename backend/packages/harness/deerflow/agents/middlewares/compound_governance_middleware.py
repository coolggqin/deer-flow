from __future__ import annotations

import json
from pathlib import Path
from typing import Any, NotRequired, override

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langgraph.config import get_config
from langgraph.runtime import Runtime

from deerflow.config.paths import VIRTUAL_PATH_PREFIX
from deerflow.config.app_config import get_app_config
from deerflow.governance import EntrixAdapterError, EntrixCliAdapter, map_entrix_result


class CompoundGovernanceMiddlewareState(AgentState):
    """Compatible with ThreadState plus compound wiring fields."""

    thread_data: NotRequired[dict[str, str] | None]
    compound_mode: NotRequired[str | None]
    compound_governance_artifacts: NotRequired[list[str] | None]


def _metadata_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes", "on"}
    return False


def _metadata_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    return []


def _normalize_findings(raw_findings: object) -> list[dict[str, Any]]:
    if isinstance(raw_findings, dict):
        return [raw_findings]
    if isinstance(raw_findings, list):
        return [item for item in raw_findings if isinstance(item, dict)]
    return []


class CompoundGovernanceMiddleware(AgentMiddleware[CompoundGovernanceMiddlewareState]):
    """Run opt-in Entrix governance checks after the agent completes."""

    state_schema = CompoundGovernanceMiddlewareState

    @override
    def after_agent(self, state: CompoundGovernanceMiddlewareState, runtime: Runtime) -> dict | None:
        app_config = get_app_config()
        if not app_config.compound.enabled:
            return None

        config = get_config()
        metadata = config.get("metadata", {}) or {}
        if not _metadata_bool(metadata.get("compound_governance_enabled")):
            return None

        thread_data = state.get("thread_data") or {}
        outputs_path = thread_data.get("outputs_path")
        repo_root = metadata.get("compound_repo_root")
        base_ref = metadata.get("compound_base_ref") or metadata.get("base_ref")
        if not outputs_path or not repo_root or not base_ref:
            return None

        adapter = EntrixCliAdapter(binary=str(metadata.get("entrix_binary") or "entrix"))
        governance_dir = Path(outputs_path) / "governance"
        governance_dir.mkdir(parents=True, exist_ok=True)
        policy = app_config.compound.governance

        mode = state.get("compound_mode") or "standard"
        changed_paths = _metadata_list(metadata.get("compound_changed_paths") or metadata.get("changed_paths"))
        thread_id = str(metadata.get("thread_id") or runtime.context.get("thread_id") or "thread")

        created_refs: list[str] = []

        run_command = f"entrix run --changed-only --base {base_ref} --output -"
        if changed_paths:
            run_command += f" --files {','.join(changed_paths)}"

        run_artifact_ref = f"{VIRTUAL_PATH_PREFIX}/outputs/governance/entrix-run-changed-only.json"
        try:
            run_raw = adapter.run_changed_only(repo_root, base_ref=base_ref, files=changed_paths or None)
        except EntrixAdapterError as exc:
            self._write_error_report(
                governance_dir=governance_dir,
                name="entrix-run-changed-only",
                command=run_command,
                error=str(exc),
                artifact_ref=run_artifact_ref,
                action=policy.adapter_error_action,
            )
            if policy.adapter_error_action == "fail_closed":
                raise RuntimeError(f"Entrix governance failed closed: {exc}") from exc
            return {"compound_governance_artifacts": [run_artifact_ref]}

        created_refs.append(
            self._write_report(
                governance_dir=governance_dir,
                name="entrix-run-changed-only",
                task_id=thread_id,
                command=run_command,
                raw=run_raw,
                source="entrix.run_changed_only",
                artifact_ref=run_artifact_ref,
                policy_action=self._evaluate_policy_action(run_raw, policy),
            )
        )
        if self._evaluate_policy_action(run_raw, policy) == "fail_closed":
            raise RuntimeError("Entrix governance blocked the run: fail-closed policy matched changed-only findings")

        if mode == "deep":
            trigger_command = f"entrix review-trigger --base {base_ref} --json"
            trigger_artifact_ref = f"{VIRTUAL_PATH_PREFIX}/outputs/governance/entrix-review-trigger.json"
            try:
                trigger_raw = adapter.review_trigger(repo_root, base_ref=base_ref)
            except EntrixAdapterError as exc:
                self._write_error_report(
                    governance_dir=governance_dir,
                    name="entrix-review-trigger",
                    command=trigger_command,
                    error=str(exc),
                    artifact_ref=trigger_artifact_ref,
                    action=policy.adapter_error_action,
                )
                if policy.adapter_error_action == "fail_closed":
                    raise RuntimeError(f"Entrix governance failed closed: {exc}") from exc
                created_refs.append(trigger_artifact_ref)
                return {"compound_governance_artifacts": created_refs}

            created_refs.append(
                self._write_report(
                    governance_dir=governance_dir,
                    name="entrix-review-trigger",
                    task_id=thread_id,
                    command=trigger_command,
                    raw=trigger_raw,
                    source="entrix.review_trigger",
                    artifact_ref=trigger_artifact_ref,
                    policy_action=self._evaluate_policy_action(trigger_raw, policy),
                )
            )
            if self._evaluate_policy_action(trigger_raw, policy) == "fail_closed":
                raise RuntimeError("Entrix governance blocked the run: fail-closed policy matched review-trigger findings")

        return {"compound_governance_artifacts": created_refs}

    def _write_report(
        self,
        *,
        governance_dir: Path,
        name: str,
        task_id: str,
        command: str,
        raw: dict,
        source: str,
        artifact_ref: str,
        policy_action: str,
    ) -> str:
        review, evidence = map_entrix_result(
            task_id=task_id,
            command=command,
            raw=raw,
            source=source,
            raw_ref=artifact_ref,
        )
        path = governance_dir / f"{name}.json"
        payload = {
            "raw": raw,
            "review": review.model_dump(),
            "evidence": evidence.model_dump(),
            "policy": {
                "action": policy_action,
            },
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return artifact_ref

    def _write_error_report(
        self,
        *,
        governance_dir: Path,
        name: str,
        command: str,
        error: str,
        artifact_ref: str,
        action: str,
    ) -> None:
        path = governance_dir / f"{name}.json"
        payload = {
            "error": error,
            "evidence": {
                "tool": "entrix",
                "command": command,
                "raw_ref": artifact_ref,
                "status": "adapter_error",
            },
            "policy": {
                "action": action,
            },
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def _evaluate_policy_action(self, raw: dict, policy: Any) -> str:
        findings = _normalize_findings(raw.get("findings", []))
        for finding in findings:
            category = str(finding.get("category") or "")
            severity = str(finding.get("severity") or "")
            if category in policy.fail_closed_categories:
                return "fail_closed"
            if severity in policy.fail_closed_severities:
                return "fail_closed"
        return policy.default_finding_action
