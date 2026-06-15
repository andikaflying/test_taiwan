import pytest
from scheduler.executor import TaskExecutor
from scheduler.models import Task, TaskStatus
from scheduler.strategies import StrategyRegistry
from scheduler.users import UserRegistry


def make_executor(quota: int = 3) -> TaskExecutor:
    users = UserRegistry.from_dict({"alice": {"quota": quota}})
    strategies = StrategyRegistry.default()
    return TaskExecutor(user_registry=users, strategy_registry=strategies)


def make_task(action: str = "sync", user: str = "alice") -> Task:
    return Task(user=user, time="12:00", action=action, target="/data/x")


def test_execute_returns_executed_status():
    ex = make_executor(3)
    result = ex.execute(make_task())
    assert result.status == TaskStatus.EXECUTED


def test_execute_quota_exceeded():
    ex = make_executor(1)
    ex.execute(make_task())
    result = ex.execute(make_task())
    assert result.status == TaskStatus.QUOTA_EXCEEDED


def test_execute_unknown_user():
    ex = make_executor()
    result = ex.execute(make_task(user="nobody"))
    assert result.status == TaskStatus.FAILED
    assert "nobody" in result.detail


def test_execute_unknown_action():
    ex = make_executor()
    result = ex.execute(make_task(action="explode"))
    assert result.status == TaskStatus.FAILED
    assert "explode" in result.detail


def test_execute_logs_quota_exceeded(caplog):
    import logging
    ex = make_executor(1)
    ex.execute(make_task())
    with caplog.at_level(logging.WARNING, logger="scheduler.executor"):
        result = ex.execute(make_task())
    assert result.status == TaskStatus.QUOTA_EXCEEDED
    assert any("Quota exceeded" in r.message for r in caplog.records)


def test_execute_strategy_failure():
    from unittest.mock import MagicMock
    from scheduler.strategies import ActionStrategy

    class BrokenStrategy(ActionStrategy):
        name = "sync"

        def execute(self, task: Task) -> str:
            raise RuntimeError("disk full")

    users = UserRegistry.from_dict({"alice": {"quota": 5}})
    strategies = StrategyRegistry()
    strategies.register(BrokenStrategy())
    ex = TaskExecutor(user_registry=users, strategy_registry=strategies)
    result = ex.execute(make_task())
    assert result.status == TaskStatus.FAILED
    assert "disk full" in result.detail
