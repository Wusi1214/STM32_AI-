"""统一诊断模型：严重级别与执行状态正交（规范 1.4）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from core import GENERATOR_VERSION


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class Status(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    PARTIAL = "PARTIAL"
    NOT_RUN = "NOT_RUN"


class OverallStatus(str, Enum):
    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class Location:
    file: str
    line: int | None = None
    column: int | None = None
    path: str | None = None

    def render(self) -> str:
        parts = [self.file]
        if self.line is not None:
            parts.append(str(self.line))
            if self.column is not None:
                parts.append(str(self.column))
        text = ":".join(parts)
        if self.path:
            text += f" ({self.path})"
        return text

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "path": self.path,
        }


@dataclass(frozen=True)
class Diagnostic:
    rule_id: str
    severity: Severity
    status: Status
    message: str
    location: Location | None = None
    expected: str | None = None
    actual: str | None = None
    suggestion: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "status": self.status.value,
            "message": self.message,
            "location": self.location.to_dict() if self.location else None,
            "expected": self.expected,
            "actual": self.actual,
            "suggestion": self.suggestion,
        }


@dataclass
class ValidationReport:
    project: str | None = None
    spec_version: str | None = None
    generator_version: str = GENERATOR_VERSION
    input_file: str | None = None
    input_sha256: str | None = None
    checks: dict[str, Status] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def add(self, diagnostic: Diagnostic) -> None:
        self.diagnostics.append(diagnostic)

    def extend(self, diagnostics: list[Diagnostic]) -> None:
        self.diagnostics.extend(diagnostics)

    def count(self, severity: Severity) -> int:
        return sum(1 for item in self.diagnostics if item.severity is severity)

    def count_status(self, status: Status) -> int:
        return sum(1 for item in self.diagnostics if item.status is status)

    def blockers(self) -> list[Diagnostic]:
        return [
            item
            for item in self.diagnostics
            if item.severity is Severity.ERROR
            and item.status in (Status.FAIL, Status.NOT_RUN)
        ]

    @property
    def overall_status(self) -> OverallStatus:
        if self.blockers():
            return OverallStatus.BLOCKED
        if any(item.severity is not Severity.INFO for item in self.diagnostics):
            return OverallStatus.PASS_WITH_WARNINGS
        return OverallStatus.PASS

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project,
            "spec_version": self.spec_version,
            "generator_version": self.generator_version,
            "input": {
                "file": self.input_file,
                "sha256": self.input_sha256,
            },
            "checks": {name: status.value for name, status in self.checks.items()},
            "overall_status": self.overall_status.value,
            "counts": {
                "errors": self.count(Severity.ERROR),
                "warnings": self.count(Severity.WARNING),
                "infos": self.count(Severity.INFO),
                "fail": self.count_status(Status.FAIL),
                "partial": self.count_status(Status.PARTIAL),
                "not_run": self.count_status(Status.NOT_RUN),
            },
            "diagnostics": [item.to_dict() for item in self.diagnostics],
            "timestamp": self.timestamp,
        }
