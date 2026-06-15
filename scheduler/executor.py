from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from .models import Task, TaskResult, TaskStatus

if TYPE_CHECKING:
    from .strategies import StrategyRegistry
    from .users import UserRegistry

logger = logging.getLogger(__name__)

DEFAULT_CONCURRENCY = 50


class TaskExecutor:
    def __init__(self, user_registry: "UserRegistry", strategy_registry: "StrategyRegistry") -> None:
        self._users = user_registry
        self._strategies = strategy_registry

    def execute(self, task: Task) -> TaskResult:
        log_ctx = "user=%s action=%s target=%s id=%s"
        log_args = (task.user, task.action, task.target, task.id)

        try:
            self._users.get(task.user)
        except KeyError as exc:
            logger.error("Unknown user — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))

        try:
            strategy = self._strategies.get(task.action)
        except KeyError as exc:
            logger.error("Unknown action — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))

        if not self._users.try_consume(task.user):
            logger.warning("Quota exceeded — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.QUOTA_EXCEEDED, detail="Quota exceeded")

        logger.info("Executing. " + log_ctx, *log_args)
        try:
            detail = strategy.execute(task)
            logger.info("Done. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.EXECUTED, detail=detail)
        except Exception as exc:
            logger.error("Strategy raised: %s. " + log_ctx, exc, *log_args, exc_info=True)
            return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))


class AsyncTaskExecutor:
    def __init__(
        self,
        user_registry: "UserRegistry",
        strategy_registry: "StrategyRegistry",
        concurrency: int = DEFAULT_CONCURRENCY,
    ) -> None:
        self._users = user_registry
        self._strategies = strategy_registry
        self._semaphore = asyncio.Semaphore(concurrency)

    async def execute(self, task: Task) -> TaskResult:
        log_ctx = "user=%s action=%s target=%s id=%s"
        log_args = (task.user, task.action, task.target, task.id)

        try:
            self._users.get(task.user)
        except KeyError as exc:
            logger.error("Unknown user — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))

        try:
            strategy = self._strategies.get(task.action)
        except KeyError as exc:
            logger.error("Unknown action — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))

        if not self._users.try_consume(task.user):
            logger.warning("Quota exceeded — skipping. " + log_ctx, *log_args)
            return TaskResult(task=task, status=TaskStatus.QUOTA_EXCEEDED, detail="Quota exceeded")

        async with self._semaphore:
            logger.info("Async executing. " + log_ctx, *log_args)
            try:
                detail = await strategy.aexecute(task)
                logger.info("Async done. " + log_ctx, *log_args)
                return TaskResult(task=task, status=TaskStatus.EXECUTED, detail=detail)
            except Exception as exc:
                logger.error("Async strategy raised: %s. " + log_ctx, exc, *log_args, exc_info=True)
                return TaskResult(task=task, status=TaskStatus.FAILED, detail=str(exc))

    async def execute_many(self, tasks: list[Task]) -> list[TaskResult]:
        return await asyncio.gather(*(self.execute(t) for t in tasks))
