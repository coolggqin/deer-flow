import assert from "node:assert/strict";
import test from "node:test";

const { deriveThreadChatState } = await import(
  new URL("./thread-chat-state.ts", import.meta.url).href
);

void test("uses the thread id from the route for existing chats", () => {
  const state = deriveThreadChatState({
    pathname: "/workspace/chats/thread-b",
    threadIdFromPath: "thread-b",
    createThreadId: () => "generated-thread-id",
  });

  assert.deepEqual(state, {
    threadId: "thread-b",
    isNewThread: false,
  });
});

void test("creates a fresh thread id for the new-chat route", () => {
  const state = deriveThreadChatState({
    pathname: "/workspace/chats/new",
    threadIdFromPath: "new",
    createThreadId: () => "generated-thread-id",
  });

  assert.deepEqual(state, {
    threadId: "generated-thread-id",
    isNewThread: true,
  });
});
