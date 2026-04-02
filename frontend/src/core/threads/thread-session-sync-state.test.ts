import assert from "node:assert/strict";
import test from "node:test";

const {
  createInitialThreadSessionSyncState,
  deriveThreadSessionSyncEventState,
  shouldFlushPendingRefresh,
} = await import(new URL("./thread-session-sync-state.ts", import.meta.url).href);

void test("creates unlocked initial state when sync is disabled", () => {
  const state = createInitialThreadSessionSyncState({
    enabled: false,
    remoteStreaming: true,
  });

  assert.deepEqual(state, {
    isReady: true,
    pendingRefresh: false,
    remoteStreaming: false,
    sessionKey: 0,
  });
});

void test("marks pending refresh when visible thread receives a deferred update", () => {
  const state = deriveThreadSessionSyncEventState({
    action: "pending",
    state: {
      isReady: true,
      pendingRefresh: false,
      remoteStreaming: false,
      sessionKey: 0,
    },
    remoteStreaming: true,
  });

  assert.deepEqual(state, {
    isReady: true,
    pendingRefresh: true,
    remoteStreaming: true,
    sessionKey: 0,
  });
});

void test("increments session key when a refresh is applied", () => {
  const state = deriveThreadSessionSyncEventState({
    action: "refresh",
    state: {
      isReady: true,
      pendingRefresh: false,
      remoteStreaming: false,
      sessionKey: 2,
    },
    remoteStreaming: false,
  });

  assert.deepEqual(state, {
    isReady: true,
    pendingRefresh: false,
    remoteStreaming: false,
    sessionKey: 3,
  });
});

void test("flushes only when pending work is visible and idle", () => {
  assert.equal(
    shouldFlushPendingRefresh({
      enabled: true,
      isStreaming: false,
      pendingRefresh: true,
      visibilityState: "visible",
    }),
    true,
  );
  assert.equal(
    shouldFlushPendingRefresh({
      enabled: true,
      isStreaming: true,
      pendingRefresh: true,
      visibilityState: "visible",
    }),
    false,
  );
});
