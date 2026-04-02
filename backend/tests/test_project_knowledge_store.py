from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import tempfile
import unittest

from deerflow.knowledge.promotion import promote_candidate
from deerflow.knowledge.retrieval import RetrievalQuery
from deerflow.knowledge.schema import KnowledgeCandidate, KnowledgeEvidence, ProjectKnowledgeItem
from deerflow.knowledge.store import ProjectKnowledgeStore


def _candidate(
    *,
    item_id: str = "compound-routing-contract",
    kind: str = "integration",
    confidence: float = 0.92,
    path_hints: list[str] | None = None,
    evidence: list[KnowledgeEvidence] | None = None,
    content: str = "Compound mode uses deterministic routing rules stored alongside harness code.",
):
    now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)
    return KnowledgeCandidate(
        id=item_id,
        kind=kind,
        title="Compound routing contract",
        summary="Routing mode selection is deterministic and file-backed.",
        content=content,
        tags=["compound", "routing"],
        path_hints=path_hints or ["backend/packages/harness/deerflow/compound/router.py"],
        confidence=confidence,
        evidence=evidence
        or [
            KnowledgeEvidence(
                kind="file",
                ref="backend/packages/harness/deerflow/compound/router.py",
                summary="Router implementation defines mode selection rules.",
            )
        ],
        created_at=now,
        updated_at=now,
        source="compound-review",
    )


class ProjectKnowledgeStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.mkdtemp(prefix="project-knowledge-")
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir, ignore_errors=True))
        self.store = ProjectKnowledgeStore(root=f"{self.tmp_dir}/project-knowledge")

    def test_promote_candidate_accepts_evidence_backed_high_confidence_project_knowledge(self):
        decision = promote_candidate(_candidate(), store=self.store)

        self.assertEqual(decision.status, "promoted")
        self.assertIsNotNone(decision.item)
        assert decision.item is not None
        self.assertEqual(decision.item.kind, "integration")
        self.assertTrue(decision.item.evidence[0].ref.endswith("compound/router.py"))

        saved_path = self.store.item_path("compound-routing-contract", "integration")
        self.assertTrue(saved_path.exists())
        text = saved_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("kind: integration", text)
        self.assertIn("Compound mode uses deterministic routing rules", text)

    def test_store_rejects_unsafe_path_components(self):
        with self.assertRaises(ValueError):
            self.store.item_path("../escape", "integration")

        with self.assertRaises(ValueError):
            self.store.item_path("safe-id", "../escape")

    def test_store_rejects_symlinked_kind_directory_that_escapes_root(self):
        self.store.root.mkdir(parents=True, exist_ok=True)
        outside_dir = Path(self.tmp_dir) / "outside-write"
        outside_dir.mkdir(parents=True, exist_ok=True)
        (self.store.root / "integration").symlink_to(outside_dir, target_is_directory=True)

        with self.assertRaises(ValueError):
            self.store.save(
                ProjectKnowledgeItem(
                    id="escaped-write",
                    kind="integration",
                    title="Escaped write",
                    summary="Should not be written outside the knowledge root.",
                    content="blocked",
                    tags=[],
                    path_hints=[],
                    confidence=0.9,
                    evidence=[
                        KnowledgeEvidence(
                            kind="file",
                            ref="backend/packages/harness/deerflow/compound/router.py",
                            summary="Router implementation.",
                        )
                    ],
                    source="review",
                    created_at=datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc),
                    updated_at=datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc),
                    promoted_at=datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc),
                )
            )

    def test_promote_candidate_rejects_non_project_kinds_and_low_confidence(self):
        rejected_kind = promote_candidate(
            _candidate(item_id="user-pref", kind="user_preference"),
            store=self.store,
        )
        rejected_confidence = promote_candidate(
            _candidate(item_id="weak-signal", confidence=0.61),
            store=self.store,
        )

        self.assertEqual(rejected_kind.status, "rejected")
        self.assertIsNone(rejected_kind.item)
        self.assertTrue(any("project knowledge" in reason.lower() for reason in rejected_kind.reasons))

        self.assertEqual(rejected_confidence.status, "rejected")
        self.assertIsNone(rejected_confidence.item)
        self.assertTrue(any("confidence" in reason.lower() for reason in rejected_confidence.reasons))
        self.assertFalse(self.store.item_path("user-pref", "user_preference").exists())

    def test_promote_candidate_rejects_unsafe_identifier_without_raising(self):
        decision = promote_candidate(
            _candidate(item_id="../escape"),
            store=self.store,
        )

        self.assertEqual(decision.status, "rejected")
        self.assertIsNone(decision.item)
        self.assertTrue(any("escapes project knowledge root" in reason.lower() or "invalid item_id" in reason.lower() for reason in decision.reasons))

    def test_store_search_prefers_path_overlap_then_recency_and_confidence(self):
        now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)

        self.store.save(
            ProjectKnowledgeItem(
                id="routing-rules",
                kind="integration",
                title="Compound routing rules",
                summary="The router uses labels, changed paths, and diff size thresholds.",
                content="Promoted routing guidance.",
                tags=["compound", "routing"],
                path_hints=["backend/packages/harness/deerflow/compound/router.py"],
                confidence=0.88,
                evidence=[
                    KnowledgeEvidence(
                        kind="file",
                        ref="backend/packages/harness/deerflow/compound/router.py",
                        summary="Router implementation.",
                    )
                ],
                source="review",
                created_at=now - timedelta(days=3),
                updated_at=now - timedelta(days=1),
                promoted_at=now - timedelta(days=1),
            )
        )
        self.store.save(
            ProjectKnowledgeItem(
                id="lifecycle-sequence",
                kind="workflow",
                title="Compound lifecycle sequence",
                summary="The lifecycle coordinates reviewer, verifier, and promoter.",
                content="Promoted lifecycle guidance.",
                tags=["compound", "lifecycle"],
                path_hints=["backend/packages/harness/deerflow/compound/lifecycle.py"],
                confidence=0.97,
                evidence=[
                    KnowledgeEvidence(
                        kind="file",
                        ref="backend/packages/harness/deerflow/compound/lifecycle.py",
                        summary="Lifecycle implementation.",
                    )
                ],
                source="review",
                created_at=now - timedelta(days=1),
                updated_at=now,
                promoted_at=now,
            )
        )

        results = self.store.search(
            RetrievalQuery(
                text="routing rules",
                path_hints=["backend/packages/harness/deerflow/compound/"],
                limit=2,
            ),
            now=now,
        )

        self.assertEqual([match.item.id for match in results], ["routing-rules", "lifecycle-sequence"])
        self.assertGreater(results[0].score, results[1].score)

    def test_store_search_excludes_unrelated_items(self):
        now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)
        self.store.save(
            ProjectKnowledgeItem(
                id="unrelated-item",
                kind="workflow",
                title="Unrelated item",
                summary="No overlap with the query.",
                content="Nothing about the target path or text.",
                tags=["different"],
                path_hints=["backend/packages/harness/deerflow/knowledge/store.py"],
                confidence=0.99,
                evidence=[
                    KnowledgeEvidence(
                        kind="file",
                        ref="backend/packages/harness/deerflow/knowledge/store.py",
                        summary="Store implementation.",
                    )
                ],
                source="review",
                created_at=now,
                updated_at=now,
                promoted_at=now,
            )
        )

        results = self.store.search(
            RetrievalQuery(
                text="router safeguards",
                path_hints=["backend/packages/harness/deerflow/compound/router.py"],
                limit=5,
            ),
            now=now,
        )

        self.assertEqual(results, [])

    def test_store_ignores_invalid_and_out_of_root_files_during_load(self):
        now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)
        self.store.save(
            ProjectKnowledgeItem(
                id="valid-item",
                kind="integration",
                title="Valid item",
                summary="A valid knowledge item.",
                content="Valid content.",
                tags=["compound"],
                path_hints=["backend/packages/harness/deerflow/compound/router.py"],
                confidence=0.91,
                evidence=[
                    KnowledgeEvidence(
                        kind="file",
                        ref="backend/packages/harness/deerflow/compound/router.py",
                        summary="Router implementation.",
                    )
                ],
                source="review",
                created_at=now,
                updated_at=now,
                promoted_at=now,
            )
        )

        invalid_path = self.store.root / "integration" / "invalid-frontmatter.md"
        invalid_path.parent.mkdir(parents=True, exist_ok=True)
        invalid_path.write_text("---\n- not\n- a\n- mapping\n---\n\nbad\n", encoding="utf-8")

        malformed_yaml_path = self.store.root / "integration" / "malformed-yaml.md"
        malformed_yaml_path.write_text("---\nkind: [\n---\n\nbroken\n", encoding="utf-8")

        outside_dir = Path(self.tmp_dir) / "outside"
        outside_dir.mkdir(parents=True, exist_ok=True)
        outside_target = outside_dir / "outside.md"
        outside_target.write_text("outside\n", encoding="utf-8")
        symlink_path = self.store.root / "integration" / "outside-link.md"
        try:
            symlink_path.symlink_to(outside_target)
        except OSError:
            symlink_path = None

        loop_path = self.store.root / "integration" / "loop.md"
        try:
            loop_path.symlink_to(loop_path)
        except OSError:
            loop_path = None

        items = self.store.load_all()

        self.assertEqual([item.id for item in items], ["valid-item"])
        if symlink_path is not None:
            self.assertTrue(symlink_path.is_symlink())
        if loop_path is not None:
            self.assertTrue(loop_path.is_symlink())

    def test_store_loads_crlf_frontmatter_files(self):
        path = self.store.root / "integration" / "crlf-item.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "---\r\n"
            "id: crlf-item\r\n"
            "kind: integration\r\n"
            "title: CRLF Item\r\n"
            "summary: Loads with CRLF line endings.\r\n"
            "tags:\r\n"
            "  - compound\r\n"
            "path_hints:\r\n"
            "  - backend/packages/harness/deerflow/compound/router.py\r\n"
            "confidence: 0.9\r\n"
            "evidence:\r\n"
            "  - kind: file\r\n"
            "    ref: backend/packages/harness/deerflow/compound/router.py\r\n"
            "    summary: Router implementation.\r\n"
            "source: review\r\n"
            "created_at: 2026-04-01T08:00:00+00:00\r\n"
            "updated_at: 2026-04-01T08:00:00+00:00\r\n"
            "promoted_at: 2026-04-01T08:00:00+00:00\r\n"
            "---\r\n"
            "\r\n"
            "CRLF body content.\r\n",
            encoding="utf-8",
        )

        items = self.store.load_all()

        self.assertEqual([item.id for item in items], ["crlf-item"])

    def test_store_search_accepts_naive_timestamps_from_frontmatter(self):
        path = self.store.root / "integration" / "naive-item.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "---\n"
            "id: naive-item\n"
            "kind: integration\n"
            "title: Naive timestamps\n"
            "summary: Timestamps omit timezone information.\n"
            "tags:\n"
            "  - compound\n"
            "path_hints:\n"
            "  - backend/packages/harness/deerflow/compound/router.py\n"
            "confidence: 0.85\n"
            "evidence:\n"
            "  - kind: file\n"
            "    ref: backend/packages/harness/deerflow/compound/router.py\n"
            "    summary: Router implementation.\n"
            "source: review\n"
            "created_at: 2026-04-01T08:00:00\n"
            "updated_at: 2026-04-01T08:00:00\n"
            "promoted_at: 2026-04-01T08:00:00\n"
            "---\n\n"
            "Naive timestamp content.\n",
            encoding="utf-8",
        )

        results = self.store.search(
            RetrievalQuery(text="naive timestamps", path_hints=["backend/packages/harness/deerflow/compound/router.py"]),
            now=datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc),
        )

        self.assertEqual([match.item.id for match in results], ["naive-item"])

    def test_store_search_accepts_naive_now_argument(self):
        now = datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc)
        self.store.save(
            ProjectKnowledgeItem(
                id="aware-item",
                kind="integration",
                title="Aware item",
                summary="Stored with timezone-aware timestamps.",
                content="Aware content.",
                tags=["compound"],
                path_hints=["backend/packages/harness/deerflow/compound/router.py"],
                confidence=0.86,
                evidence=[
                    KnowledgeEvidence(
                        kind="file",
                        ref="backend/packages/harness/deerflow/compound/router.py",
                        summary="Router implementation.",
                    )
                ],
                source="review",
                created_at=now,
                updated_at=now,
                promoted_at=now,
            )
        )

        results = self.store.search(
            RetrievalQuery(text="aware item", path_hints=["backend/packages/harness/deerflow/compound/router.py"]),
            now=datetime(2026, 4, 1, 9, 0),
        )

        self.assertEqual([match.item.id for match in results], ["aware-item"])

    def test_store_rejects_frontmatter_identity_mismatch(self):
        path = self.store.root / "integration" / "routing-rules.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "---\n"
            "id: other-id\n"
            "kind: workflow\n"
            "title: Mismatch\n"
            "summary: Frontmatter disagrees with the file path.\n"
            "tags: []\n"
            "path_hints: []\n"
            "confidence: 0.9\n"
            "evidence:\n"
            "  - kind: file\n"
            "    ref: backend/packages/harness/deerflow/compound/router.py\n"
            "    summary: Router implementation.\n"
            "source: review\n"
            "created_at: 2026-04-01T08:00:00+00:00\n"
            "updated_at: 2026-04-01T08:00:00+00:00\n"
            "promoted_at: 2026-04-01T08:00:00+00:00\n"
            "---\n\n"
            "Mismatch content.\n",
            encoding="utf-8",
        )

        items = self.store.load_all()

        self.assertEqual(items, [])
