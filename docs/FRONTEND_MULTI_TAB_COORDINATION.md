# Frontend Multi-Tab Coordination

This document describes the frontend-side coordination rules that keep DeerFlow stable across multiple browser tabs and windows.

## Scope

The current design covers these production behaviors:

- Same-thread tabs must not submit concurrently.
- Different-thread tabs must remain independent.
- A tab opened after another tab already started the same thread must inherit the lock immediately.
- Completion notifications for the same thread/message pair must only fire once across tabs.
- Locked inputs must show a human-readable reason instead of silently looking broken.

## Source of Truth

Cross-tab protocol constants are defined in:

- `frontend/src/core/cross-tab-protocol.ts`

This file owns:

- Broadcast channel name
- Storage keys for thread events
- Storage keys for per-thread run markers
- Storage keys for notification leases

Do not duplicate these strings in runtime code or tests.

## Runtime Layers

### 1. Event channel

`frontend/src/core/threads/cross-tab-events.ts` owns transient cross-tab thread events:

- `run-started`
- `run-finished`
- `title-updated`
- `uploads-updated`
- `deleted`

It publishes through:

- `BroadcastChannel` for immediate same-origin delivery
- `localStorage` event writes as a persistent fallback path

### 2. Durable run marker

The same module also owns a durable per-thread run marker in `localStorage`.

Purpose:

- Recover lock state when a tab opens late
- Recover if an immediate event is missed
- Recover after a tab refresh/reopen

Important invariant:

- A tab may only clear the run marker it owns
- Idle tabs must never delete another tab's marker

### 3. Session sync hook

`frontend/src/core/threads/use-thread-session-sync.ts` converts protocol events and markers into page-facing state:

- `remoteStreaming`
- `sessionKey`
- `isReady`

The hook is intentionally split into:

- Pure state transitions in `thread-session-sync-state.ts`
- Browser wiring in `use-thread-session-sync.ts`

If behavior changes, update the pure tests first.

### 4. UI lock boundary

`frontend/src/components/ai-elements/prompt-input.tsx` is the hard interaction boundary.

The prompt area is locked with:

- `fieldset disabled`
- `inert`
- `aria-disabled`

This is deliberate. Do not replace it with per-control disabling unless you can prove parity in browser automation.

### 5. Notification dedupe

`frontend/src/core/notification/dedupe.ts` uses a short-lived lease in `localStorage`.

Deduplication key:

- `threadId + messageId`

This ensures one completion event becomes one browser notification across tabs.

### 6. Structured conflict handling

Frontend thread submission also relies on a backend error contract for same-thread concurrency conflicts.

Current contract:

- HTTP status: `409`
- Response detail code: `thread_active_run`
- Backend source of truth: `backend/app/gateway/error_codes.py`

Frontend mapping:

- `frontend/src/core/threads/errors.ts`
- Frontend error code constant: `frontend/src/core/threads/error-codes.ts`

Do not regress this back to message-only matching. If the backend changes the conflict payload, update the frontend error mapper and its tests in the same change.

## Tests

Pure tests:

- `frontend/src/core/cross-tab-protocol.test.ts`
- `frontend/src/core/notification/dedupe.test.ts`
- `frontend/src/core/threads/errors.test.ts`
- `frontend/src/core/threads/cross-tab-events.test.ts`
- `frontend/src/core/threads/thread-session-sync-state.test.ts`

Backend contract test:

- `backend/tests/test_gateway_services.py`

Browser smokes:

- `frontend/playwright-smoke/multi-tab-thread-sync.spec.js`
- `frontend/playwright-smoke/multi-tab-thread-isolation.spec.js`
- `frontend/playwright-smoke/multi-tab-five-thread-matrix.spec.js`
- `frontend/playwright-smoke/multi-tab-thread-reopen.spec.js`
- `frontend/playwright-smoke/multi-tab-notification-dedupe.spec.js`

Shared Playwright helpers:

- `frontend/playwright-smoke/multi-tab-helpers.js`

## Change Rules

When modifying multi-tab behavior:

1. Change protocol constants in one place only.
2. Prefer pure function changes before hook rewrites.
3. Keep same-thread locking and different-thread isolation both tested.
4. Preserve the `thread_active_run` structured backend conflict contract.
5. Re-run the Playwright multi-tab suite after any protocol or lock-boundary change.
6. Treat reopen/reload behavior as a first-class requirement, not an edge case.

## Anti-Patterns

Avoid these regressions:

- Duplicating storage key strings in multiple files
- Clearing run markers without ownership checks
- Depending only on `BroadcastChannel` without durable marker recovery
- Locking textarea but not submit controls
- Reverting structured conflict codes back to free-form text only
- Adding new multi-tab behavior without browser smoke coverage
