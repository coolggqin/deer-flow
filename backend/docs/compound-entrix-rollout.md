# DeerFlow Compound + Entrix Rollout

## Scope

This rollout documents the minimal-coupling integration path for:

- compound lifecycle scaffolding
- project knowledge storage
- Entrix sidecar governance
- lightweight runtime context injection

## Current State

The backend now includes:

- compound routing and lifecycle primitives
- a file-backed project knowledge store under `.deer-flow/project-knowledge/`
- an Entrix CLI adapter and artifact mapper
- a lightweight `CompoundContextMiddleware` that derives `compound_mode`, retrieves knowledge refs, and injects recommended checks before model calls

## What Is Not Wired Yet

- automatic Entrix execution during live runs
- automatic compound promotion at the end of runs
- full review/verify/compound state transitions in the lead-agent graph

## Rollout Guidance

1. Keep `compound.enabled: false` by default for general users until runtime wiring proves stable.
2. Enable compound mode only for controlled threads or environments that can provide metadata such as changed paths, labels, diff size, and base ref.
3. Keep Entrix execution opt-in until Task 5/6 level runtime integration includes clear failure handling.

## Rollback

To roll back the current slice:

1. Set `compound.enabled: false` in `config.yaml`
2. Stop providing compound-related metadata in Gateway run requests
3. Leave `.deer-flow/project-knowledge/` on disk as read-only historical data

## Upgrade Boundaries

- DeerFlow runtime upgrades should preserve DeerFlow-owned artifact/state schemas
- compound profile assets can change independently under `packages/harness/deerflow/compound/`
- Entrix can upgrade independently so long as the CLI adapter contract remains compatible
