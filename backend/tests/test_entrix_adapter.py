from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

from deerflow.governance import EntrixAdapterError, EntrixCliAdapter, map_entrix_result


class EntrixMapperTests(unittest.TestCase):
    def test_map_entrix_json_to_review_and_evidence(self):
        raw = {
            "status": "warn",
            "findings": [
                {
                    "severity": "high",
                    "category": "governance",
                    "message": "high-risk path requires architecture review",
                }
            ],
        }

        review, evidence = map_entrix_result(
            task_id="task_001",
            command="entrix run --changed-only --base HEAD~1 --output -",
            raw=raw,
            source="entrix.run_changed_only",
        )

        self.assertEqual(review.findings[0].severity, "high")
        self.assertEqual(review.findings[0].source, "entrix.run_changed_only")
        self.assertEqual(evidence.tool, "entrix")
        self.assertEqual(evidence.status, "warn")

    def test_map_entrix_json_normalizes_unknown_severity(self):
        raw = {"status": "fail", "findings": [{"severity": "urgent", "message": "unknown severity"}]}
        review, _ = map_entrix_result(
            task_id="task_001",
            command="entrix validate --output -",
            raw=raw,
        )
        self.assertEqual(review.findings[0].severity, "medium")

    def test_map_entrix_json_wraps_dict_findings_and_normalizes_scope(self):
        raw = {
            "status": "ok",
            "findings": {"severity": "high", "message": "single finding object"},
            "scope": "backend/packages/harness/deerflow/compound/router.py",
        }
        review, evidence = map_entrix_result(
            task_id="task_001",
            command="entrix validate --output -",
            raw=raw,
        )
        self.assertEqual(len(review.findings), 1)
        self.assertEqual(evidence.scope, ["backend/packages/harness/deerflow/compound/router.py"])

    def test_map_entrix_json_normalizes_nullable_text_fields(self):
        raw = {
            "status": None,
            "findings": [{"severity": "high", "category": None, "message": None}],
        }
        review, evidence = map_entrix_result(
            task_id="task_001",
            command="entrix validate --output -",
            raw=raw,
        )
        self.assertEqual(review.findings[0].category, "governance")
        self.assertEqual(review.findings[0].message, "Entrix reported a governance finding.")
        self.assertEqual(evidence.status, "unknown")


class EntrixCliAdapterTests(unittest.TestCase):
    def test_run_changed_only_builds_expected_command(self):
        adapter = EntrixCliAdapter(binary="entrix")
        completed = subprocess.CompletedProcess(
            args=["entrix"],
            returncode=0,
            stdout='{"status":"ok","findings":[]}',
            stderr="",
        )

        with patch("deerflow.governance.entrix_adapter.subprocess.run", return_value=completed) as mock_run:
            result = adapter.run_changed_only("/repo", base_ref="HEAD~1", files=["a.py", "b.py"])

        self.assertEqual(result["status"], "ok")
        mock_run.assert_called_once_with(
            ["entrix", "run", "--changed-only", "--base", "HEAD~1", "--output", "-", "--files", "a.py,b.py"],
            cwd="/repo",
            capture_output=True,
            text=True,
            check=False,
        )

    def test_review_trigger_accepts_warning_exit_code(self):
        adapter = EntrixCliAdapter(binary="entrix")
        completed = subprocess.CompletedProcess(
            args=["entrix"],
            returncode=1,
            stdout='{"status":"warn","findings":[{"severity":"low","message":"warn"}]}',
            stderr="",
        )

        with patch("deerflow.governance.entrix_adapter.subprocess.run", return_value=completed):
            result = adapter.review_trigger("/repo", base_ref="origin/main")

        self.assertEqual(result["status"], "warn")

    def test_validate_raises_on_invalid_json(self):
        adapter = EntrixCliAdapter(binary="entrix")
        completed = subprocess.CompletedProcess(
            args=["entrix"],
            returncode=0,
            stdout="{not-json}",
            stderr="",
        )

        with patch("deerflow.governance.entrix_adapter.subprocess.run", return_value=completed):
            with self.assertRaises(EntrixAdapterError):
                adapter.validate("/repo")

    def test_validate_raises_when_binary_missing(self):
        adapter = EntrixCliAdapter(binary="missing-entrix")
        with patch("deerflow.governance.entrix_adapter.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(EntrixAdapterError):
                adapter.validate("/repo")

    def test_validate_raises_on_warning_exit_without_json_output(self):
        adapter = EntrixCliAdapter(binary="entrix")
        completed = subprocess.CompletedProcess(
            args=["entrix"],
            returncode=1,
            stdout="",
            stderr="bad config",
        )

        with patch("deerflow.governance.entrix_adapter.subprocess.run", return_value=completed):
            with self.assertRaises(EntrixAdapterError):
                adapter.validate("/repo")

    def test_validate_raises_on_success_exit_without_json_output(self):
        adapter = EntrixCliAdapter(binary="entrix")
        completed = subprocess.CompletedProcess(
            args=["entrix"],
            returncode=0,
            stdout="",
            stderr="",
        )

        with patch("deerflow.governance.entrix_adapter.subprocess.run", return_value=completed):
            with self.assertRaises(EntrixAdapterError):
                adapter.validate("/repo")
