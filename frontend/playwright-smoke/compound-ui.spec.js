import { expect, test } from "@playwright/test";

test("compound status card renders on thread page", async ({ page }) => {
  await page.goto("http://127.0.0.1:2026/workspace/chats/compound-smoke", {
    waitUntil: "networkidle",
    timeout: 120000,
  });

  await expect(page.getByText("Compound Context")).toBeVisible({
    timeout: 30000,
  });
  await expect(page.getByText("deep")).toBeVisible();
  await expect(page.getByText("routing-rules")).toBeVisible();
  await expect(
    page.getByText("entrix review-trigger --base origin/main --json"),
  ).toBeVisible();
});
