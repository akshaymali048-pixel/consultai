# Checkpoint Recovery Analysis (Sprint 3.8)

**Symptom:** `checkpoint_recovery_ok: false` in OpenAI validation gate despite successful discovery runs.  
**Components:** `get_checkpointer()`, `ConsultationExecutionEngine`, `run_openai_validation_gate._checkpoint_ok()`.

---

## Expected recovery behavior

1. Each consultation run uses LangGraph `thread_id = str(run_id)` (`execution_engine.py`).
2. After `ConsultationExecutionEngine.execute()` completes, the compiled discovery graph checkpoint should retain `ConsultationState` including at least `planner_output` and/or `ba_output`.
3. Gate check `_checkpoint_ok(run_id)` should:
   - Recompile the discovery graph with the **same** checkpointer instance used during execution.
   - Call `graph.get_state({"configurable": {"thread_id": run_id}})`.
   - Return **true** when `state.values` is non-empty and contains planner or BA output.

This mirrors `tests/test_discovery_pipeline.py::test_discovery_checkpoint_thread_persists`, which passes in CI.

---

## Actual behavior (before fix)

| Step | Result |
|------|--------|
| Run 3 pilot scenarios | ✅ Completed; artifacts and DB payloads present |
| `_checkpoint_ok(first_run_id)` | ❌ `state.values` empty or missing outputs |
| Gate decision | `checkpoint_recovery_ok: false` → decision code 3 |

Checkpoint data **was written** during execution but **not visible** during the recovery probe.

---

## Root cause

In `run_openai_validation_gate.py`, `_checkpoint_ok()` called:

```python
get_checkpointer.cache_clear()
```

at the start of the probe.

`get_checkpointer` is `@lru_cache` and returns a **`MemorySaver()`** singleton for dev/SQLite URLs. Clearing the cache **instantiates a new empty MemorySaver**, discarding all in-memory checkpoints from the pilot runs executed seconds earlier in the same process.

**Not a failure of:** LangGraph wiring, `ConsultationState` keys, or execution engine checkpoint config.

**Failure mode:** Gate script self-inflicted state loss during validation.

---

## Fix strategy

| Option | Change | Scope |
|--------|--------|-------|
| **A (applied)** | Remove `cache_clear()` from `_checkpoint_ok()` | `run_openai_validation_gate.py` only |
| B | Probe checkpointer without re-instantiating (reuse singleton) | Same |
| C | Persist checkpoints to Postgres in gate runs | Architecture change — **not used** |

`main()` may still call `get_checkpointer.cache_clear()` **once at startup** to isolate a gate run from prior IDE/tests; it must **not** clear again before reading state.

---

## Verification

After fix:

1. Run pilot gate: `DISCOVERY_GATE_PILOT_ONLY=1 python scripts/run_openai_validation_gate.py`
2. Confirm `summary.checkpoint_recovery_ok: true` in `docs/reports/openai_validation_results.json`
3. Optional manual check:

```python
from uuid import UUID
from app.agents.checkpointing import get_checkpointer
from app.agents.graph.phase2_discovery_graph import build_phase2_discovery_graph
from app.domain.enums import AgentType

run_id = UUID("<completed-run-id>")
config = {"configurable": {"thread_id": str(run_id)}}
checkpointer = get_checkpointer()
handlers = {"ingest": lambda s: {}, "finalize_discovery": lambda s: {}}
for at in (AgentType.PLANNER, AgentType.BUSINESS_ANALYST, AgentType.SYSTEM_ARCHITECT):
    handlers[at.value] = lambda s: {}
graph = build_phase2_discovery_graph(handlers).compile(checkpointer=checkpointer)
state = graph.get_state(config)
assert state.values.get("planner_output") or state.values.get("ba_output")
```

---

## Constraints honored

- No new agents.
- No change to graph topology, queues, SSE, or cost tracking.
- No Postgres checkpointer requirement for local gate runs.

---

## Post-fix note

`_checkpoint_ok()` must return a **boolean**, not `planner_output` dict (`and` short-circuit quirk). Fixed to `bool(state.values) and bool(planner or ba output)`.

---

*Fix applied in Sprint 3.8; see [DISCOVERY_GATE_FINAL_REPORT.md](./DISCOVERY_GATE_FINAL_REPORT.md) for post-fix gate result (`checkpoint_recovery_ok: true`).*
