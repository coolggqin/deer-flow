import assert from "node:assert/strict";
import test from "node:test";

const {
  DEFAULT_LOCAL_SETTINGS,
  getLocalSettingsSnapshotFromJSON,
  mergeLocalSettings,
} = await import(
  new URL("./local.ts", import.meta.url).href
);

void test("mergeLocalSettings overlays partial values onto defaults", () => {
  const merged = mergeLocalSettings({
    context: { mode: "ultra" },
    layout: { sidebar_collapsed: true },
  });

  assert.deepEqual(merged, {
    ...DEFAULT_LOCAL_SETTINGS,
    context: {
      ...DEFAULT_LOCAL_SETTINGS.context,
      mode: "ultra",
    },
    layout: {
      ...DEFAULT_LOCAL_SETTINGS.layout,
      sidebar_collapsed: true,
    },
  });
});

void test("mergeLocalSettings ignores missing sections", () => {
  const merged = mergeLocalSettings(undefined);

  assert.deepEqual(merged, DEFAULT_LOCAL_SETTINGS);
});

void test("getLocalSettingsSnapshotFromJSON caches identical snapshots", () => {
  const json = JSON.stringify({
    context: { mode: "pro" },
    layout: { sidebar_collapsed: true },
  });

  const first = getLocalSettingsSnapshotFromJSON(json);
  const second = getLocalSettingsSnapshotFromJSON(json);

  assert.equal(first, second);
});
