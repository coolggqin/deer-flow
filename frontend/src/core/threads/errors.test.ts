import assert from "node:assert/strict";
import test from "node:test";

const { getStreamErrorMessage } = await import(
  new URL("./errors.ts", import.meta.url).href
);
const { THREAD_ACTIVE_RUN_ERROR_CODE } = await import(
  new URL("./error-codes.ts", import.meta.url).href
);

void test("maps active-run conflicts to a user-facing busy message", () => {
  const message = getStreamErrorMessage({
    message: "Thread 123 already has an active run",
  });

  assert.equal(
    message,
    "This thread is already running in another tab or request. Wait for it to finish and try again.",
  );
});

void test("maps structured active-run conflicts to a user-facing busy message", () => {
  const message = getStreamErrorMessage({
    detail: {
      code: THREAD_ACTIVE_RUN_ERROR_CODE,
      message: "Thread thread-1 already has an active run",
    },
  });

  assert.equal(
    message,
    "This thread is already running in another tab or request. Wait for it to finish and try again.",
  );
});

void test("preserves generic error messages", () => {
  const message = getStreamErrorMessage(new Error("Request failed."));
  assert.equal(message, "Request failed.");
});
