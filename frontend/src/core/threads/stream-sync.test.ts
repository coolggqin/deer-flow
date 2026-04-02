import assert from "node:assert/strict";
import test from "node:test";

const { deriveThreadStreamSync } = await import(
  new URL("./stream-sync.ts", import.meta.url).href
);

void test("resets stream-local state when switching between existing threads", () => {
  const state = deriveThreadStreamSync({
    previousThreadId: "thread-a",
    nextThreadId: "thread-b",
  });

  assert.deepEqual(state, {
    onStreamThreadId: "thread-b",
    resetStarted: true,
    clearOptimisticMessages: true,
  });
});

void test("keeps the active stream binding when the thread id is unchanged", () => {
  const state = deriveThreadStreamSync({
    previousThreadId: "thread-a",
    nextThreadId: "thread-a",
  });

  assert.deepEqual(state, {
    onStreamThreadId: "thread-a",
    resetStarted: false,
    clearOptimisticMessages: false,
  });
});
