from __future__ import annotations

from typing import Any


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
