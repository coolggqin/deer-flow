from __future__ import annotations

from deerflow.artifacts import EvidenceArtifact, ReviewArtifact, ReviewFinding


_VALID_SEVERITIES = {"info", "low", "medium", "high", "critical"}


def _slug(value: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in value).strip("_").lower()


def _normalize_severity(value: str | None) -> str:
    if value in _VALID_SEVERITIES:
        return value
    return "medium"


def _normalize_findings(raw_findings: object) -> list[dict]:
    if isinstance(raw_findings, dict):
        return [raw_findings]
    if isinstance(raw_findings, list):
        return [item for item in raw_findings if isinstance(item, dict)]
    return []


def _normalize_scope(raw_scope: object) -> list[str]:
    if isinstance(raw_scope, str):
        return [raw_scope]
    if isinstance(raw_scope, list):
        return [str(item) for item in raw_scope if item is not None]
    return []


def _normalize_text(value: object, default: str) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return default
    return str(value)


def map_entrix_result(
    *,
    task_id: str,
    command: str,
    raw: dict,
    source: str = "entrix",
    raw_ref: str | None = None,
) -> tuple[ReviewArtifact, EvidenceArtifact]:
    source_slug = _slug(source or "entrix")
    findings = [
        ReviewFinding(
            source=source,
            severity=_normalize_severity(item.get("severity")),
            category=_normalize_text(item.get("category"), "governance"),
            message=_normalize_text(item.get("message"), "Entrix reported a governance finding."),
            evidence_refs=[f"evidence_{task_id}_{source_slug}"],
        )
        for item in _normalize_findings(raw.get("findings", []))
    ]

    review = ReviewArtifact(
        id=f"review_{task_id}_{source_slug}",
        task_id=task_id,
        findings=findings,
    )
    evidence = EvidenceArtifact(
        id=f"evidence_{task_id}_{source_slug}",
        task_id=task_id,
        tool="entrix",
        command=command,
        scope=_normalize_scope(raw.get("scope", [])),
        status=_normalize_text(raw.get("status"), "unknown"),
        raw_ref=raw_ref or f"thread://artifacts/governance/{source_slug}.json",
    )
    return review, evidence
