from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Task

logger = logging.getLogger(__name__)


class ActionStrategy(ABC):
    name: str = ""

    @abstractmethod
    def execute(self, task: "Task") -> str:
        """Execute the action synchronously. Returns a detail message."""

    async def aexecute(self, task: "Task") -> str:
        """Execute the action asynchronously. Default wraps sync execute."""
        return await asyncio.to_thread(self.execute, task)


class SyncStrategy(ActionStrategy):
    name = "sync"

    def execute(self, task: "Task") -> str:
        msg = f"Syncing {task.target} for {task.user}"
        logger.info(msg)
        return msg


class BackupStrategy(ActionStrategy):
    name = "backup"

    def execute(self, task: "Task") -> str:
        dest = task.params.get("dest", "/backup")
        msg = f"Backing up {task.target} to {dest} for {task.user}"
        logger.info(msg)
        return msg


class DeleteStrategy(ActionStrategy):
    name = "delete"

    def execute(self, task: "Task") -> str:
        safe = task.params.get("safe_delete", True)
        mode = "safe" if safe else "force"
        msg = f"Deleting {task.target} ({mode} mode) for {task.user}"
        logger.info(msg)
        return msg


class StrategyRegistry:
    def __init__(self) -> None:
        self._strategies: dict[str, ActionStrategy] = {}

    @classmethod
    def default(cls) -> "StrategyRegistry":
        registry = cls()
        for strategy in (SyncStrategy(), BackupStrategy(), DeleteStrategy()):
            registry.register(strategy)
        return registry

    def register(self, strategy: ActionStrategy) -> None:
        if not strategy.name:
            raise ValueError("Strategy must define a non-empty name")
        self._strategies[strategy.name] = strategy
        logger.debug("Registered strategy %r", strategy.name)

    def get(self, action: str) -> ActionStrategy:
        try:
            return self._strategies[action]
        except KeyError:
            raise KeyError(f"No strategy registered for action: {action!r}")

    def available_actions(self) -> list[str]:
        return list(self._strategies.keys())
