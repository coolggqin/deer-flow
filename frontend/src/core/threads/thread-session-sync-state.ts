import type { ThreadSessionSyncAction } from "./cross-tab-events.ts";

export interface ThreadSessionSyncState {
  isReady: boolean;
  pendingRefresh: boolean;
  remoteStreaming: boolean;
  sessionKey: number;
}

export function createInitialThreadSessionSyncState({
  enabled,
  remoteStreaming,
}: {
  enabled: boolean;
  remoteStreaming: boolean;
}): ThreadSessionSyncState {
  return {
    isReady: !enabled,
    pendingRefresh: false,
    remoteStreaming: enabled ? remoteStreaming : false,
    sessionKey: 0,
  };
}

export function deriveThreadSessionSyncEventState({
  action,
  state,
  remoteStreaming,
}: {
  action: ThreadSessionSyncAction;
  state: ThreadSessionSyncState;
  remoteStreaming: boolean;
}): ThreadSessionSyncState {
  if (action === "refresh") {
    return {
      ...state,
      pendingRefresh: false,
      remoteStreaming,
      sessionKey: state.sessionKey + 1,
    };
  }

  if (action === "pending") {
    return {
      ...state,
      pendingRefresh: true,
      remoteStreaming,
    };
  }

  return {
    ...state,
    remoteStreaming,
  };
}

export function shouldFlushPendingRefresh({
  enabled,
  isStreaming,
  pendingRefresh,
  visibilityState,
}: {
  enabled: boolean;
  isStreaming: boolean;
  pendingRefresh: boolean;
  visibilityState: DocumentVisibilityState;
}) {
  return (
    enabled &&
    !isStreaming &&
    pendingRefresh &&
    visibilityState === "visible"
  );
}
