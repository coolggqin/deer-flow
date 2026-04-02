import {
  CROSS_TAB_TAB_ID_STORAGE_KEY,
  getThreadRunMarkerStorageKey,
  THREAD_SYNC_CHANNEL_NAME,
  THREAD_SYNC_EVENT_STORAGE_KEY,
} from "../cross-tab-protocol.ts";

export type ThreadSyncReason =
  | "deleted"
  | "run-started"
  | "run-finished"
  | "title-updated"
  | "uploads-updated";

export interface ThreadSyncEvent {
  kind: "thread-sync";
  originTabId: string;
  reason: ThreadSyncReason;
  threadId: string;
  timestamp: number;
}

export type DeerFlowCrossTabEvent = ThreadSyncEvent;

export type ThreadSessionSyncAction =
  | "deleted"
  | "ignore"
  | "pending"
  | "refresh";

export interface ThreadRunMarker {
  originTabId: string;
  threadId: string;
  updatedAt: number;
}

export const THREAD_RUN_HEARTBEAT_INTERVAL_MS = 1_000;
export const THREAD_RUN_HEARTBEAT_STALE_AFTER_MS = 15_000;

let broadcastChannel: BroadcastChannel | null | undefined;

function isThreadSyncReason(value: unknown): value is ThreadSyncReason {
  return (
    value === "deleted" ||
    value === "run-started" ||
    value === "run-finished" ||
    value === "title-updated" ||
    value === "uploads-updated"
  );
}

export function isDeerFlowCrossTabEvent(
  value: unknown,
): value is DeerFlowCrossTabEvent {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const kind = Reflect.get(value, "kind");
  const originTabId = Reflect.get(value, "originTabId");
  const reason = Reflect.get(value, "reason");
  const threadId = Reflect.get(value, "threadId");
  const timestamp = Reflect.get(value, "timestamp");

  return (
    kind === "thread-sync" &&
    typeof originTabId === "string" &&
    isThreadSyncReason(reason) &&
    typeof threadId === "string" &&
    typeof timestamp === "number"
  );
}

function getBroadcastChannel() {
  if (typeof window === "undefined" || typeof BroadcastChannel === "undefined") {
    return null;
  }

  if (broadcastChannel === undefined) {
    broadcastChannel = new BroadcastChannel(THREAD_SYNC_CHANNEL_NAME);
  }

  return broadcastChannel;
}

export function getCrossTabTabId() {
  if (typeof window === "undefined") {
    return "server";
  }

  const existingId = window.sessionStorage.getItem(CROSS_TAB_TAB_ID_STORAGE_KEY);
  if (existingId) {
    return existingId;
  }

  const nextId = window.crypto.randomUUID();
  window.sessionStorage.setItem(CROSS_TAB_TAB_ID_STORAGE_KEY, nextId);
  return nextId;
}

export function createThreadRunMarker({
  originTabId,
  threadId,
  updatedAt,
}: ThreadRunMarker) {
  return {
    originTabId,
    threadId,
    updatedAt,
  };
}

export function readThreadRunMarker(threadId: string): ThreadRunMarker | null {
  if (typeof window === "undefined") {
    return null;
  }

  const raw = window.localStorage.getItem(getThreadRunMarkerStorageKey(threadId));
  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw) as unknown;
    if (typeof parsed !== "object" || parsed === null) {
      return null;
    }

    const originTabId = Reflect.get(parsed, "originTabId");
    const updatedAt = Reflect.get(parsed, "updatedAt");
    const parsedThreadId = Reflect.get(parsed, "threadId");

    if (
      typeof originTabId !== "string" ||
      typeof updatedAt !== "number" ||
      typeof parsedThreadId !== "string"
    ) {
      return null;
    }

    return createThreadRunMarker({
      originTabId,
      threadId: parsedThreadId,
      updatedAt,
    });
  } catch {
    return null;
  }
}

export function writeThreadRunMarker(threadId: string, updatedAt = Date.now()) {
  if (typeof window === "undefined") {
    return;
  }

  const marker = createThreadRunMarker({
    originTabId: getCrossTabTabId(),
    threadId,
    updatedAt,
  });
  window.localStorage.setItem(
    getThreadRunMarkerStorageKey(threadId),
    JSON.stringify(marker),
  );
}

export function clearThreadRunMarker(threadId: string) {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.removeItem(getThreadRunMarkerStorageKey(threadId));
}

export function clearOwnedThreadRunMarker({
  storage,
  tabId,
  threadId,
}: {
  storage: Pick<Storage, "getItem" | "removeItem">;
  tabId: string;
  threadId: string;
}) {
  const storageKey = getThreadRunMarkerStorageKey(threadId);
  const raw = storage.getItem(storageKey);
  if (!raw) {
    return;
  }

  try {
    const marker = JSON.parse(raw) as ThreadRunMarker;
    if (marker.originTabId === tabId) {
      storage.removeItem(storageKey);
    }
  } catch {
    storage.removeItem(storageKey);
  }
}

