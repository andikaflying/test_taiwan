import pytest
from scheduler.executor import AsyncTaskExecutor
from scheduler.models import Task, TaskStatus
from scheduler.scheduler import AsyncScheduler
from scheduler.strategies import StrategyRegistry
from scheduler.users import UserRegistry


def make_async_scheduler(quota_alice: int = 3) -> AsyncScheduler:
    users = UserRegistry.from_dict({"alice": {"quota": quota_alice}, "bob": {"quota": 5}})
    strategies = StrategyRegistry.default()
    executor = AsyncTaskExecutor(user_registry=users, strategy_registry=strategies, concurrency=10)
    return AsyncScheduler(executor=executor)


ORIGINAL_TASKS = [
    Task(user="alice", time="12:00", action="sync",   target="/data/x"),
    Task(user="bob",   time="12:00", action="backup", target="/srv/y"),
    Task(user="alice", time="12:00", action="delete", target="/tmp/z"),
]


@pytest.mark.asyncio
async def test_only_due_bucket_runs():
    s = make_async_scheduler()
    s.add_tasks(ORIGINAL_TASKS)
    s.add_task(Task(user="bob", time="13:00", action="sync", target="/other"))

    results = await s.tick("12:00")
    assert len(results) == 3

    results_other = await s.tick("13:00")
    assert len(results_other) == 1


@pytest.mark.asyncio
async def test_tick_empty_minute_returns_empty():
    s = make_async_scheduler()
    results = await s.tick("23:59")
    assert results == []


@pytest.mark.asyncio
async def test_original_scenario_all_execute_with_quota_3():
    s = make_async_scheduler(quota_alice=3)
    s.add_tasks(ORIGINAL_TASKS)
    results = await s.tick("12:00")
    executed = [r for r in results if r.status == TaskStatus.EXECUTED]
    assert len(executed) == 3


@pytest.mark.asyncio
async def test_quota_1_blocks_alice_second_task():
    s = make_async_scheduler(quota_alice=1)
    s.add_tasks(ORIGINAL_TASKS)
    results = await s.tick("12:00")
    alice_results = [r for r in results if r.task.user == "alice"]
    statuses = {r.status for r in alice_results}
    assert TaskStatus.EXECUTED in statuses
    assert TaskStatus.QUOTA_EXCEEDED in statuses


@pytest.mark.asyncio
async def test_multiple_tasks_same_user_same_minute():
    s = make_async_scheduler(quota_alice=5)
    for i in range(4):
        s.add_task(Task(user="alice", time="12:00", action="sync", target=f"/data/{i}"))
    results = await s.tick("12:00")
    assert all(r.status == TaskStatus.EXECUTED for r in results)


@pytest.mark.asyncio
async def test_async_scheduler_executes_due_tasks():
    s = make_async_scheduler(quota_alice=3)
    s.add_tasks(ORIGINAL_TASKS[:1])
    s.add_task(Task(user="alice", time="12:00", action="delete", target="/tmp/a"))
    results = await s.tick("12:00")
    assert len(results) == 2
    assert all(r.status == TaskStatus.EXECUTED for r in results)


@pytest.mark.asyncio
async def test_async_scheduler_quota_safety_concurrent():
    """Concurrent same-user tasks must not exceed quota even with asyncio concurrency."""
    quota = 3
    s = make_async_scheduler(quota_alice=quota)
    for i in range(10):
        s.add_task(Task(user="alice", time="12:00", action="sync", target=f"/data/{i}"))
    results = await s.tick("12:00")
    executed = [r for r in results if r.status == TaskStatus.EXECUTED]
    assert len(executed) == quota


@pytest.mark.asyncio
async def test_async_tick_empty_returns_empty():
    s = make_async_scheduler()
    results = await s.tick("00:00")
    assert results == []
