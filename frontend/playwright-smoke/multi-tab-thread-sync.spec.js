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

test("same-thread pages disable input during remote run and recover after finish", async ({
  browser,
  request,
}) => {
  const threadId = "multi-tab-smoke";
  const threadUrl = `http://127.0.0.1:2026/workspace/chats/${threadId}`;

  await ensureThread(request, threadId, "Multi Tab Smoke");

  const context = await browser.newContext();
  const pageA = await context.newPage();
  const pageB = await context.newPage();

  await pageA.goto(threadUrl, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });
  await pageB.goto(threadUrl, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });

  const textareaB = pageB.locator("textarea[name='message']:visible").first();
  const formB = pageB.locator("form").filter({ has: textareaB }).first();
  const submitB = formB.locator("button[type='submit']:visible").last();

  await expect(textareaB).toBeVisible({ timeout: 30000 });
  await expect(textareaB).toBeEnabled();
  await expect(submitB).toBeEnabled();
  await expect
    .poll(() =>
      pageB.evaluate(() =>
        window.sessionStorage.getItem("deerflow.thread-sync.tab-id"),
      ),
    )
    .toBeTruthy();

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
  }, { threadId });

  await expect(textareaB).toBeDisabled();
  await expect(submitB).toBeDisabled();

  await pageA.evaluate(({ threadId }) => {
    const timestamp = Date.now();
    window.localStorage.removeItem(`deerflow.thread-sync.run.${threadId}`);
    window.localStorage.setItem(
      "deerflow.thread-sync.event",
      JSON.stringify({
        kind: "thread-sync",
        originTabId: "playwright-remote-tab",
        reason: "run-finished",
        threadId,
        timestamp,
      }),
    );
  }, { threadId });

  await expect(textareaB).toBeEnabled({ timeout: 30000 });
  await expect(submitB).toBeEnabled();

  await context.close();
});
