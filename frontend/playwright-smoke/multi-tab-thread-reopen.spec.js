import { expect, test } from "@playwright/test";

import {
  dispatchRemoteRunFinished,
  ensureThread,
  getChatControls,
} from "./multi-tab-helpers.js";

test("page opened after a remote run starts immediately inherits the lock", async ({
  browser,
  request,
}) => {
  const threadId = "multi-tab-reopen";
  const threadUrl = `http://127.0.0.1:2026/workspace/chats/${threadId}`;

  await ensureThread(request, threadId, "Multi Tab Reopen");

  const context = await browser.newContext();
  const sourcePage = await context.newPage();
  await sourcePage.goto(threadUrl, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });

  await sourcePage.evaluate(({ threadId }) => {
    const timestamp = Date.now();
    const payload = {
      markerKey: `deerflow.thread-sync.run.${threadId}`,
      markerValue: JSON.stringify({
        originTabId: "playwright-remote-tab",
        threadId,
        updatedAt: timestamp,
      }),
      eventValue: JSON.stringify({
        kind: "thread-sync",
        originTabId: "playwright-remote-tab",
        reason: "run-started",
        threadId,
        timestamp,
      }),
    };
    window.__deerFlowTestChannel ??= new BroadcastChannel("deerflow.thread-sync");
    window.localStorage.setItem(payload.markerKey, payload.markerValue);
    window.localStorage.setItem("deerflow.thread-sync.event", payload.eventValue);
    window.__deerFlowTestChannel.postMessage(JSON.parse(payload.eventValue));
  }, { threadId });

  const reopenedPage = await context.newPage();
  await reopenedPage.goto(threadUrl, {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });

  const { disabledHint, submit, textarea } = await getChatControls(reopenedPage);
  await expect(textarea).toBeDisabled();
  await expect(submit).toBeDisabled();
  await expect(disabledHint).toContainText(/currently running|Checking whether this thread/);

  await dispatchRemoteRunFinished(sourcePage, threadId);

  await expect(textarea).toBeEnabled({ timeout: 30000 });
  await expect(submit).toBeEnabled();
  await expect(disabledHint).toHaveCount(0);

  await context.close();
});
