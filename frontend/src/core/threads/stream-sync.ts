export function deriveThreadStreamSync({
  previousThreadId,
  nextThreadId,
}: {
  previousThreadId: string | null;
  nextThreadId: string | null;
}) {
  const threadChanged = previousThreadId !== nextThreadId;

  return {
    onStreamThreadId: nextThreadId,
    resetStarted: threadChanged,
    clearOptimisticMessages: threadChanged,
  };
}
