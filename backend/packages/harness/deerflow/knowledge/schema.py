from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


KnowledgeKind = str
EvidenceKind = Literal["file", "artifact", "review", "test", "command"]
PromotionStatus = Literal["promoted", "rejected"]


class _StrictKnowledgeModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class KnowledgeEvidence(_StrictKnowledgeModel):
    kind: EvidenceKind
    ref: str
    summary: str


class KnowledgeCandidate(_StrictKnowledgeModel):
    id: str
    kind: KnowledgeKind
    title: str
    summary: str
    content: str
    tags: list[str] = Field(default_factory=list)
    path_hints: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[KnowledgeEvidence] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    source: str

    @field_validator("created_at", "updated_at", mode="after")
    @classmethod
    def _ensure_aware_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class ProjectKnowledgeItem(_StrictKnowledgeModel):
    id: str
    kind: KnowledgeKind
    title: str
    summary: str
    content: str
    tags: list[str] = Field(default_factory=list)
    path_hints: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[KnowledgeEvidence] = Field(default_factory=list)
    source: str
    created_at: datetime
    updated_at: datetime
    promoted_at: datetime

    @field_validator("created_at", "updated_at", "promoted_at", mode="after")
    @classmethod
    def _ensure_aware_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class PromotionDecision(_StrictKnowledgeModel):
    status: PromotionStatus
    reasons: list[str] = Field(default_factory=list)
    item: ProjectKnowledgeItem | None = None
