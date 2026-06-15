# Plan: Refactor Task Scheduler into Class-Based, Strategy-Driven, Async Design

## Context

The current `CLAUDE.md` contains a flat procedural script: global `users`/`tasks` dicts and a single
`run()` function that loops every task, checks `now`, enforces quota inline, and `print`s actions.
It is not extensible (action behavior is hardcoded), not testable (global state, wall-clock coupling,
`print` instead of logging), and does not scale (full linear scan of all tasks on every tick).

The goal is a clean OOP refactor that keeps the original behavior (per-user quota, time-matched
execution) but adds: a user/quota module, a task data model, an extensible executor with pluggable
action **strategies**, a simple **in-process indexed scheduler** that can dispatch tens of thousands of
tasks/day efficiently, proper `logging`, an **async** execution path, and **pytest** tests.

## Target layout

Greenfield — only `CLAUDE.md` exists today. New package under the project root:

```
scheduler/
  __init__.py
  models.py        # Task dataclass + TaskResult
  users.py         # User + UserRegistry (quota control)
  strategies.py    # ActionStrategy ABC + Sync/Backup/Delete + registry
  executor.py      # TaskExecutor (sync) + AsyncTaskExecutor
  scheduler.py     # Scheduler: time-indexed dispatch loop (sync + async)
  logging_config.py# central logging setup
  demo.py          # runnable example reproducing original behavior
tests/
  test_users.py
  test_strategies.py
  test_executor.py
  test_scheduler.py
pyproject.toml     # deps (pytest, pytest-asyncio) + package metadata
README.md
```

## Design

### `models.py`

- `@dataclass Task`: `user: str`, `time: str` (HH:MM), `action: str`, `target: str`,
  `params: dict = field(default_factory=dict)`, optional `id`. Configurable via dict input
  through a `Task.from_dict(d)` classmethod (satisfies "configurable via dictionary input").
- `@dataclass TaskResult`: `task`, `status` (`EXECUTED` / `QUOTA_EXCEEDED` / `FAILED`), `detail`.

### `users.py`

- `class User`: `name`, `quota`, `executed`; methods `can_execute()`, `record_execution()`,
  `remaining()`. Encapsulates the inline quota check from the original script.
- `class UserRegistry`: holds `dict[str, User]`, `from_dict(config)` builder, `get(name)`,
  `try_consume(name) -> bool` (atomic check+increment). Thread/async note: guard with a lock for
  the async path so concurrent tasks for one user can't exceed quota.

### `strategies.py` (OOP extensibility — optional ext #1)

- `class ActionStrategy(ABC)` with `name: str` and `execute(task) -> str` (and `async aexecute`).
- Concrete `SyncStrategy`, `BackupStrategy`, `DeleteStrategy` reproducing the original actions
  (currently just logged messages). Default `aexecute` wraps `execute` via `asyncio.to_thread`.
- `StrategyRegistry`: maps action name -> strategy instance; `register()` makes the executor
  extensible without editing existing code (open/closed).

### `executor.py`

- `TaskExecutor(registry, users, strategy_registry)`: `execute(task) -> TaskResult` — quota check
  via `users.try_consume`, dispatch to strategy, structured `logging` at INFO (start/success) and
  WARNING (quota exceeded) / ERROR (strategy raised). Replaces all `print` calls.
- `AsyncTaskExecutor`: `async execute(task)`; `execute_many(tasks)` runs concurrently with an
  `asyncio.Semaphore` to bound concurrency (protects against thundering-herd at scale).

### `scheduler.py` (in-process indexed dispatch — handles tens of thousands/day)

- Build a `defaultdict[str, list[Task]]` index keyed by `HH:MM` once at load → dispatch is O(tasks
  due at this minute) instead of O(all tasks) per tick. ~1440 buckets/day covers any daily volume.
- `Scheduler.tick(now_hhmm)` dispatches the bucket for the current minute; `run(clock=...)` loops.
  Inject a `clock` callable (default `datetime.now`) so tests are deterministic — removes the
  wall-clock coupling that made the original untestable.
- `AsyncScheduler.tick` awaits `AsyncTaskExecutor.execute_many` for the due bucket.

### `logging_config.py`

- `configure_logging(level)` sets a formatter (timestamp, level, user, action, target). Module
  loggers via `logging.getLogger(__name__)`.

### `demo.py`

- Rebuilds the original `alice`/`bob` example from dict config and runs one tick at a fixed time to
  show identical behavior (incl. alice's 3rd task being allowed/blocked per quota), plus an async run.

## Tests (pytest)

- `test_users.py`: quota allows up to N, blocks beyond, `remaining()` math.
- `test_strategies.py`: registry lookup, custom strategy registration, unknown action handling.
- `test_executor.py`: EXECUTED vs QUOTA_EXCEEDED vs FAILED results; logging asserted via `caplog`.
- `test_scheduler.py`: only due-bucket tasks run (injected clock); reproduces original 3-task scenario
  (alice quota=3 so all run; tighten quota to assert blocking). One `pytest-asyncio` test for
  `AsyncScheduler` concurrency + quota safety under concurrent same-user tasks.

## Verification

1. `pip install -e .` (or `pip install pytest pytest-asyncio`).
2. `python -m scheduler.demo` → observe logged execution + a quota-exceeded WARNING, matching the
   original script's intent.
3. `pytest -q` → all tests green.

## Notes / decisions

- Both optional extensions included (strategy pattern + async) per user.
- In-process indexed scheduler (no APScheduler dependency) per user.
- Scope intentionally excludes persistence/distributed queues; the time-index + bounded-concurrency
  design is the mechanism for the "tens of thousands daily" requirement and is called out in README.
