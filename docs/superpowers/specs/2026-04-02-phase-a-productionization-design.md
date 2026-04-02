# Phase A Single-Node Productionization Design

Date: 2026-04-02
Repo: `/mnt/project/active/deer-flow`
Branch: `compound-entrix-minimal-integration`

## Goal

Deliver a single-node production-grade DeerFlow baseline that:

- keeps `DeerFlow`, `Compound`, `Entrix`, and future `OpenViking` integrations independently upgradeable
- fixes current provider-contract failures in auxiliary model calls
- replaces in-memory thread persistence with durable SQLite-backed persistence
- formalizes memory and context seams so future SkyMatrix fusion can happen through adapters instead of runtime rewrites

## Current State

- DeerFlow is the runtime owner for agent orchestration, Gateway, and frontend.
- `Compound` runtime wiring exists, but production enablement is still partial and configuration is not yet formalized in the active config.
- `Entrix` governance is integrated as middleware and already emits per-thread governance artifacts.
- Memory is enabled in config, but runtime updates fail under the current relay/provider because auxiliary calls still assume direct `invoke()` compatibility.
- Gateway/store persistence currently falls back to in-memory when no `checkpointer` section is configured, so thread state is lost on restart.

## Selected Approach

Use a Python-first productionization path with hard adapter seams.

This means:

- DeerFlow remains the runtime owner in Phase A.
- SQLite becomes the production persistence spine for `checkpointer` and `store`.
- DeerFlow memory stays on the existing schema, but storage and invocation paths are formalized behind explicit contracts.
- `Compound` and `Entrix` remain sidecar-style runtime modules, not storage owners.
- SkyMatrix and OpenViking are future adapter targets, not Phase A runtime dependencies.

This is preferred over an immediate Rust sidecar or direct SkyMatrix migration because it minimizes blast radius while preserving future integration paths.

## Architecture Boundaries

### Runtime Ownership

- `DeerFlow Core` owns:
  - agent graph assembly
  - thread lifecycle
  - Gateway API
  - frontend thread/state contracts
- `Compound` owns:
  - routing policy
  - compact planning context injection
  - project knowledge promotion rules
- `Entrix` owns:
  - governance execution
  - governance evidence and artifact payloads
- `Memory` owns:
  - user/context extraction
  - repository persistence
  - prompt injection

### Explicit Seams

Phase A formalizes the following seams:

- `ModelInvocationService`
  - unified helper for auxiliary LLM calls
  - supports sync, async, and stream-to-text fallback
- `MemoryRepository`
  - load/save/reload/import/clear for the DeerFlow memory schema
- `ContextProvider`
  - project knowledge retrieval abstraction
- `GovernanceRunner`
  - governance execution abstraction for Entrix
- `RuntimeEventPublisher`
  - no-op in Phase A
  - future SkyMatrix bus adapter seam

## Persistence Design

### Checkpointer and Store

Phase A enables a real `checkpointer` section in `config.yaml` and `config.example.yaml`:

```yaml
checkpointer:
  type: sqlite
  connection_string: .deer-flow/checkpoints.db
```

Rules:

- `checkpointer` and `store` must use the same persistence backend.
- startup must fail fast if the configured SQLite backend cannot be opened or initialized.
- the service must no longer silently fall back to in-memory persistence in production configuration.

### Memory Persistence

Phase A keeps DeerFlow memory on the current JSON schema and file-backed default implementation:

- default path remains `memory.json`
- the implementation remains replaceable through `memory.storage_class`
- repository operations become the only write path for memory state

This keeps production rollout simple while preserving a future replacement path for SkyMatrix or OpenViking adapters.

## Compound and Entrix Productization

### Compound

Phase A promotes `Compound` from a minimal integration path into a formal production feature flag.

Configuration defaults:

```yaml
compound:
  enabled: true
  auto_metadata_enabled: true
  default_mode: standard
  auto_governance_min_mode: deep
```

Rules:

- `compound` must fail open to normal DeerFlow behavior on routing/context errors.
- `compound_*` state must be explicitly cleared when metadata is absent.
- explicit `compound_*` request metadata always overrides derived metadata.

### Entrix

Entrix remains middleware-driven and policy-bound.

Rules:

- governance execution only runs when request metadata explicitly or deterministically enables it.
- governance must always emit an artifact, including adapter-error artifacts.
- blocking behavior must depend only on fail-open/fail-closed policy.

## Auxiliary Model Invocation Contract

Phase A introduces a single contract for non-primary LLM calls used by:

- title generation
- suggestions generation
- memory updates

The contract must:

- prefer normal non-stream invocation when supported
- detect or tolerate providers that require streaming
- support stream-to-text collection fallback
- normalize structured content blocks into plain text
- emit structured error classes for:
  - `model_contract.stream_required`
  - `model_contract.invalid_output`
  - `model_contract.provider_error`

