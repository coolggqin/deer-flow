import { useCallback, useSyncExternalStore } from "react";

import {
  DEFAULT_LOCAL_SETTINGS,
  getLocalSettings,
  saveLocalSettings,
  subscribeLocalSettings,
  type LocalSettings,
  LOCAL_SETTINGS_KEY,
} from "./local";

export function useLocalSettings(): [
  LocalSettings,
  (
    key: keyof LocalSettings,
    value: Partial<LocalSettings[keyof LocalSettings]>,
  ) => void,
] {
  const subscribe = useCallback((onStoreChange: () => void) => {
    const unsubscribeLocal = subscribeLocalSettings(onStoreChange);

    if (typeof window === "undefined") {
      return unsubscribeLocal;
    }

    const handleStorage = (event: StorageEvent) => {
      if (event.key === LOCAL_SETTINGS_KEY) {
        onStoreChange();
      }
    };

    window.addEventListener("storage", handleStorage);
    return () => {
      unsubscribeLocal();
      window.removeEventListener("storage", handleStorage);
    };
  }, []);

  const state = useSyncExternalStore(
    subscribe,
    getLocalSettings,
    () => DEFAULT_LOCAL_SETTINGS,
  );

  const setter = useCallback(
    (
      key: keyof LocalSettings,
      value: Partial<LocalSettings[keyof LocalSettings]>,
    ) => {
      const prev = getLocalSettings();
      const newState = {
        ...prev,
        [key]: {
          ...prev[key],
          ...value,
        },
      };
      saveLocalSettings(newState);
    },
    [],
  );
  return [state, setter];
}
