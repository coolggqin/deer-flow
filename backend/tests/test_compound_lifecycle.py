from __future__ import annotations

import unittest

from deerflow.compound.lifecycle import CompoundLifecycle, CompoundLifecycleState


class CompoundLifecycleTests(unittest.TestCase):
    def test_lifecycle_runs_reviewer_verifier_promoter_in_order(self):
        calls: list[str] = []

        def reviewer(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("reviewer")
            state.review_artifacts.append("review-complete")
            return state

        def verifier(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("verifier")
            state.verification_artifacts.append("verification-complete")
            return state

        def promoter(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("promoter")
            state.promoted_refs.append("knowledge://compound")
            return state

        lifecycle = CompoundLifecycle(reviewer=reviewer, verifier=verifier, promoter=promoter)

        state = lifecycle.run(CompoundLifecycleState(task_id="task-2", route_mode="standard"))

        self.assertEqual(calls, ["reviewer", "verifier", "promoter"])
        self.assertEqual(state.stage_history, ["reviewer", "verifier", "promoter"])
        self.assertEqual(
            state.stage_status,
            {
                "reviewer": "completed",
                "verifier": "completed",
                "promoter": "completed",
            },
        )
        self.assertEqual(state.review_artifacts, ["review-complete"])
        self.assertEqual(state.verification_artifacts, ["verification-complete"])
        self.assertEqual(state.promoted_refs, ["knowledge://compound"])
        self.assertIsNone(state.current_stage)

    def test_lifecycle_stops_after_halt_signal(self):
        calls: list[str] = []

        def reviewer(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("reviewer")
            state.halt("review requires manual follow-up")
            return state

        def verifier(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("verifier")
            return state

        def promoter(state: CompoundLifecycleState) -> CompoundLifecycleState:
            calls.append("promoter")
            return state

        lifecycle = CompoundLifecycle(reviewer=reviewer, verifier=verifier, promoter=promoter)

        state = lifecycle.run(CompoundLifecycleState(task_id="task-2", route_mode="deep"))

        self.assertEqual(calls, ["reviewer"])
        self.assertEqual(state.stage_history, ["reviewer"])
        self.assertEqual(
            state.stage_status,
            {
                "reviewer": "completed",
                "verifier": "pending",
                "promoter": "pending",
            },
        )
        self.assertTrue(state.halted)
        self.assertEqual(state.halt_reason, "review requires manual follow-up")
        self.assertIsNone(state.current_stage)
