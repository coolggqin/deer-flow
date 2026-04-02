from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal

from deerflow.config.compound_config import CompoundMode


StageName = Literal["reviewer", "verifier", "promoter"]
StageStatus = Literal["pending", "completed"]
StageHandler = Callable[["CompoundLifecycleState"], "CompoundLifecycleState"]


@dataclass(slots=True)
class CompoundLifecycleState:
    task_id: str
    route_mode: CompoundMode
    current_stage: StageName | None = None
    stage_history: list[StageName] = field(default_factory=list)
    stage_status: dict[StageName, StageStatus] = field(
        default_factory=lambda: {
            "reviewer": "pending",
            "verifier": "pending",
            "promoter": "pending",
        }
    )
    review_artifacts: list[str] = field(default_factory=list)
    verification_artifacts: list[str] = field(default_factory=list)
    promoted_refs: list[str] = field(default_factory=list)
    halted: bool = False
    halt_reason: str | None = None

    def halt(self, reason: str) -> None:
        self.halted = True
        self.halt_reason = reason


def _identity_stage(state: CompoundLifecycleState) -> CompoundLifecycleState:
    return state


class CompoundLifecycle:
    def __init__(
        self,
        *,
        reviewer: StageHandler = _identity_stage,
        verifier: StageHandler = _identity_stage,
        promoter: StageHandler = _identity_stage,
    ) -> None:
        self._stages: tuple[tuple[StageName, StageHandler], ...] = (
            ("reviewer", reviewer),
            ("verifier", verifier),
            ("promoter", promoter),
        )

    def run(self, state: CompoundLifecycleState) -> CompoundLifecycleState:
        for stage_name, handler in self._stages:
            if state.halted:
                break
            state.current_stage = stage_name
            state = handler(state)
            state.stage_history.append(stage_name)
            state.stage_status[stage_name] = "completed"

        state.current_stage = None
        return state
