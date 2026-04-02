import { THREAD_ACTIVE_RUN_ERROR_CODE } from "./error-codes.ts";

const THREAD_BUSY_MESSAGE =
  "This thread is already running in another tab or request. Wait for it to finish and try again.";

function extractErrorCode(error: unknown): string | null {
  if (typeof error !== "object" || error === null) {
    return null;
  }

  const detail = Reflect.get(error, "detail");
  if (typeof detail === "object" && detail !== null) {
    const code = Reflect.get(detail, "code");
    if (typeof code === "string" && code.trim()) {
      return code;
    }
  }

  const body = Reflect.get(error, "body");
  if (typeof body === "object" && body !== null) {
    const code = Reflect.get(body, "code");
    if (typeof code === "string" && code.trim()) {
      return code;
    }
  }

  return null;
}

function normalizeErrorMessage(error: unknown): string | null {
  if (typeof error === "string" && error.trim()) {
    return error;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "object" && error !== null) {
    const message = Reflect.get(error, "message");
    if (typeof message === "string" && message.trim()) {
      return message;
    }
    const nestedError = Reflect.get(error, "error");
    if (nestedError instanceof Error && nestedError.message.trim()) {
      return nestedError.message;
    }
    if (typeof nestedError === "string" && nestedError.trim()) {
      return nestedError;
    }
  }
  return null;
}

function isActiveRunConflict(message: string) {
  const normalized = message.toLowerCase();
  return (
    normalized.includes("already has an active run") ||
    normalized.includes("already running a task") ||
    normalized.includes("thread busy")
  );
}

export function getStreamErrorMessage(error: unknown): string {
  const code = extractErrorCode(error);
  if (code === THREAD_ACTIVE_RUN_ERROR_CODE) {
    return THREAD_BUSY_MESSAGE;
  }

  const message = normalizeErrorMessage(error);
  if (message && isActiveRunConflict(message)) {
    return THREAD_BUSY_MESSAGE;
  }
  return message ?? "Request failed.";
}
