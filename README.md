# Task Scheduler

A class-based, strategy-driven, async-capable task scheduler with per-user quota control.

## Architecture

```
scheduler/
  models.py         # Task dataclass + TaskResult + TaskStatus
  users.py          # User + UserRegistry (thread-safe quota control)
  strategies.py     # ActionStrategy ABC + Sync/Backup/Delete + StrategyRegistry
  executor.py       # TaskExecutor (sync) + AsyncTaskExecutor (bounded concurrency)
  scheduler.py      # Scheduler + AsyncScheduler (time-indexed dispatch)
  logging_config.py # Central logging setup
  demo.py           # Runnable demo reproducing original alice/bob behavior
```

## Design decisions for scale (tens of thousands of tasks/day)

- **Time index**: tasks are bucketed by `HH:MM` at load time. Each `tick()` is O(tasks due at that minute), not O(all tasks). 1440 buckets covers the full day.
- **Bounded concurrency**: `AsyncTaskExecutor` uses `asyncio.Semaphore` to cap concurrent executions — prevents thundering-herd bursts.
- **Thread-safe quota**: `UserRegistry.try_consume` holds a lock around check+increment so concurrent sync threads or async tasks can't race past a user's quota.
- **Injected clock**: `Scheduler(clock=...)` accepts a callable instead of calling `datetime.now()` directly — makes tests deterministic without mocking globals.

## Quick start

```bash
pip install -e ".[dev]"
python -m scheduler.demo
pytest -q
```

## Extending with a new action

```python
from scheduler.strategies import ActionStrategy, StrategyRegistry
from scheduler.models import Task

class PurgeStrategy(ActionStrategy):
    name = "purge"

    def execute(self, task: Task) -> str:
        return f"Purging {task.target}"

registry = StrategyRegistry.default()
registry.register(PurgeStrategy())
```

No existing code needs editing — open/closed principle via the strategy registry.