export function clearCurrentTabThreadRunMarker(threadId: string) {
  if (typeof window === "undefined") {
    return;
  }

  clearOwnedThreadRunMarker({
    storage: window.localStorage,
    tabId: getCrossTabTabId(),
    threadId,
  });
}

export function isRemoteThreadRunActive({
  currentTabId,
  marker,
  now = Date.now(),
}: {
  currentTabId: string;
  marker: ThreadRunMarker | null;
  now?: number;
}) {
  if (!marker) {
    return false;
  }

  return (
    marker.originTabId !== currentTabId &&
    now - marker.updatedAt <= THREAD_RUN_HEARTBEAT_STALE_AFTER_MS
  );
}

export function publishThreadSyncEvent(
  event: Omit<ThreadSyncEvent, "kind" | "originTabId" | "timestamp">,
) {
  if (typeof window === "undefined") {
    return;
  }

  const payload: ThreadSyncEvent = {
    kind: "thread-sync",
    originTabId: getCrossTabTabId(),
    reason: event.reason,
    threadId: event.threadId,
    timestamp: Date.now(),
  };

  const channel = getBroadcastChannel();
  if (channel) {
    channel.postMessage(payload);
  }

  window.localStorage.setItem(
    THREAD_SYNC_EVENT_STORAGE_KEY,
    JSON.stringify(payload),
  );
}

export function subscribeToThreadSyncEvents(
  listener: (event: ThreadSyncEvent) => void,
) {
  if (typeof window === "undefined") {
    return () => undefined;
  }

  const currentTabId = getCrossTabTabId();
  const seenEvents = new Set<string>();
  const markSeen = (event: ThreadSyncEvent) => {
    const key = `${event.originTabId}:${event.threadId}:${event.reason}:${event.timestamp}`;
    if (seenEvents.has(key)) {
      return false;
    }
    seenEvents.add(key);
    if (seenEvents.size > 50) {
      const [first] = seenEvents;
      if (first) {
        seenEvents.delete(first);
      }
    }
    return true;
  };
  const handleEvent = (event: ThreadSyncEvent) => {
    if (event.originTabId !== currentTabId && markSeen(event)) {
      listener(event);
    }
  };

  const cleanups: Array<() => void> = [];

  const channel = getBroadcastChannel();
  if (channel) {
    const handleMessage = (message: MessageEvent<unknown>) => {
      if (isDeerFlowCrossTabEvent(message.data)) {
        handleEvent(message.data);
      }
    };

    channel.addEventListener("message", handleMessage);
    cleanups.push(() => {
      channel.removeEventListener("message", handleMessage);
    });
  }

  const handleStorage = (event: StorageEvent) => {
    if (event.key !== THREAD_SYNC_EVENT_STORAGE_KEY || !event.newValue) {
      return;
    }

    try {
      const payload = JSON.parse(event.newValue) as unknown;
      if (isDeerFlowCrossTabEvent(payload)) {
        handleEvent(payload);
      }
    } catch {}
  };

  window.addEventListener("storage", handleStorage);
  cleanups.push(() => {
    window.removeEventListener("storage", handleStorage);
  });

  return () => {
    for (const cleanup of cleanups) {
      cleanup();
    }
  };
}

export function getInvalidationQueryKeys(event: ThreadSyncEvent) {
  const keys: Array<readonly string[]> = [
    ["threads", "search"],
    ["thread-state", event.threadId],
  ];

  if (event.reason === "uploads-updated") {
    keys.push(["uploads", "list", event.threadId]);
  }

  return keys;
}

export function getThreadSessionSyncAction({
  currentThreadId,
  event,
  isStreaming,
  visibilityState,
}: {
  currentThreadId: string;
  event: ThreadSyncEvent;
  isStreaming: boolean;
  visibilityState: DocumentVisibilityState;
}): ThreadSessionSyncAction {
  if (event.threadId !== currentThreadId) {
    return "ignore";
  }

  if (event.reason === "deleted") {
    return "deleted";
  }

  if (event.reason === "run-started") {
    return "ignore";
  }

  if (isStreaming || visibilityState !== "visible") {
    return "pending";
  }

  return "refresh";
}

export function deriveRemoteThreadStreaming({
  currentThreadId,
  event,
  remoteStreaming,
}: {
  currentThreadId: string;
  event: ThreadSyncEvent;
  remoteStreaming: boolean;
}) {
  if (event.threadId !== currentThreadId) {
    return remoteStreaming;
  }

  if (event.reason === "run-started") {
    return true;
  }

  if (event.reason === "deleted" || event.reason === "run-finished") {
    return false;
  }

  return remoteStreaming;
}
