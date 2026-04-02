from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


CompoundMode = Literal["lite", "standard", "deep"]
CompoundGovernanceMode = Literal["off", "standard", "deep"]
GovernanceAction = Literal["fail_open", "fail_closed"]


class CompoundGovernancePolicyConfig(BaseModel):
    """Runtime governance policy matrix for Entrix sidecar decisions."""

    adapter_error_action: GovernanceAction = Field(
        default="fail_open",
        description="How to handle Entrix adapter execution errors.",
    )
    default_finding_action: GovernanceAction = Field(
        default="fail_open",
        description="Fallback action for findings that do not match explicit fail-closed lists.",
    )
    fail_closed_categories: list[str] = Field(
        default_factory=lambda: ["security", "api_contract", "hard_architecture"],
        description="Finding categories that block the run after governance evaluation.",
    )
    fail_closed_severities: list[str] = Field(
        default_factory=lambda: ["critical"],
        description="Finding severities that block the run after governance evaluation.",
    )


class CompoundConfig(BaseModel):
    """Optional compound-orchestration defaults.

    Task 2 keeps this config narrow so Task 5 can thread it into runtime
    assembly without forcing broad schema churn now.
    """

    enabled: bool = Field(default=False, description="Enable compound orchestration defaults for future runtime integration")
    auto_metadata_enabled: bool = Field(
        default=False,
        description="Derive compound metadata from deterministic run metadata when explicit compound metadata is absent.",
    )
    default_mode: CompoundMode = Field(default="standard", description="Default compound route mode when no explicit rule matches")
    auto_governance_min_mode: CompoundGovernanceMode = Field(
        default="deep",
        description="Minimum derived mode required to auto-enable governance when deterministic metadata is present.",
    )
    routing_rules_path: str | None = Field(
        default=None,
        description="Optional path to a custom compound routing rules YAML file",
    )
    governance: CompoundGovernancePolicyConfig = Field(
        default_factory=CompoundGovernancePolicyConfig,
        description="Entrix fail-open / fail-closed policy defaults.",
    )

    def resolve_routing_rules_path(self) -> Path | None:
        if self.routing_rules_path is None:
            return None
        return Path(self.routing_rules_path).expanduser().resolve()
