import { expect, test } from "@playwright/test";

import {
  dispatchRemoteRunFinished,
  dispatchRemoteRunStarted,
  ensureThread,
  getChatControls,
} from "./multi-tab-helpers.js";

function getControlPage(pages, activeThreadId) {
  const controlPage = pages.find((pageInfo) => pageInfo.threadId !== activeThreadId);
  if (!controlPage) {
    throw new Error(`No control page available for ${activeThreadId}`);
  }
  return controlPage.page;
}

test("five different thread pages only lock the matching tab", async ({
  browser,
  request,
}) => {
  const threads = Array.from({ length: 5 }, (_, index) => ({
    threadId: `multi-tab-five-${index + 1}`,
    title: `Matrix ${index + 1}`,
  }));

  for (const thread of threads) {
    await ensureThread(request, thread.threadId, thread.title);
  }

  const context = await browser.newContext();
  const pages = [];

  for (const thread of threads) {
    const page = await context.newPage();
    await page.goto(`http://127.0.0.1:2026/workspace/chats/${thread.threadId}`, {
      waitUntil: "domcontentloaded",
      timeout: 120000,
    });

    pages.push({
      ...thread,
      page,
      ...(await getChatControls(page)),
    });
  }

  for (const activePage of pages) {
    const controlPage = getControlPage(pages, activePage.threadId);

    await dispatchRemoteRunStarted(controlPage, activePage.threadId);

    for (const pageInfo of pages) {
      if (pageInfo.threadId === activePage.threadId) {
        await expect(pageInfo.textarea).toBeDisabled();
        await expect(pageInfo.submit).toBeDisabled();
      } else {
        await expect(pageInfo.textarea).toBeEnabled();
        await expect(pageInfo.submit).toBeEnabled();
      }
    }

    await dispatchRemoteRunFinished(controlPage, activePage.threadId);

    for (const pageInfo of pages) {
      await expect(pageInfo.textarea).toBeEnabled({ timeout: 30000 });
      await expect(pageInfo.submit).toBeEnabled();
    }
  }

  await context.close();
});
