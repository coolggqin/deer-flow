export function deriveThreadChatState({
  pathname,
  threadIdFromPath,
  createThreadId,
}: {
  pathname: string;
  threadIdFromPath: string;
  createThreadId: () => string;
}) {
  if (threadIdFromPath === "new" || pathname.endsWith("/new")) {
    return {
      threadId: createThreadId(),
      isNewThread: true,
    };
  }

  return {
    threadId: threadIdFromPath,
    isNewThread: false,
  };
}
