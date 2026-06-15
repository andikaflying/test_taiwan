from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class User:
    name: str
    quota: int
    _executed: int = field(default=0, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.quota < 0:
            raise ValueError(f"User quota must be >= 0, got {self.quota}")

    def can_execute(self) -> bool:
        return self._executed < self.quota

    def record_execution(self) -> None:
        with self._lock:
            self._executed += 1

    def remaining(self) -> int:
        return max(0, self.quota - self._executed)

    @property
    def executed(self) -> int:
        return self._executed


class UserRegistry:
    def __init__(self) -> None:
        self._users: dict[str, User] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_dict(cls, config: dict[str, dict[str, Any]]) -> "UserRegistry":
        registry = cls()
        for name, attrs in config.items():
            if "quota" not in attrs:
                raise ValueError(f"User config for {name!r} missing 'quota'")
            user = User(name=name, quota=int(attrs["quota"]))
            registry._users[name] = user
            logger.debug("Registered user %r with quota=%d", name, user.quota)
        return registry

    def get(self, name: str) -> User:
        try:
            return self._users[name]
        except KeyError:
            raise KeyError(f"Unknown user: {name!r}")

    def try_consume(self, name: str) -> bool:
        """Atomically check quota and increment if allowed. Thread-safe."""
        user = self.get(name)
        with self._lock:
            if not user.can_execute():
                return False
            user.record_execution()
            return True

    def add_user(self, user: User) -> None:
        with self._lock:
            self._users[user.name] = user
            logger.debug("Added user %r with quota=%d", user.name, user.quota)

    def all_users(self) -> list[User]:
        return list(self._users.values())
