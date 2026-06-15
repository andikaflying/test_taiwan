from __future__ import annotations

import asyncio
import datetime
import logging
import time
from collections import defaultdict
from typing import Callable

from .executor import AsyncTaskExecutor, TaskExecutor
from .models import Task, TaskResult

logger = logging.getLogger(__name__)


def _default_clock() -> str:
    return datetime.datetime.now().strftime("%H:%M")


class Scheduler:
    """Synchronous time-indexed scheduler. O(tasks_due) per tick."""

    def __init__(self, executor: TaskExecutor, clock: Callable[[], str] = _default_clock) -> None:
        self._executor = executor
        self._clock = clock
        self._index: defaultdict[str, list[Task]] = defaultdict(list)

    def add_task(self, task: Task) -> None:
        self._index[task.time].append(task)

    def add_tasks(self, tasks: list[Task]) -> None:
        for task in tasks:
            self.add_task(task)

    def tick(self, now_hhmm: str | None = None) -> list[TaskResult]:
        now = now_hhmm or self._clock()
        due = self._index.get(now, [])
        if not due:
            return []
        logger.info("Tick %s — dispatching %d task(s)", now, len(due))
        results = [self._executor.execute(t) for t in due]
        self._log_summary(results, now)
        return results

    def run(self, *, poll_interval: float = 30.0, stop_after: int | None = None) -> None:
        """Run continuously, polling every poll_interval seconds."""
        ticks = 0
        seen_minutes: set[str] = set()
        logger.info("Scheduler started (poll_interval=%.1fs)", poll_interval)
        while True:
            now = self._clock()
            if now not in seen_minutes:
                seen_minutes.add(now)
                self.tick(now)
                ticks += 1
                if stop_after is not None and ticks >= stop_after:
                    break
            time.sleep(poll_interval)

    @staticmethod
    def _log_summary(results: list[TaskResult], tick: str) -> None:
        from .models import TaskStatus
        counts = {s: 0 for s in TaskStatus}
        for r in results:
            counts[r.status] += 1
        logger.info(
            "Tick %s summary — executed=%d quota_exceeded=%d failed=%d",
            tick, counts[TaskStatus.EXECUTED], counts[TaskStatus.QUOTA_EXCEEDED], counts[TaskStatus.FAILED],
        )


class AsyncScheduler:
    """Async time-indexed scheduler. Runs due tasks concurrently."""

    def __init__(
        self,
        executor: AsyncTaskExecutor,
        clock: Callable[[], str] = _default_clock,
    ) -> None:
        self._executor = executor
        self._clock = clock
        self._index: defaultdict[str, list[Task]] = defaultdict(list)

    def add_task(self, task: Task) -> None:
        self._index[task.time].append(task)

    def add_tasks(self, tasks: list[Task]) -> None:
        for task in tasks:
            self.add_task(task)

    async def tick(self, now_hhmm: str | None = None) -> list[TaskResult]:
        now = now_hhmm or self._clock()
        due = self._index.get(now, [])
        if not due:
            return []
        logger.info("Async tick %s — dispatching %d task(s)", now, len(due))
        results = await self._executor.execute_many(due)
        Scheduler._log_summary(results, now)
        return results

    async def run(self, *, poll_interval: float = 30.0, stop_after: int | None = None) -> None:
        ticks = 0
        seen_minutes: set[str] = set()
        logger.info("AsyncScheduler started (poll_interval=%.1fs)", poll_interval)
        while True:
            now = self._clock()
            if now not in seen_minutes:
                seen_minutes.add(now)
                await self.tick(now)
                ticks += 1
                if stop_after is not None and ticks >= stop_after:
                    break
            await asyncio.sleep(poll_interval)
