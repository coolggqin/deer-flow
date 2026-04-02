import assert from "node:assert/strict";
import test from "node:test";

const {
  clearOwnedThreadRunMarker,
  THREAD_RUN_HEARTBEAT_STALE_AFTER_MS,
  createThreadRunMarker,
  deriveRemoteThreadStreaming,
  getInvalidationQueryKeys,
  isRemoteThreadRunActive,
  getThreadSessionSyncAction,
} = await import(new URL("./cross-tab-events.ts", import.meta.url).href);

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

void test("returns focused query invalidations for upload updates", () => {
  const queryKeys = getInvalidationQueryKeys({
    kind: "thread-sync",
    originTabId: "tab-a",
    reason: "uploads-updated",
    threadId: "thread-1",
    timestamp: 1,
  });

  assert.deepEqual(queryKeys, [
    ["threads", "search"],
    ["thread-state", "thread-1"],
    ["uploads", "list", "thread-1"],
  ]);
});

void test("refreshes an idle visible thread session when another tab finishes a run", () => {
  const action = getThreadSessionSyncAction({
    currentThreadId: "thread-1",
    event: {
      kind: "thread-sync",
      originTabId: "tab-a",
      reason: "run-finished",
      threadId: "thread-1",
      timestamp: 1,
    },
    isStreaming: false,
    visibilityState: "visible",
  });

  assert.equal(action, "refresh");
});

void test("defers same-thread refresh while the current tab is hidden", () => {
  const action = getThreadSessionSyncAction({
    currentThreadId: "thread-1",
    event: {
      kind: "thread-sync",
      originTabId: "tab-a",
      reason: "title-updated",
      threadId: "thread-1",
      timestamp: 1,
    },
    isStreaming: false,
    visibilityState: "hidden",
  });

  assert.equal(action, "pending");
});

void test("signals deletion for the current thread", () => {
  const action = getThreadSessionSyncAction({
    currentThreadId: "thread-1",
    event: {
      kind: "thread-sync",
      originTabId: "tab-a",
      reason: "deleted",
      threadId: "thread-1",
      timestamp: 1,
    },
    isStreaming: false,
    visibilityState: "visible",
  });

  assert.equal(action, "deleted");
});

void test("tracks remote same-thread streaming lifecycle", () => {
  const started = deriveRemoteThreadStreaming({
    currentThreadId: "thread-1",
    event: {
      kind: "thread-sync",
      originTabId: "tab-a",
      reason: "run-started",
      threadId: "thread-1",
      timestamp: 1,
    },
    remoteStreaming: false,
  });

  const finished = deriveRemoteThreadStreaming({
    currentThreadId: "thread-1",
    event: {
      kind: "thread-sync",
      originTabId: "tab-a",
      reason: "run-finished",
      threadId: "thread-1",
      timestamp: 2,
    },
    remoteStreaming: started,
  });

  assert.equal(started, true);
  assert.equal(finished, false);
});

void test("treats only fresh foreign run markers as active remote runs", () => {
  const now = 10_000;
  const foreignMarker = createThreadRunMarker({
    originTabId: "tab-b",
    threadId: "thread-1",
    updatedAt: now,
  });
  const ownMarker = createThreadRunMarker({
    originTabId: "tab-a",
    threadId: "thread-1",
    updatedAt: now,
  });
  const staleMarker = createThreadRunMarker({
    originTabId: "tab-b",
    threadId: "thread-1",
    updatedAt: now - THREAD_RUN_HEARTBEAT_STALE_AFTER_MS - 1,
  });

  assert.equal(
    isRemoteThreadRunActive({
      currentTabId: "tab-a",
      marker: foreignMarker,
      now,
    }),
    true,
  );
  assert.equal(
    isRemoteThreadRunActive({
      currentTabId: "tab-a",
      marker: ownMarker,
      now,
    }),
    false,
  );
  assert.equal(
    isRemoteThreadRunActive({
      currentTabId: "tab-a",
      marker: staleMarker,
      now,
    }),
    false,
  );
});

void test("clearOwnedThreadRunMarker preserves a foreign marker", () => {
  const storage = new MemoryStorage();
  const threadId = "thread-1";
  storage.setItem(
    `deerflow.thread-sync.run.${threadId}`,
    JSON.stringify(
      createThreadRunMarker({
        originTabId: "tab-b",
        threadId,
        updatedAt: 1_000,
      }),
    ),
  );

  clearOwnedThreadRunMarker({
    storage,
    tabId: "tab-a",
    threadId,
  });

  assert.notEqual(storage.getItem(`deerflow.thread-sync.run.${threadId}`), null);
});
