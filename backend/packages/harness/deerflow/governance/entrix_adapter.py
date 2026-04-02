from __future__ import annotations

import json
import subprocess
from pathlib import Path


class EntrixAdapterError(RuntimeError):
    """Raised when Entrix CLI execution or decoding fails."""


class EntrixCliAdapter:
    def __init__(self, binary: str = "entrix") -> None:
        self.binary = binary

    def validate(self, cwd: str | Path) -> dict:
        return self._run_json(["validate", "--output", "-"], cwd)

    def run_changed_only(self, cwd: str | Path, *, base_ref: str, files: list[str] | None = None) -> dict:
        args = ["run", "--changed-only", "--base", base_ref, "--output", "-"]
        if files:
            args.extend(["--files", ",".join(files)])
        return self._run_json(args, cwd)

    def review_trigger(self, cwd: str | Path, *, base_ref: str) -> dict:
        return self._run_json(["review-trigger", "--base", base_ref, "--json"], cwd)

    def _run_json(self, args: list[str], cwd: str | Path) -> dict:
        try:
            result = subprocess.run(
                [self.binary, *args],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError as exc:
            raise EntrixAdapterError(f"Entrix binary not found: {self.binary}") from exc

        if result.returncode not in (0, 1):
            stderr = (result.stderr or "").strip()
            stdout = (result.stdout or "").strip()
            detail = stderr or stdout or f"exit code {result.returncode}"
            raise EntrixAdapterError(f"Entrix command failed: {detail}")

        payload = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()
        if result.returncode == 1 and not payload:
            detail = stderr or "Entrix exited with warnings but produced no JSON output"
            raise EntrixAdapterError(f"Entrix command failed: {detail}")
        if not payload:
            raise EntrixAdapterError("Entrix command failed: command produced no JSON output")

        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise EntrixAdapterError(f"Entrix emitted invalid JSON: {exc}") from exc

        if not isinstance(parsed, dict):
            raise EntrixAdapterError("Entrix output must decode to a JSON object")
        return parsed
