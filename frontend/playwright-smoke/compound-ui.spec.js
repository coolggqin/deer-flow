import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";

test("compound status card renders on thread page", async ({ page }) => {
  const threadId = "compound-smoke";
  const gatewayScript = `
import json
from pathlib import Path

thread_id = ${JSON.stringify(threadId)}
governance_dir = Path("/app/backend/.deer-flow/threads") / thread_id / "user-data" / "outputs" / "governance"
governance_dir.mkdir(parents=True, exist_ok=True)

run_payload = {
  "raw": {
    "status": "fail",
    "findings": [
      {"severity": "high", "category": "security", "message": "blocked"},
      {"severity": "medium", "category": "maintainability", "message": "warn"},
    ],
  },
  "review": {
    "findings": [
      {"severity": "high", "category": "security", "message": "blocked"},
      {"severity": "medium", "category": "maintainability", "message": "warn"},
    ],
  },
  "evidence": {
    "tool": "entrix",
    "status": "fail",
    "raw_ref": "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
  },
  "policy": {
    "action": "fail_closed",
  },
}

trigger_payload = {
  "raw": {
    "status": "warn",
    "findings": [
      {"severity": "low", "category": "governance", "message": "note"},
    ],
  },
  "review": {
    "findings": [
      {"severity": "low", "category": "governance", "message": "note"},
    ],
  },
  "evidence": {
    "tool": "entrix",
    "status": "warn",
    "raw_ref": "/mnt/user-data/outputs/governance/entrix-review-trigger.json",
  },
  "policy": {
    "action": "fail_open",
  },
}

(governance_dir / "entrix-run-changed-only.json").write_text(json.dumps(run_payload, indent=2), encoding="utf-8")
(governance_dir / "entrix-review-trigger.json").write_text(json.dumps(trigger_payload, indent=2), encoding="utf-8")
`;

  execFileSync("docker", ["exec", "-i", "deer-flow-gateway", "python", "-c", gatewayScript], {
    stdio: "inherit",
  });

  await page.request.post("http://127.0.0.1:2026/api/threads", {
    data: {
      thread_id: threadId,
      metadata: { source: "codex-smoke" },
    },
  });
  await page.request.post(`http://127.0.0.1:2026/api/threads/${threadId}/state`, {
    data: {
      values: {
        title: "Compound Smoke",
        compound_mode: "deep",
        compound_auto_reason: "matched rule deep-label",
        project_knowledge_refs: ["routing-rules", "governance-pattern"],
        compound_recommended_checks: [
          "entrix run --changed-only --base origin/main --output -",
          "entrix review-trigger --base origin/main --json",
        ],
        compound_governance_artifacts: [
          "/mnt/user-data/outputs/governance/entrix-run-changed-only.json",
          "/mnt/user-data/outputs/governance/entrix-review-trigger.json",
        ],
      },
    },
  });

  await page.goto("http://127.0.0.1:2026/workspace/chats/compound-smoke", {
    waitUntil: "networkidle",
    timeout: 120000,
  });

  await expect(page.getByText("Compound Context")).toBeVisible({
    timeout: 30000,
  });
  await expect(page.locator('[data-slot="badge"]').filter({ hasText: "deep" }).first()).toBeVisible();
  await expect(page.getByText("Auto reason: matched rule deep-label")).toBeVisible();
  await expect(page.getByText("routing-rules")).toBeVisible();
  await expect(
    page.getByText("entrix review-trigger --base origin/main --json"),
  ).toBeVisible();
  await expect(page.getByText("Findings: 2")).toBeVisible();
  await expect(page.getByText("Blocking: 1")).toBeVisible();
  await expect(page.getByText("Warnings: 1").first()).toBeVisible();
  await expect(page.getByText("fail_closed")).toBeVisible();
  await expect(page.getByText("fail_open")).toBeVisible();
});
