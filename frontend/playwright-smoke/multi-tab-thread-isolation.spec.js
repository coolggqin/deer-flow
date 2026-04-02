import { expect, test } from "@playwright/test";

async function ensureThread(request, threadId, title) {
  await request.post("http://127.0.0.1:2026/api/threads", {
    data: {
      thread_id: threadId,
      metadata: { source: "codex-multi-tab-smoke" },
    },
  });

  await request.post(`http://127.0.0.1:2026/api/threads/${threadId}/state`, {
    data: {
      values: {
        title,
      },
    },
  });
}

test("different-thread pages stay interactive during a remote run", async ({
  browser,
  request,
}) => {
  const threadA = "multi-tab-isolation-a";
  const threadB = "multi-tab-isolation-b";

  await ensureThread(request, threadA, "Isolation A");
  await ensureThread(request, threadB, "Isolation B");

  const context = await browser.newContext();
  const pageA = await context.newPage();
  const pageB = await context.newPage();

  await pageA.goto(`http://127.0.0.1:2026/workspace/chats/${threadA}`, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });
  await pageB.goto(`http://127.0.0.1:2026/workspace/chats/${threadB}`, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });

  const textareaB = pageB.locator("textarea[name='message']:visible").first();
  const formB = pageB.locator("form").filter({ has: textareaB }).first();
  const submitB = formB.locator("button[type='submit']:visible").last();

  await expect(textareaB).toBeVisible({ timeout: 30000 });
  await expect(textareaB).toBeEnabled();
  await expect(submitB).toBeEnabled();

  await pageA.evaluate(({ threadId }) => {
    const timestamp = Date.now();
    window.localStorage.setItem(
      `deerflow.thread-sync.run.${threadId}`,
      JSON.stringify({
        originTabId: "playwright-remote-tab",
        threadId,
        updatedAt: timestamp,
      }),
    );
    window.localStorage.setItem(
      "deerflow.thread-sync.event",
      JSON.stringify({
        kind: "thread-sync",
        originTabId: "playwright-remote-tab",
        reason: "run-started",
        threadId,
        timestamp,
      }),
    );
  }, { threadId: threadA });

  await expect(textareaB).toBeEnabled();
  await expect(submitB).toBeEnabled();

  await context.close();
});
