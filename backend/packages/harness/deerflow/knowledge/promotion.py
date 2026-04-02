from __future__ import annotations

from datetime import datetime, timezone

from deerflow.knowledge.schema import KnowledgeCandidate, ProjectKnowledgeItem, PromotionDecision
from deerflow.knowledge.store import ProjectKnowledgeStore


MIN_PROMOTION_CONFIDENCE = 0.8
REJECTED_KINDS = {
    "chat_summary",
    "prompt_style",
    "user_preference",
    "personal_context",
}


def promote_candidate(
    candidate: KnowledgeCandidate,
    *,
    store: ProjectKnowledgeStore,
    now: datetime | None = None,
) -> PromotionDecision:
    reasons: list[str] = []

    if candidate.kind in REJECTED_KINDS:
        reasons.append(f"Kind {candidate.kind!r} is not project knowledge.")
    if candidate.confidence < MIN_PROMOTION_CONFIDENCE:
        reasons.append(f"Confidence {candidate.confidence:.2f} is below the promotion threshold.")
    if not candidate.evidence:
        reasons.append("Project knowledge candidates require evidence before promotion.")

    if reasons:
        return PromotionDecision(status="rejected", reasons=reasons, item=None)

    promoted_at = now or datetime.now(timezone.utc)
    item = ProjectKnowledgeItem(
        id=candidate.id,
        kind=candidate.kind,
        title=candidate.title,
        summary=candidate.summary,
        content=candidate.content,
        tags=candidate.tags,
        path_hints=candidate.path_hints,
        confidence=candidate.confidence,
        evidence=candidate.evidence,
        source=candidate.source,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
        promoted_at=promoted_at,
    )
    try:
        store.save(item)
    except ValueError as exc:
        return PromotionDecision(status="rejected", reasons=[str(exc)], item=None)
    return PromotionDecision(status="promoted", reasons=[], item=item)
