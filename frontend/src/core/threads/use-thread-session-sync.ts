"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import {
  getThreadRunMarkerStorageKey,
} from "../cross-tab-protocol.ts";

import {
  deriveRemoteThreadStreaming,
  getCrossTabTabId,
  getThreadSessionSyncAction,
  isRemoteThreadRunActive,
  readThreadRunMarker,
  THREAD_RUN_HEARTBEAT_INTERVAL_MS,
  subscribeToThreadSyncEvents,
} from "./cross-tab-events";
import {
  createInitialThreadSessionSyncState,
  deriveThreadSessionSyncEventState,
  shouldFlushPendingRefresh,
} from "./thread-session-sync-state.ts";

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
  const [state, setState] = useState(() =>
    createInitialThreadSessionSyncState({
      enabled,
      remoteStreaming:
        enabled && typeof window !== "undefined"
          ? isRemoteThreadRunActive({
              currentTabId: getCrossTabTabId(),
              marker: readThreadRunMarker(threadId),
            })
          : false,
    }),
  );
  const onDeletedRef = useRef(onDeleted);
  const currentTabIdRef = useRef<string | null>(null);
  const stateRef = useRef(state);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => {
    onDeletedRef.current = onDeleted;
  }, [onDeleted]);

  const syncRemoteStreaming = useCallback(() => {
    const currentTabId = currentTabIdRef.current ?? getCrossTabTabId();
    currentTabIdRef.current = currentTabId;
    const remoteStreaming = isRemoteThreadRunActive({
      currentTabId,
      marker: readThreadRunMarker(threadId),
    });
    setState((current) => {
      const next =
        current.remoteStreaming === remoteStreaming
          ? current
          : { ...current, remoteStreaming };
      stateRef.current = next;
      return next;
    });
  }, [threadId]);

  const flushPendingRefresh = useCallback(() => {
    if (
      typeof document === "undefined" ||
      !shouldFlushPendingRefresh({
        enabled,
        isStreaming,
        pendingRefresh: stateRef.current.pendingRefresh,
        visibilityState: document.visibilityState,
      })
    ) {
      return;
    }

    setState((current) => ({
      ...current,
      pendingRefresh: false,
      sessionKey: current.sessionKey + 1,
    }));
  }, [enabled, isStreaming]);

  useEffect(() => {
    if (!enabled) {
      setState((current) => ({
        ...current,
        isReady: true,
        pendingRefresh: false,
        remoteStreaming: false,
      }));
      return;
    }

    return subscribeToThreadSyncEvents((event) => {
      const remoteStreaming = deriveRemoteThreadStreaming({
        currentThreadId: threadId,
        event,
        remoteStreaming: stateRef.current.remoteStreaming,
      });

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

      setState((current) =>
        deriveThreadSessionSyncEventState({
          action,
          state: current,
          remoteStreaming,
        }),
      );
    });
  }, [enabled, isStreaming, threadId]);

  useLayoutEffect(() => {
    if (!enabled) {
      setState((current) => ({ ...current, isReady: true }));
      return;
    }

    currentTabIdRef.current = getCrossTabTabId();
    syncRemoteStreaming();
    setState((current) => ({ ...current, isReady: true }));

    const handleMarkerStorage = (event: StorageEvent) => {
      if (event.key !== getThreadRunMarkerStorageKey(threadId)) {
        return;
      }

      syncRemoteStreaming();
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
  }, [enabled, flushPendingRefresh, syncRemoteStreaming, threadId]);

  useEffect(() => {
    flushPendingRefresh();
  }, [flushPendingRefresh]);

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const interval = window.setInterval(() => {
      syncRemoteStreaming();
    }, THREAD_RUN_HEARTBEAT_INTERVAL_MS);

    return () => {
      window.clearInterval(interval);
    };
  }, [enabled, syncRemoteStreaming]);

  return {
    isReady: state.isReady,
    remoteStreaming: state.remoteStreaming,
    sessionKey: state.sessionKey,
  };
}
