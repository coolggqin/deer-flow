import { useQuery } from "@tanstack/react-query";

import { getBackendBaseURL } from "../config";

import type { AgentThreadState } from "./types";

type ThreadResponse = {
  values?: Partial<AgentThreadState>;
};

async function fetchThreadState(
  threadId: string,
): Promise<Partial<AgentThreadState>> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/threads/${encodeURIComponent(threadId)}`,
  );
  if (!response.ok) {
    throw new Error(`Failed to fetch thread state: ${response.status}`);
  }
  const payload = (await response.json()) as ThreadResponse;
  return payload.values ?? {};
}

export function useThreadStateValues(threadId: string) {
  return useQuery({
    queryKey: ["thread-state", threadId],
    queryFn: () => fetchThreadState(threadId),
    staleTime: 5_000,
    retry: false,
    enabled: Boolean(threadId),
  });
}
