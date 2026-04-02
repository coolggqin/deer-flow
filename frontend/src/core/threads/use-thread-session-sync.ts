"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  deriveRemoteThreadStreaming,
  getCrossTabTabId,
  getThreadSessionSyncAction,
  getThreadRunMarkerStorageKey,
  isRemoteThreadRunActive,
  readThreadRunMarker,
  THREAD_RUN_HEARTBEAT_INTERVAL_MS,
  subscribeToThreadSyncEvents,
} from "./cross-tab-events";

export function useThreadSessionSync({
  enabled,
  isStreaming,
  onDeleted,
  threadId,
}: {
  enabled: boolean;
  isStreaming: boolean;
  onDeleted?: () => void;
  threadId: string;
}) {
  const [sessionKey, setSessionKey] = useState(0);
  const [remoteStreaming, setRemoteStreaming] = useState(false);
  const pendingRefreshRef = useRef(false);
  const onDeletedRef = useRef(onDeleted);
  const currentTabIdRef = useRef<string | null>(null);

  useEffect(() => {
    onDeletedRef.current = onDeleted;
  }, [onDeleted]);

  useEffect(() => {
    if (!enabled) {
      currentTabIdRef.current = null;
      return;
    }

    currentTabIdRef.current = getCrossTabTabId();
    setRemoteStreaming(
      isRemoteThreadRunActive({
        currentTabId: currentTabIdRef.current,
        marker: readThreadRunMarker(threadId),
      }),
    );
  }, [enabled, threadId]);

  const flushPendingRefresh = useCallback(() => {
    if (
      !enabled ||
      isStreaming ||
      typeof document === "undefined" ||
      document.visibilityState !== "visible" ||
      !pendingRefreshRef.current
    ) {
      return;
    }

    pendingRefreshRef.current = false;
    setSessionKey((value) => value + 1);
  }, [enabled, isStreaming]);

  useEffect(() => {
    if (!enabled) {
      pendingRefreshRef.current = false;
      setRemoteStreaming(false);
      return;
    }

    return subscribeToThreadSyncEvents((event) => {
      setRemoteStreaming((current) =>
        deriveRemoteThreadStreaming({
          currentThreadId: threadId,
          event,
          remoteStreaming: current,
        }),
      );

      const action = getThreadSessionSyncAction({
        currentThreadId: threadId,
        event,
        isStreaming,
        visibilityState: document.visibilityState,
      });

      if (action === "deleted") {
        onDeletedRef.current?.();
        return;
      }

      if (action === "refresh") {
        setSessionKey((value) => value + 1);
        return;
      }

      if (action === "pending") {
        pendingRefreshRef.current = true;
      }
    });
  }, [enabled, isStreaming, threadId]);

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const handleMarkerStorage = (event: StorageEvent) => {
      if (event.key !== getThreadRunMarkerStorageKey(threadId)) {
        return;
      }

      const currentTabId = currentTabIdRef.current ?? getCrossTabTabId();
      setRemoteStreaming(
        isRemoteThreadRunActive({
          currentTabId,
          marker: readThreadRunMarker(threadId),
        }),
      );
    };

    window.addEventListener("storage", handleMarkerStorage);

    const handleVisibility = () => {
      flushPendingRefresh();
    };

    window.addEventListener("focus", handleVisibility);
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.removeEventListener("storage", handleMarkerStorage);
      window.removeEventListener("focus", handleVisibility);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [enabled, flushPendingRefresh, threadId]);

  useEffect(() => {
    flushPendingRefresh();
  }, [flushPendingRefresh]);

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const interval = window.setInterval(() => {
      const currentTabId = currentTabIdRef.current ?? getCrossTabTabId();
      setRemoteStreaming(
        isRemoteThreadRunActive({
          currentTabId,
          marker: readThreadRunMarker(threadId),
        }),
      );
    }, THREAD_RUN_HEARTBEAT_INTERVAL_MS);

    return () => {
      window.clearInterval(interval);
    };
  }, [enabled, threadId]);

  return { remoteStreaming, sessionKey };
}
