import pytest
from scheduler.models import Task
from scheduler.strategies import (
    ActionStrategy,
    BackupStrategy,
    DeleteStrategy,
    StrategyRegistry,
    SyncStrategy,
)


def make_task(action: str = "sync", params: dict | None = None) -> Task:
    return Task(user="alice", time="12:00", action=action, target="/data/x", params=params or {})


def test_registry_default_has_all_actions():
    r = StrategyRegistry.default()
    assert set(r.available_actions()) == {"sync", "backup", "delete"}


def test_sync_strategy_returns_message():
    result = SyncStrategy().execute(make_task("sync"))
    assert "Syncing" in result and "/data/x" in result


def test_backup_strategy_uses_default_dest():
    result = BackupStrategy().execute(make_task("backup"))
    assert "/backup" in result


def test_backup_strategy_uses_params_dest():
    result = BackupStrategy().execute(make_task("backup", params={"dest": "/mnt/nas"}))
    assert "/mnt/nas" in result


def test_delete_strategy_safe_mode():
    result = DeleteStrategy().execute(make_task("delete", params={"safe_delete": True}))
    assert "safe" in result


def test_delete_strategy_force_mode():
    result = DeleteStrategy().execute(make_task("delete", params={"safe_delete": False}))
    assert "force" in result


def test_unknown_action_raises():
    r = StrategyRegistry.default()
    with pytest.raises(KeyError, match="unknown_action"):
        r.get("unknown_action")


def test_custom_strategy_registration():
    class PurgeStrategy(ActionStrategy):
        name = "purge"

        def execute(self, task: Task) -> str:
            return f"Purging {task.target}"

    r = StrategyRegistry.default()
    r.register(PurgeStrategy())
    assert "purge" in r.available_actions()
    result = r.get("purge").execute(make_task("purge"))
    assert "Purging" in result


def test_nameless_strategy_raises():
    class BadStrategy(ActionStrategy):
        name = ""

        def execute(self, task: Task) -> str:
            return ""

    r = StrategyRegistry()
    with pytest.raises(ValueError, match="name"):
        r.register(BadStrategy())
