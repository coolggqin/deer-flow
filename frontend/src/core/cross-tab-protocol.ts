export const THREAD_SYNC_CHANNEL_NAME = "deerflow.thread-sync";
export const THREAD_SYNC_EVENT_STORAGE_KEY = "deerflow.thread-sync.event";
export const CROSS_TAB_TAB_ID_STORAGE_KEY = "deerflow.thread-sync.tab-id";
export const THREAD_RUN_MARKER_STORAGE_PREFIX = "deerflow.thread-sync.run.";
export const NOTIFICATION_LEASE_PREFIX = "deerflow.notification.lease.";

export function getThreadRunMarkerStorageKey(threadId: string) {
  return `${THREAD_RUN_MARKER_STORAGE_PREFIX}${threadId}`;
}

export function getNotificationLeaseStorageKey(dedupeKey: string) {
  return `${NOTIFICATION_LEASE_PREFIX}${dedupeKey}`;
}
