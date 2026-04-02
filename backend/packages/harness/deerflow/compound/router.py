from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from deerflow.config.compound_config import CompoundConfig, CompoundMode


@dataclass(slots=True)
class RoutingContext:
    labels: list[str] = field(default_factory=list)
    changed_paths: list[str] = field(default_factory=list)
    diff_size: int = 0


@dataclass(slots=True)
class CompoundRouteDecision:
    mode: CompoundMode
    matched_rule: str
    reason: str


@dataclass(slots=True)
class RoutingRule:
    name: str
    mode: CompoundMode
    labels_any: tuple[str, ...] = ()
    path_prefixes_any: tuple[str, ...] = ()
    min_diff_size: int | None = None
    max_diff_size: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RoutingRule":
        return cls(
            name=data["name"],
            mode=data["mode"],
            labels_any=tuple(data.get("labels_any", ())),
            path_prefixes_any=tuple(data.get("path_prefixes_any", ())),
            min_diff_size=data.get("min_diff_size"),
            max_diff_size=data.get("max_diff_size"),
        )

    def matches(self, context: RoutingContext) -> bool:
        labels_match = not self.labels_any or any(label in context.labels for label in self.labels_any)
        paths_match = not self.path_prefixes_any or any(
            changed_path.startswith(prefix)
            for changed_path in context.changed_paths
            for prefix in self.path_prefixes_any
        )
        min_match = self.min_diff_size is None or context.diff_size >= self.min_diff_size
        max_match = self.max_diff_size is None or context.diff_size <= self.max_diff_size
        return labels_match and paths_match and min_match and max_match


class CompoundRouter:
    def __init__(
        self,
        *,
        default_mode: CompoundMode,
        lite_max_diff_size: int,
        standard_max_diff_size: int,
        rules: list[RoutingRule],
    ) -> None:
        self.default_mode = default_mode
        self.lite_max_diff_size = lite_max_diff_size
        self.standard_max_diff_size = standard_max_diff_size
        self.rules = rules

    @classmethod
    def from_default_rules(cls) -> "CompoundRouter":
        return cls.from_yaml_file(Path(__file__).with_name("routing.yaml"))

    @classmethod
    def from_config(cls, config: CompoundConfig) -> "CompoundRouter":
        rules_path = config.resolve_routing_rules_path()
        if rules_path is not None:
            return cls.from_yaml_file(rules_path, override_default_mode=config.default_mode)

        router = cls.from_default_rules()
        if config.default_mode != router.default_mode:
            router.default_mode = config.default_mode
        return router

    @classmethod
    def from_yaml_file(cls, path: Path, *, override_default_mode: CompoundMode | None = None) -> "CompoundRouter":
        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}

        thresholds = raw.get("diff_thresholds", {})
        return cls(
            default_mode=override_default_mode or raw.get("default_mode", "standard"),
            lite_max_diff_size=thresholds.get("lite_max", 80),
            standard_max_diff_size=thresholds.get("standard_max", 400),
            rules=[RoutingRule.from_dict(item) for item in raw.get("rules", [])],
        )

    def route(self, context: RoutingContext) -> CompoundRouteDecision:
        for rule in self.rules:
            if rule.matches(context):
                return CompoundRouteDecision(
                    mode=rule.mode,
                    matched_rule=rule.name,
                    reason=f"matched rule {rule.name}",
                )

        if self.default_mode != "standard":
            return CompoundRouteDecision(
                mode=self.default_mode,
                matched_rule="default-mode",
                reason=f"no rule matched; using configured default mode {self.default_mode}",
            )

        if context.diff_size <= self.lite_max_diff_size:
            return CompoundRouteDecision(mode="lite", matched_rule="diff-threshold", reason="diff size within lite threshold")
        if context.diff_size <= self.standard_max_diff_size:
            return CompoundRouteDecision(mode="standard", matched_rule="diff-threshold", reason="diff size within standard threshold")
        return CompoundRouteDecision(mode="deep", matched_rule="diff-threshold", reason="diff size exceeds standard threshold")
