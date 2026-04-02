import {
  CROSS_TAB_TAB_ID_STORAGE_KEY,
  getNotificationLeaseStorageKey,
} from "../cross-tab-protocol.ts";

export const NOTIFICATION_LEASE_TTL_MS = 30_000;

export interface StorageLike {
  getItem(key: string): string | null;
  removeItem(key: string): void;
  setItem(key: string, value: string): void;
}

interface NotificationLeaseRecord {
  tabId: string;
  timestamp: number;
}

export function createNotificationDedupeKey({
  messageId,
  threadId,
}: {
  messageId: string;
  threadId: string;
}) {
  return `${threadId}:${messageId}`;
}

export function claimNotificationLease({
  dedupeKey,
  now = Date.now(),
  storage,
  tabId,
}: {
  dedupeKey: string;
  now?: number;
  storage: StorageLike;
  tabId: string;
}) {
  const storageKey = getNotificationLeaseStorageKey(dedupeKey);
  const raw = storage.getItem(storageKey);

  if (raw) {
    try {
      const record = JSON.parse(raw) as NotificationLeaseRecord;
      if (
        typeof record.timestamp === "number" &&
        typeof record.tabId === "string" &&
        now - record.timestamp <= NOTIFICATION_LEASE_TTL_MS &&
        record.tabId !== tabId
      ) {
        return false;
      }
    } catch {
      storage.removeItem(storageKey);
    }
  }

  storage.setItem(
    storageKey,
    JSON.stringify({
      tabId,
      timestamp: now,
    } satisfies NotificationLeaseRecord),
  );
  return true;
}

export function claimWindowNotificationLease(dedupeKey: string) {
  if (typeof window === "undefined") {
    return true;
  }

  return claimNotificationLease({
    dedupeKey,
    storage: window.localStorage,
    tabId: getNotificationTabId(),
  });
}

function getNotificationTabId() {
  const existingId = window.sessionStorage.getItem(CROSS_TAB_TAB_ID_STORAGE_KEY);
  if (existingId) {
    return existingId;
  }

  const nextId = window.crypto.randomUUID();
  window.sessionStorage.setItem(CROSS_TAB_TAB_ID_STORAGE_KEY, nextId);
  return nextId;
}
