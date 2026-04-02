from __future__ import annotations

from datetime import datetime
from pathlib import Path
import logging
import re

import yaml

from deerflow.config.paths import get_paths
from deerflow.knowledge.retrieval import RetrievalMatch, RetrievalQuery, rank_items
from deerflow.knowledge.schema import ProjectKnowledgeItem

logger = logging.getLogger(__name__)


class ProjectKnowledgeStore:
    _SAFE_COMPONENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root).resolve() if root is not None else get_paths().project_knowledge_dir

    def item_path(self, item_id: str, kind: str) -> Path:
        self._validate_component(kind, "kind")
        self._validate_component(item_id, "item_id")
        return self.root / kind / f"{item_id}.md"

    def save(self, item: ProjectKnowledgeItem) -> Path:
        target = self.item_path(item.id, item.kind)
        target.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_within_root(target)

        metadata = item.model_dump(mode="json", exclude={"content"})
        frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True).strip()
        target.write_text(f"---\n{frontmatter}\n---\n\n{item.content}\n", encoding="utf-8")
        return target

    def load_all(self) -> list[ProjectKnowledgeItem]:
        if not self.root.exists():
            return []

        items: list[ProjectKnowledgeItem] = []
        root = self.root.resolve()
        for path in sorted(self.root.glob("*/*.md")):
            try:
                resolved = path.resolve()
                resolved.relative_to(root)
            except (OSError, RuntimeError, ValueError):
                logger.warning("Skipping project knowledge path outside root: %s", path)
                continue

            try:
                items.append(self._load_markdown_item(resolved))
            except (OSError, RuntimeError, TypeError, ValueError, yaml.YAMLError) as exc:
                logger.warning("Skipping invalid project knowledge file %s: %s", path, exc)
        return items

    def search(self, query: RetrievalQuery, *, now: datetime | None = None) -> list[RetrievalMatch]:
        return rank_items(self.load_all(), query, now=now)

    def _load_markdown_item(self, path: Path) -> ProjectKnowledgeItem:
        text = path.read_text(encoding="utf-8")
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        if not normalized.startswith("---\n"):
            raise ValueError(f"Knowledge item {path} is missing YAML frontmatter")

        try:
            _, frontmatter_block, body = normalized.split("---\n", 2)
        except ValueError as exc:
            raise ValueError(f"Knowledge item {path} has invalid frontmatter format") from exc

        metadata = yaml.safe_load(frontmatter_block) or {}
        if not isinstance(metadata, dict):
            raise ValueError(f"Knowledge item {path} frontmatter must be a mapping")
        expected_kind = path.parent.name
        expected_id = path.stem
        if metadata.get("kind") != expected_kind or metadata.get("id") != expected_id:
            raise ValueError(f"Knowledge item {path} frontmatter must match its filesystem location")
        metadata["content"] = body.lstrip("\n").rstrip("\n")
        return ProjectKnowledgeItem.model_validate(metadata)

    def _validate_component(self, value: str, field_name: str) -> None:
        if not self._SAFE_COMPONENT_RE.match(value):
            raise ValueError(f"Invalid {field_name} {value!r}: must be a safe single path component")

    def _ensure_within_root(self, path: Path) -> None:
        root = self.root.resolve()
        resolved = path.resolve(strict=False)
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"Knowledge path escapes project knowledge root: {path}") from exc
