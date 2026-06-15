from __future__ import annotations

import asyncio
import datetime
import logging
from collections import defaultdict
from typing import Callable

from .executor import AsyncTaskExecutor
from .models import Task, TaskResult, TaskStatus

logger = logging.getLogger(__name__)


def _default_clock() -> str:
    return datetime.datetime.now().strftime("%H:%M")


def _log_summary(results: list[TaskResult], tick: str) -> None:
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
        _log_summary(results, now)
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
