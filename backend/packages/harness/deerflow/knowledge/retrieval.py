from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from deerflow.knowledge.schema import ProjectKnowledgeItem


_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokenize(text: str) -> set[str]:
    return {token for token in _TOKEN_RE.findall(text.lower()) if token}


def _normalize_path(path: str) -> str:
    return path.strip().rstrip("/")


def _paths_overlap(query_path: str, item_path: str) -> bool:
    left = _normalize_path(query_path)
    right = _normalize_path(item_path)
    return left == right or left.startswith(right + "/") or right.startswith(left + "/")


@dataclass(slots=True)
class RetrievalQuery:
    text: str = ""
    path_hints: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    limit: int = 5


@dataclass(slots=True)
class RetrievalMatch:
    item: ProjectKnowledgeItem
    score: float


def score_item(item: ProjectKnowledgeItem, query: RetrievalQuery, *, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    score = 0.0
    has_match_signal = False

    if any(_paths_overlap(query_path, item_path) for query_path in query.path_hints for item_path in item.path_hints):
        score += 60.0
        has_match_signal = True

    query_tokens = _tokenize(query.text)
    if query_tokens:
        haystack = " ".join([item.title, item.summary, item.content, *item.tags, *item.path_hints])
        item_tokens = _tokenize(haystack)
        overlap_count = len(query_tokens & item_tokens)
        score += 10.0 * overlap_count
        if overlap_count:
            has_match_signal = True

    if query.tags:
        tag_overlap = len(set(query.tags) & set(item.tags))
        score += 5.0 * tag_overlap
        if tag_overlap:
            has_match_signal = True

    if not has_match_signal:
        return 0.0

    age_days = max(0.0, (now - item.updated_at).total_seconds() / 86400.0)
    score += max(0.0, 20.0 - min(age_days, 20.0))
    score += item.confidence * 10.0
    return score


def rank_items(items: list[ProjectKnowledgeItem], query: RetrievalQuery, *, now: datetime | None = None) -> list[RetrievalMatch]:
    matches = [RetrievalMatch(item=item, score=score_item(item, query, now=now)) for item in items]
    matches = [match for match in matches if match.score > 0]
    matches.sort(key=lambda match: match.score, reverse=True)
    return matches[: query.limit]
