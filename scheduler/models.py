from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    EXECUTED = "EXECUTED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    FAILED = "FAILED"


@dataclass
class Task:
    user: str
    time: str  # HH:MM
    action: str
    target: str
    params: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        if not self.user:
            raise ValueError("Task.user must not be empty")
        if not self.action:
            raise ValueError("Task.action must not be empty")
        if not self.target:
            raise ValueError("Task.target must not be empty")
        parts = self.time.split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise ValueError(f"Task.time must be HH:MM, got {self.time!r}")
        h, m = int(parts[0]), int(parts[1])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError(f"Task.time out of range: {self.time!r}")

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Task":
        required = {"user", "time", "action", "target"}
        missing = required - d.keys()
        if missing:
            raise ValueError(f"Task dict missing required keys: {missing}")
        return cls(
            user=d["user"],
            time=d["time"],
            action=d["action"],
            target=d["target"],
            params=d.get("params", {}),
            id=d.get("id", str(uuid.uuid4())),
        )


@dataclass
class TaskResult:
    task: Task
    status: TaskStatus
    detail: str = ""

    @property
    def succeeded(self) -> bool:
        return self.status == TaskStatus.EXECUTED
