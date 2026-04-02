"use client";

import { useParams, usePathname, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { uuid } from "@/core/utils/uuid";

import { deriveThreadChatState } from "./thread-chat-state";

export function useThreadChat() {
  const { thread_id: threadIdFromPath } = useParams<{ thread_id: string }>();
  const pathname = usePathname();

  const searchParams = useSearchParams();
  const [initialState] = useState(() =>
    deriveThreadChatState({
      pathname,
      threadIdFromPath,
      createThreadId: uuid,
    }),
  );
  const [threadId, setThreadId] = useState(initialState.threadId);
  const [isNewThread, setIsNewThread] = useState(initialState.isNewThread);

  useEffect(() => {
    const nextState = deriveThreadChatState({
      pathname,
      threadIdFromPath,
      createThreadId: uuid,
    });
    setIsNewThread(nextState.isNewThread);
    setThreadId(nextState.threadId);
  }, [pathname, threadIdFromPath]);
  const isMock = searchParams.get("mock") === "true";
  return { threadId, isNewThread, setIsNewThread, isMock };
}
