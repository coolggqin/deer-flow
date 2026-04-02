import assert from "node:assert/strict";
import test from "node:test";

const {
  claimNotificationLease,
  createNotificationDedupeKey,
  NOTIFICATION_LEASE_TTL_MS,
} = await import(new URL("./dedupe.ts", import.meta.url).href);

class MemoryStorage {
  #store = new Map();

  getItem(key) {
    return this.#store.get(key) ?? null;
  }

  removeItem(key) {
    this.#store.delete(key);
  }

  setItem(key, value) {
    this.#store.set(key, value);
  }
}

void test("notification lease allows only the first claimant within ttl", () => {
  const storage = new MemoryStorage();
  const key = createNotificationDedupeKey({
    messageId: "msg-1",
    threadId: "thread-1",
  });

  const first = claimNotificationLease({
    dedupeKey: key,
    now: 1_000,
    storage,
    tabId: "tab-a",
  });
  const second = claimNotificationLease({
    dedupeKey: key,
    now: 1_500,
    storage,
    tabId: "tab-b",
  });

  assert.equal(first, true);
  assert.equal(second, false);
});

void test("notification lease can be reclaimed after ttl expires", () => {
  const storage = new MemoryStorage();
  const key = createNotificationDedupeKey({
    messageId: "msg-1",
    threadId: "thread-1",
  });

  claimNotificationLease({
    dedupeKey: key,
    now: 1_000,
    storage,
    tabId: "tab-a",
  });

  const reclaimed = claimNotificationLease({
    dedupeKey: key,
    now: 1_000 + NOTIFICATION_LEASE_TTL_MS + 1,
    storage,
    tabId: "tab-b",
  });

  assert.equal(reclaimed, true);
});
