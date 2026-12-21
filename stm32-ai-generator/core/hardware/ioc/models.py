"""IOC 解析模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ParseStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class IocIssue:
    line: int
    message: str


@dataclass(frozen=True)
class RawEntry:
    key: str
    value: str
    line: int


@dataclass
class RawIOCConfig:
    path: Path
    sha256: str
    entries: list[RawEntry] = field(default_factory=list)
    index: dict[str, str] = field(default_factory=dict)
    first_lines: dict[str, int] = field(default_factory=dict)
    duplicates: list[tuple[str, int, int]] = field(default_factory=list)
    issues: list[IocIssue] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
