from __future__ import annotations

from typing import Any

from deerflow.compound.router import CompoundRouter, RoutingContext
from deerflow.config.compound_config import CompoundConfig


def _normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _normalize_int(value: Any) -> int:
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


def _normalize_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    return []


def normalize_compound_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize optional compound metadata while preserving unknown keys."""
    normalized = dict(metadata or {})

    list_keys = (
        "compound_changed_paths",
        "changed_paths",
        "compound_labels",
        "labels",
    )
    int_keys = (
        "compound_diff_size",
        "diff_size",
    )
    bool_keys = (
        "compound_governance_enabled",
    )

    for key in list_keys:
        if key in normalized:
            normalized[key] = _normalize_list(normalized[key])

    for key in int_keys:
        if key in normalized:
            normalized[key] = _normalize_int(normalized[key])

    for key in bool_keys:
        if key in normalized:
            normalized[key] = _normalize_bool(normalized[key])

    return normalized


def _has_explicit_compound_metadata(metadata: dict[str, Any]) -> bool:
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


def _should_auto_enable_governance(*, mode: str, config: CompoundConfig, has_repo_root: bool, has_base_ref: bool) -> bool:
    if config.auto_governance_min_mode == "off":
        return False
    if not (has_repo_root and has_base_ref):
        return False
    order = {"lite": 0, "standard": 1, "deep": 2}
    return order.get(mode, -1) >= order.get(config.auto_governance_min_mode, 99)


def derive_compound_metadata(metadata: dict[str, Any] | None, config: CompoundConfig) -> dict[str, Any]:
    """Derive controlled compound metadata from deterministic inputs only."""
    normalized = normalize_compound_metadata(metadata)

    if not config.auto_metadata_enabled or _has_explicit_compound_metadata(normalized):
        return normalized

    changed_paths = normalized.get("changed_paths", [])
    labels = normalized.get("labels", [])
    diff_size = normalized.get("diff_size", 0)
    base_ref = normalized.get("base_ref")
    repo_root = normalized.get("repo_root")

    if not changed_paths and not labels and diff_size == 0:
        return normalized

    router = CompoundRouter.from_config(config)
    decision = router.route(
        RoutingContext(
            labels=changed_paths.__class__(labels) if isinstance(labels, list) else [],
            changed_paths=changed_paths if isinstance(changed_paths, list) else [],
            diff_size=diff_size if isinstance(diff_size, int) else 0,
        )
    )

    if isinstance(changed_paths, list) and changed_paths:
        normalized["compound_changed_paths"] = changed_paths
    if isinstance(labels, list) and labels:
        normalized["compound_labels"] = labels
    if isinstance(diff_size, int):
        normalized["compound_diff_size"] = diff_size
    if isinstance(base_ref, str) and base_ref:
        normalized["compound_base_ref"] = base_ref
    if isinstance(repo_root, str) and repo_root:
        normalized["compound_repo_root"] = repo_root

    normalized["compound_auto_mode"] = decision.mode
    normalized["compound_auto_reason"] = decision.reason
    if _should_auto_enable_governance(
        mode=decision.mode,
        config=config,
        has_repo_root=isinstance(repo_root, str) and bool(repo_root),
        has_base_ref=isinstance(base_ref, str) and bool(base_ref),
    ):
        normalized["compound_governance_enabled"] = True

    return normalized
