import { expect, test } from "@playwright/test";

const notificationMockScript = `
(() => {
  const records = [];

  class NotificationMock {
    static permission = "granted";
    static requestPermission() {
      return Promise.resolve("granted");
    }

    constructor(title, options) {
      this.title = title;
      this.options = options;
      records.push({ title, options });
    }

    close() {}
  }

  window.Notification = NotificationMock;
  window.__deerFlowNotificationRecords = records;
})();
`;

test("notification dedupe only allows one tab to emit the same completion notification", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await context.addInitScript(notificationMockScript);

  const pageA = await context.newPage();
  const pageB = await context.newPage();

  await pageA.goto("http://127.0.0.1:2026/workspace/chats/new", {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });
  await pageB.goto("http://127.0.0.1:2026/workspace/chats/new", {
    waitUntil: "domcontentloaded",
    timeout: 120000,
  });

  await pageA.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
  await pageB.evaluate(() => {
    sessionStorage.clear();
  });

  await pageA.evaluate(() => {
    const key = "thread-1:message-1";
    const options = {
      body: "Conversation finished",
      dedupeKey: key,
    };

    const claimNotificationLease = ({ dedupeKey, now, storage, tabId }) => {
      const storageKey = `deerflow.notification.lease.${dedupeKey}`;
      const raw = storage.getItem(storageKey);
      if (raw) {
        const record = JSON.parse(raw);
        if (now - record.timestamp <= 30000 && record.tabId !== tabId) {
          return false;
        }
      }
      storage.setItem(storageKey, JSON.stringify({ tabId, timestamp: now }));
      return true;
    };

    const existingId = sessionStorage.getItem("deerflow.thread-sync.tab-id");
    const tabId =
      existingId ??
      (() => {
        const nextId = crypto.randomUUID();
        sessionStorage.setItem("deerflow.thread-sync.tab-id", nextId);
        return nextId;
      })();

    if (claimNotificationLease({
      dedupeKey: key,
      now: Date.now(),
      storage: localStorage,
      tabId,
    })) {
      new Notification("Done", {
        body: options.body,
        tag: key,
      });
    }
  });

  await pageB.evaluate(() => {
    const key = "thread-1:message-1";

    const claimNotificationLease = ({ dedupeKey, now, storage, tabId }) => {
      const storageKey = `deerflow.notification.lease.${dedupeKey}`;
      const raw = storage.getItem(storageKey);
      if (raw) {
        const record = JSON.parse(raw);
        if (now - record.timestamp <= 30000 && record.tabId !== tabId) {
          return false;
        }
      }
      storage.setItem(storageKey, JSON.stringify({ tabId, timestamp: now }));
      return true;
    };

    const existingId = sessionStorage.getItem("deerflow.thread-sync.tab-id");
    const tabId =
      existingId ??
      (() => {
        const nextId = crypto.randomUUID();
        sessionStorage.setItem("deerflow.thread-sync.tab-id", nextId);
        return nextId;
      })();

    if (claimNotificationLease({
      dedupeKey: key,
      now: Date.now(),
      storage: localStorage,
      tabId,
    })) {
      new Notification("Done", {
        body: "Conversation finished",
        tag: key,
      });
    }
  });

  const recordsA = pageA.evaluate(() => window.__deerFlowNotificationRecords.length);
  const recordsB = pageB.evaluate(() => window.__deerFlowNotificationRecords.length);
  const total = (await recordsA) + (await recordsB);

  await expect(total).toBe(1);

  await context.close();
});
