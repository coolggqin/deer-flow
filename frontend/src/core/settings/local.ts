import type { AgentThreadContext } from "../threads";

export const DEFAULT_LOCAL_SETTINGS: LocalSettings = {
  notification: {
    enabled: true,
  },
  context: {
    model_name: undefined,
    mode: undefined,
    reasoning_effort: undefined,
  },
  layout: {
    sidebar_collapsed: false,
  },
};

export const LOCAL_SETTINGS_KEY = "deerflow.local-settings";

const settingsListeners = new Set<() => void>();
let cachedLocalSettingsJSON: string | null | undefined;
let cachedLocalSettingsSnapshot = DEFAULT_LOCAL_SETTINGS;

export interface LocalSettings {
  notification: {
    enabled: boolean;
  };
  context: Omit<
    AgentThreadContext,
    "thread_id" | "is_plan_mode" | "thinking_enabled" | "subagent_enabled"
  > & {
    mode: "flash" | "thinking" | "pro" | "ultra" | undefined;
    reasoning_effort?: "minimal" | "low" | "medium" | "high";
  };
  layout: {
    sidebar_collapsed: boolean;
  };
}

export function mergeLocalSettings(
  settings: Partial<LocalSettings> | null | undefined,
): LocalSettings {
  return {
    ...DEFAULT_LOCAL_SETTINGS,
    context: {
      ...DEFAULT_LOCAL_SETTINGS.context,
      ...settings?.context,
    },
    layout: {
      ...DEFAULT_LOCAL_SETTINGS.layout,
      ...settings?.layout,
    },
    notification: {
      ...DEFAULT_LOCAL_SETTINGS.notification,
      ...settings?.notification,
    },
  };
}

export function getLocalSettingsSnapshotFromJSON(json: string | null) {
  if (cachedLocalSettingsJSON === json) {
    return cachedLocalSettingsSnapshot;
  }

  cachedLocalSettingsJSON = json;

  if (!json) {
    cachedLocalSettingsSnapshot = DEFAULT_LOCAL_SETTINGS;
    return cachedLocalSettingsSnapshot;
  }

  try {
    const settings = JSON.parse(json) as Partial<LocalSettings>;
    cachedLocalSettingsSnapshot = mergeLocalSettings(settings);
  } catch {
    cachedLocalSettingsSnapshot = DEFAULT_LOCAL_SETTINGS;
  }

  return cachedLocalSettingsSnapshot;
}

export function getLocalSettings(): LocalSettings {
  if (typeof window === "undefined") {
    return DEFAULT_LOCAL_SETTINGS;
  }
  const json = localStorage.getItem(LOCAL_SETTINGS_KEY);
  return getLocalSettingsSnapshotFromJSON(json);
}

export function saveLocalSettings(settings: LocalSettings) {
  const json = JSON.stringify(settings);
  cachedLocalSettingsJSON = json;
  cachedLocalSettingsSnapshot = mergeLocalSettings(settings);
  localStorage.setItem(LOCAL_SETTINGS_KEY, json);
  settingsListeners.forEach((listener) => listener());
}

export function subscribeLocalSettings(listener: () => void) {
  settingsListeners.add(listener);
  return () => {
    settingsListeners.delete(listener);
  };
}
