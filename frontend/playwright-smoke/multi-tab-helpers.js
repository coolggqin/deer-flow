import { expect } from "@playwright/test";

export async function ensureThread(request, threadId, title) {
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

export function createThreadRunStartedPayload(threadId) {
  const timestamp = Date.now();
  return {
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
}

export function createThreadRunFinishedPayload(threadId) {
  const timestamp = Date.now();
  return {
    markerKey: `deerflow.thread-sync.run.${threadId}`,
    eventValue: JSON.stringify({
      kind: "thread-sync",
      originTabId: "playwright-remote-tab",
      reason: "run-finished",
      threadId,
      timestamp,
    }),
  };
}

export async function getChatControls(page) {
  const disabledHint = page.locator("[data-slot='input-box-disabled-hint']");
  const textarea = page.locator("textarea[name='message']:visible").first();
  const form = page.locator("form").filter({ has: textarea }).first();
  const submit = form.locator("button[type='submit']:visible").last();

  await expect(textarea).toBeVisible({ timeout: 30000 });

  return { disabledHint, submit, textarea };
}

export async function dispatchRemoteRunStarted(page, threadId) {
  const payload = createThreadRunStartedPayload(threadId);
  await page.evaluate((data) => {
    window.__deerFlowTestChannel ??= new BroadcastChannel("deerflow.thread-sync");
    window.localStorage.setItem(data.markerKey, data.markerValue);
    window.localStorage.setItem("deerflow.thread-sync.event", data.eventValue);
    window.__deerFlowTestChannel.postMessage(JSON.parse(data.eventValue));
  }, payload);
}

export async function dispatchRemoteRunFinished(page, threadId) {
  const payload = createThreadRunFinishedPayload(threadId);
  await page.evaluate((data) => {
    window.__deerFlowTestChannel ??= new BroadcastChannel("deerflow.thread-sync");
    window.localStorage.removeItem(data.markerKey);
    window.localStorage.setItem("deerflow.thread-sync.event", data.eventValue);
    window.__deerFlowTestChannel.postMessage(JSON.parse(data.eventValue));
  }, payload);
}
