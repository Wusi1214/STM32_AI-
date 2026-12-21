"""未替换占位值检查（CFG008）。"""

from __future__ import annotations

from typing import Any

from core.diagnostics import Diagnostic, Location, Severity, Status
from core.specification.yaml_parser import lookup_location


def check_placeholders(
    data: Any,
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    _visit(data, "", file_path, locations, diagnostics)
    return diagnostics


def _visit(
    value: Any,
    path: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    diagnostics: list[Diagnostic],
) -> None:
    if isinstance(value, str):
        if "REQUIRED" in value or (value.startswith("<") and value.endswith(">")):
            line, column = lookup_location(locations, path)
            diagnostics.append(
                Diagnostic(
                    rule_id="CFG008",
                    severity=Severity.ERROR,
                    status=Status.FAIL,
                    message=f"存在未替换的占位值 {value!r}",
                    location=Location(file=file_path, line=line, column=column, path=path),
                    expected="填写真实配置值",
                    actual=value,
                    suggestion="删除模板占位内容后重新校验。",
                )
            )
    elif isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}" if path else str(key)
            _visit(item, child, file_path, locations, diagnostics)
    elif isinstance(value, list):
        for position, item in enumerate(value):
            _visit(item, f"{path}[{position}]", file_path, locations, diagnostics)
