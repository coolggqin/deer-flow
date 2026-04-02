from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RiskLevel = Literal["low", "medium", "high", "critical"]
FindingSeverity = Literal["info", "low", "medium", "high", "critical"]
KnowledgeConfidence = Literal["low", "medium", "high"]
KnowledgePromotionStatus = Literal["candidate", "promoted", "rejected"]


class _StrictArtifactModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BlastRadius(_StrictArtifactModel):
    paths: list[str] = Field(default_factory=list)
    components: list[str] = Field(default_factory=list)
    risk_level: RiskLevel


class PlanArtifact(_StrictArtifactModel):
    id: str
    task_id: str
    goal: str
    constraints: list[str] = Field(default_factory=list)
    blast_radius: BlastRadius
    acceptance_criteria: list[str] = Field(default_factory=list)
    proposed_checks: list[str] = Field(default_factory=list)
    knowledge_refs: list[str] = Field(default_factory=list)


class ReviewFinding(_StrictArtifactModel):
    source: str
    severity: FindingSeverity
    category: str
    message: str
    evidence_refs: list[str] = Field(default_factory=list)


class ReviewArtifact(_StrictArtifactModel):
    id: str
    task_id: str
    findings: list[ReviewFinding] = Field(default_factory=list)


class EvidenceArtifact(_StrictArtifactModel):
    id: str
    task_id: str
    tool: str
    command: str
    scope: list[str] = Field(default_factory=list)
    status: str
    raw_ref: str


class KnowledgeArtifact(_StrictArtifactModel):
    id: str
    kind: str
    statement: str
    rationale: str
    confidence: KnowledgeConfidence
    evidence_refs: list[str] = Field(default_factory=list)
    promotion_status: KnowledgePromotionStatus = "candidate"
