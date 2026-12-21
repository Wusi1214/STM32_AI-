"""规格校验编排：语法 → Schema → 占位值。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.diagnostics import Diagnostic, Location, Severity, Status
from core.paths import DEFAULT_PROJECT_SCHEMA
from core.project.loader import ProjectSource
from core.specification.placeholder_checker import check_placeholders
from core.specification.schema_validator import load_schema, validate_with_schema
from core.specification.yaml_parser import YamlParseError, parse_yaml


@dataclass
class SpecValidationResult:
    data: Any = None
    checks: dict[str, Status] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    locations: dict[str, tuple[int, int]] = field(default_factory=dict)

    @property
    def yaml_ok(self) -> bool:
        return self.checks.get("yaml_parse") is Status.PASS


def validate_project_source(
    source: ProjectSource,
    schema_path: Path | None = None,
) -> SpecValidationResult:
    result = SpecValidationResult()
    file_path = str(source.path)

    try:
        parsed = parse_yaml(source.text, source.sha256)
    except YamlParseError as exc:
        result.checks["yaml_parse"] = Status.FAIL
        result.checks["schema"] = Status.NOT_RUN
        result.diagnostics.append(
            Diagnostic(
                rule_id="CFG001",
                severity=Severity.ERROR,
                status=Status.FAIL,
                message=f"YAML 解析失败：{exc.message}",
                location=Location(
                    file=file_path,
                    line=exc.line,
                    column=exc.column,
                    path=None,
                ),
                suggestion="检查缩进、冒号后空格与重复键。",
            )
        )
        return result

    result.checks["yaml_parse"] = Status.PASS
    result.data = parsed.data
    result.locations = parsed.locations

    schema = load_schema(str(schema_path or DEFAULT_PROJECT_SCHEMA))
    diagnostics = validate_with_schema(parsed.data, schema, file_path, parsed.locations)
    diagnostics.extend(check_placeholders(parsed.data, file_path, parsed.locations))

    result.diagnostics.extend(diagnostics)
    has_error = any(item.severity is Severity.ERROR for item in diagnostics)
    result.checks["schema"] = Status.FAIL if has_error else Status.PASS
    return result