Behavior by feature:

- `title`
  - failure must fall back to deterministic local title generation
- `suggestions`
  - failure must degrade to an empty suggestions list
- `memory`
  - failure must not corrupt existing memory
  - failed updates remain skipped and observable through logs/metrics

## Implementation Slices

### Slice 1: Model Invocation Contract

Target files:

- `backend/packages/harness/deerflow/models/factory.py`
- `backend/packages/harness/deerflow/agents/middlewares/title_middleware.py`
- `backend/packages/harness/deerflow/agents/memory/updater.py`
- `backend/app/gateway/routers/suggestions.py`

Deliverables:

- shared auxiliary invocation helper
- stream-to-text fallback
- normalized error taxonomy

### Slice 2: SQLite Persistence Spine

Target files:

- `config.example.yaml`
- `config.yaml`
- `backend/packages/harness/deerflow/agents/checkpointer/async_provider.py`
- `backend/packages/harness/deerflow/runtime/store/async_provider.py`

Deliverables:

- SQLite-backed checkpointer
- matching SQLite-backed store
- production config defaults for single-node persistence

### Slice 3: Memory Repository Formalization

Target files:

- `backend/packages/harness/deerflow/agents/memory/storage.py`
- `backend/packages/harness/deerflow/config/memory_config.py`
- `backend/packages/harness/deerflow/agents/memory/updater.py`

Deliverables:

- repository-only persistence path
- clearer repository contract for future adapters
- no schema break for existing memory payloads

### Slice 4: Compound Productization

Target files:

- `config.example.yaml`
- `config.yaml`
- `backend/packages/harness/deerflow/agents/lead_agent/agent.py`
- `backend/packages/harness/deerflow/agents/middlewares/compound_context_middleware.py`
- `backend/packages/harness/deerflow/agents/middlewares/compound_governance_middleware.py`

Deliverables:

- formal production enablement path
- deterministic state clearing
- explicit config-driven runtime behavior

### Slice 5: Production Verification Baseline

Target areas:

- backend unit tests
- backend runtime integration tests
- provider smoke validation
- persistence restart smoke
- compound governance smoke

Deliverables:

- verification commands for local promotion
- a restart-safe persistence check
- a provider-compatibility smoke against the active relay

## Error Handling

Phase A defines four error classes:

### Model Contract Errors

- examples: stream-required, invalid auxiliary output, provider mismatch
- handling:
  - degrade for `title` and `suggestions`
  - skip and log for `memory`
  - do not block the main chat path unless the main model itself fails

### Persistence Errors

- examples: SQLite open/setup failure, locked database, schema setup failure
- handling:
  - fail fast on service startup for `checkpointer/store`
  - isolate memory write failures from the main chat path

### Compound Context Errors

- examples: metadata normalization failure, routing failure, retrieval failure
- handling:
  - fail open to normal DeerFlow operation
  - clear `compound_*` state to avoid stale context bleed

### Entrix Governance Errors

- examples: missing CLI, adapter failure, malformed output
- handling:
  - always emit governance artifacts
  - obey configured `fail_open` or `fail_closed` policy

## Rollback Strategy

### Config Rollback

- `compound.enabled`
- `memory.enabled`
- `checkpointer.type`

These settings must allow operators to return the system to a conservative mode without code changes.

### Implementation Rollback

- default memory implementation remains file-backed
- DeerFlow runtime remains the only runtime owner
- Compound can still be fully disabled

### Data Rollback

- SQLite state lives in dedicated checkpoint/store files
- memory remains an independent JSON file
- governance artifacts remain per-thread JSON files

This keeps rollback granular and avoids cross-component state entanglement.

## Verification Matrix

Phase A is only considered production-grade when all of the following pass:

1. Multi-turn chat persists across restart
2. Title generation succeeds or deterministically degrades
3. Suggestions succeed or deterministically degrade
4. Memory update completes successfully under the active provider
5. Memory injection reflects freshly stored memory on a later turn
6. Compound-disabled behavior matches normal DeerFlow behavior
7. Compound-enabled governance paths behave correctly for off, fail-open, and fail-closed cases
8. Thread search/state survives service restart with SQLite enabled

## Out of Scope

Phase A does not:

- integrate OpenViking as a runtime dependency
- migrate DeerFlow persistence into SkyMatrix stores
- add a Rust sidecar to the critical path
- replace DeerFlow memory schema with a vector or graph-native schema

## Future Integration Path

After Phase A:

- `ContextProvider` can be mapped to OpenViking
- `MemoryRepository` can be mapped to SkyMatrix memory adapters
- `RuntimeEventPublisher` can be mapped to SkyMatrix `aeron+arrow+sbe`
- DeerFlow can remain the runtime owner while progressively externalizing storage and context services

This preserves independent upgradeability for DeerFlow, Compound, Entrix, and future OpenViking integration.
