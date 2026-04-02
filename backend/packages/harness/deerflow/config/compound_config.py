from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


CompoundMode = Literal["lite", "standard", "deep"]


class CompoundConfig(BaseModel):
    """Optional compound-orchestration defaults.

    Task 2 keeps this config narrow so Task 5 can thread it into runtime
    assembly without forcing broad schema churn now.
    """

    enabled: bool = Field(default=False, description="Enable compound orchestration defaults for future runtime integration")
    default_mode: CompoundMode = Field(default="standard", description="Default compound route mode when no explicit rule matches")
    routing_rules_path: str | None = Field(
        default=None,
        description="Optional path to a custom compound routing rules YAML file",
    )

    def resolve_routing_rules_path(self) -> Path | None:
        if self.routing_rules_path is None:
            return None
        return Path(self.routing_rules_path).expanduser().resolve()
