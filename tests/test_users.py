import pytest
from scheduler.users import User, UserRegistry


def make_registry(quota: int = 3) -> UserRegistry:
    return UserRegistry.from_dict({"alice": {"quota": quota}})


def test_user_can_execute_within_quota():
    r = make_registry(3)
    assert r.try_consume("alice") is True
    assert r.try_consume("alice") is True
    assert r.try_consume("alice") is True


def test_user_blocked_at_quota():
    r = make_registry(2)
    r.try_consume("alice")
    r.try_consume("alice")
    assert r.try_consume("alice") is False


def test_remaining_math():
    r = make_registry(5)
    user = r.get("alice")
    assert user.remaining() == 5
    r.try_consume("alice")
    r.try_consume("alice")
    assert user.remaining() == 3


def test_unknown_user_raises():
    r = make_registry()
    with pytest.raises(KeyError, match="bob"):
        r.get("bob")


def test_from_dict_missing_quota_raises():
    with pytest.raises(ValueError, match="quota"):
        UserRegistry.from_dict({"alice": {}})


def test_negative_quota_raises():
    with pytest.raises(ValueError):
        User(name="x", quota=-1)


def test_add_user():
    r = UserRegistry()
    r.add_user(User(name="carol", quota=10))
    assert r.get("carol").quota == 10
