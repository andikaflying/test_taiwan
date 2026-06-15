"""Runnable demo reproducing the original alice/bob behavior + async variant."""
from __future__ import annotations

import asyncio
import logging

from .logging_config import configure_logging
from .models import Task
from .strategies import StrategyRegistry
from .users import UserRegistry
from .executor import TaskExecutor, AsyncTaskExecutor
from .scheduler import Scheduler, AsyncScheduler

USERS_CONFIG = {
    "alice": {"quota": 3},
    "bob": {"quota": 5},
}

TASKS_RAW = [
    {"user": "alice", "time": "12:00", "action": "sync",   "target": "/data/x"},
    {"user": "bob",   "time": "12:00", "action": "backup", "target": "/srv/y"},
    {"user": "alice", "time": "12:00", "action": "delete", "target": "/tmp/z"},
    # extra alice task to demonstrate quota blocking when quota=2 (see async demo)
    {"user": "alice", "time": "12:00", "action": "sync",   "target": "/data/extra"},
]

TICK_TIME = "12:00"


def run_sync_demo() -> None:
    print("\n=== SYNC DEMO ===")
    users = UserRegistry.from_dict(USERS_CONFIG)
    strategies = StrategyRegistry.default()
    executor = TaskExecutor(user_registry=users, strategy_registry=strategies)
    scheduler = Scheduler(executor=executor)
    tasks = [Task.from_dict(d) for d in TASKS_RAW]
    scheduler.add_tasks(tasks)

    results = scheduler.tick(TICK_TIME)
    for r in results:
        print(f"  [{r.status.value}] {r.task.user}/{r.task.action} {r.task.target} — {r.detail}")


async def run_async_demo() -> None:
    print("\n=== ASYNC DEMO (quota=2 for alice to show blocking) ===")
    tight_users_config = {"alice": {"quota": 2}, "bob": {"quota": 5}}
    users = UserRegistry.from_dict(tight_users_config)
    strategies = StrategyRegistry.default()
    executor = AsyncTaskExecutor(user_registry=users, strategy_registry=strategies, concurrency=10)
    scheduler = AsyncScheduler(executor=executor)
    tasks = [Task.from_dict(d) for d in TASKS_RAW]
    scheduler.add_tasks(tasks)

    results = await scheduler.tick(TICK_TIME)
    for r in results:
        print(f"  [{r.status.value}] {r.task.user}/{r.task.action} {r.task.target} — {r.detail}")


def main() -> None:
    configure_logging(logging.INFO)
    run_sync_demo()
    asyncio.run(run_async_demo())


if __name__ == "__main__":
    main()
