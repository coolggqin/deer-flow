"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import {
  getInvalidationQueryKeys,
  subscribeToThreadSyncEvents,
} from "./cross-tab-events";

export function CrossTabQuerySync() {
  const queryClient = useQueryClient();

  useEffect(() => {
    return subscribeToThreadSyncEvents((event) => {
      for (const queryKey of getInvalidationQueryKeys(event)) {
        void queryClient.invalidateQueries({ queryKey });
      }
    });
  }, [queryClient]);

  return null;
}
