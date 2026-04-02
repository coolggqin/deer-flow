import assert from "node:assert/strict";
import test from "node:test";

const {
  CROSS_TAB_TAB_ID_STORAGE_KEY,
  getNotificationLeaseStorageKey,
  getThreadRunMarkerStorageKey,
} = await import(new URL("./cross-tab-protocol.ts", import.meta.url).href);

void test("builds stable cross-tab storage keys", () => {
  assert.equal(
    CROSS_TAB_TAB_ID_STORAGE_KEY,
    "deerflow.thread-sync.tab-id",
  );
  assert.equal(
    getThreadRunMarkerStorageKey("thread-1"),
    "deerflow.thread-sync.run.thread-1",
  );
  assert.equal(
    getNotificationLeaseStorageKey("thread-1:message-1"),
    "deerflow.notification.lease.thread-1:message-1",
  );
});
