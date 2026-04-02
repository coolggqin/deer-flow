import { expect, test } from "@playwright/test";

import {
  dispatchRemoteRunFinished,
  dispatchRemoteRunStarted,
  ensureThread,
  getChatControls,
} from "./multi-tab-helpers.js";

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

  const { disabledHint: disabledHintB, submit: submitB, textarea: textareaB } =
    await getChatControls(pageB);

  await expect(textareaB).toBeEnabled();
  await expect(submitB).toBeEnabled();
  await expect
    .poll(() =>
      pageB.evaluate(() =>
        window.sessionStorage.getItem("deerflow.thread-sync.tab-id"),
      ),
    )
    .toBeTruthy();

  await dispatchRemoteRunStarted(pageA, threadId);

  await expect(textareaB).toBeDisabled();
  await expect(submitB).toBeDisabled();
  await expect(disabledHintB).toContainText(
    "currently running in another tab",
  );

  await dispatchRemoteRunFinished(pageA, threadId);

  await expect(textareaB).toBeEnabled({ timeout: 30000 });
  await expect(submitB).toBeEnabled();
  await expect(disabledHintB).toHaveCount(0);

  await context.close();
});
