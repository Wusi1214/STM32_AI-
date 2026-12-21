"""JSON Schema 校验：CFG002 / CFG003 / CFG004 / CFG007。"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from core.diagnostics import Diagnostic, Location, Severity, Status
from core.specification.yaml_parser import format_path, lookup_location

_TYPE_NAMES = {
    "dict": "object",
    "list": "array",
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
    "NoneType": "null",
}


class SchemaLoadError(Exception):
    pass


@lru_cache(maxsize=4)
def load_schema(path: str) -> dict[str, Any]:
    schema_path = Path(path)
    try:
        with schema_path.open("r", encoding="utf-8") as handle:
            schema = json.load(handle)
    except FileNotFoundError as exc:
        raise SchemaLoadError(f"Schema 文件不存在：{schema_path}") from exc
    except json.JSONDecodeError as exc:
        raise SchemaLoadError(f"Schema 不是合法 JSON：{schema_path}（{exc}）") from exc
    except OSError as exc:
        raise SchemaLoadError(f"无法读取 Schema：{schema_path}（{exc}）") from exc

    Draft202012Validator.check_schema(schema)
    return schema


def validate_with_schema(
    data: Any,
    schema: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> list[Diagnostic]:
    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(data),
        key=lambda error: (list(error.absolute_path), error.message),
    )

    diagnostics: list[Diagnostic] = []
    for error in errors:
        parts = list(error.absolute_path)
        if error.validator == "additionalProperties":
            diagnostics.extend(_unknown_properties(error, parts, file_path, locations))
        elif error.validator == "required":
            diagnostics.extend(_missing_properties(error, parts, file_path, locations))
        else:
            diagnostics.append(_single_error(error, parts, file_path, locations))
    return diagnostics


def _location(
    file_path: str,
    locations: dict[str, tuple[int, int]],
    path: str,
) -> Location:
    line, column = lookup_location(locations, path)
    return Location(file=file_path, line=line, column=column, path=path)


def _missing_properties(
    error: Any,
    parts: list[Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> list[Diagnostic]:
    instance = error.instance if isinstance(error.instance, dict) else {}
    missing = [key for key in error.validator_value if key not in instance]
    if not missing:
        missing = [str(error.message)]

    diagnostics: list[Diagnostic] = []
    for key in missing:
        path = format_path(parts + [key])
        rule_id = "CFG007" if key == "spec_version" else "CFG002"
        diagnostics.append(
            Diagnostic(
                rule_id=rule_id,
                severity=Severity.ERROR,
                status=Status.FAIL,
                message=f"缺少必填字段 '{key}'",
                location=_location(file_path, locations, path),
                expected=f"必须定义 '{key}'",
                actual="未定义",
            )
        )
    return diagnostics


def _unknown_properties(
    error: Any,
    parts: list[Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> list[Diagnostic]:
    properties = set((error.schema or {}).get("properties", {}))
    unknown = sorted(set(error.instance) - properties) if isinstance(error.instance, dict) else []
    if not unknown:
        unknown = [str(error.message)]

    diagnostics: list[Diagnostic] = []
    for key in unknown:
        path = format_path(parts + [key])
        diagnostics.append(
            Diagnostic(
                rule_id="CFG003",
                severity=Severity.WARNING,
                status=Status.FAIL,
                message=f"未知字段 '{key}'",
                location=_location(file_path, locations, path),
                expected="仅允许规范已定义的字段",
                actual=str(key),
                suggestion="确认字段拼写，或先修订规范再使用该字段。",
            )
        )
    return diagnostics


def _single_error(
    error: Any,
    parts: list[Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> Diagnostic:
    path = format_path(parts)
    rule_id = _rule_for(error, parts)
    message, expected, actual = _describe(error)
    return Diagnostic(
        rule_id=rule_id,
        severity=Severity.ERROR,
        status=Status.FAIL,
        message=message,
        location=_location(file_path, locations, path),
        expected=expected,
        actual=actual,
    )


def _rule_for(error: Any, parts: list[Any]) -> str:
    if parts == ["spec_version"]:
        return "CFG007"
    mapping = {
        "enum": "CFG004",
        "additionalProperties": "CFG003",
        "required": "CFG002",
        "type": "CFG002",
        "const": "CFG002",
        "pattern": "CFG002",
        "minLength": "CFG002",
        "minimum": "CFG002",
        "minItems": "CFG002",
        "maxItems": "CFG002",
        "uniqueItems": "CFG002",
        "oneOf": "CFG002",
        "anyOf": "CFG002",
    }
    return mapping.get(error.validator, "CFG002")


def _type_text(value: Any) -> str:
    if isinstance(value, list):
        return " 或 ".join(_type_text(item) for item in value)
    return _TYPE_NAMES.get(str(value), str(value))


def _describe(error: Any) -> tuple[str, str | None, str | None]:
    validator = error.validator
    value = error.instance

    if validator == "type":
        expected = _type_text(error.validator_value)
        actual = _TYPE_NAMES.get(type(value).__name__, type(value).__name__)
        return f"类型错误：应为 {expected}，实际为 {actual}", expected, actual
    if validator == "enum":
        allowed = ", ".join(str(item) for item in error.validator_value)
        return f"取值 {value!r} 不在允许范围（{allowed}）", allowed, repr(value)
    if validator == "const":
        return (
            f"取值必须为 {error.validator_value!r}",
            repr(error.validator_value),
            repr(value),
        )
    if validator == "pattern":
        return (
            f"格式不符合正则 {error.validator_value}",
            f"匹配 {error.validator_value}",
            repr(value),
        )
    if validator == "minLength":
        return (
            f"长度不足，至少 {error.validator_value} 个字符",
            f">= {error.validator_value}",
            repr(value),
        )
    if validator == "minimum":
        return (
            f"数值过小，最小为 {error.validator_value}",
            f">= {error.validator_value}",
            repr(value),
        )
    if validator == "minItems":
        return (
            f"元素数量不足，至少 {error.validator_value} 项",
            f">= {error.validator_value} 项",
            repr(value),
        )
    if validator == "maxItems":
        return (
            f"元素数量过多，最多 {error.validator_value} 项",
            f"<= {error.validator_value} 项",
            repr(value),
        )
    if validator == "uniqueItems":
        return "存在重复元素，必须唯一", "unique", repr(value)
    if validator == "oneOf":
        return "字段组合不合法：必须且只能匹配一种合法写法", "oneOf", repr(value)
    if validator == "anyOf":
        return "字段组合不合法：必须匹配任一合法写法", "anyOf", repr(value)

    return str(error.message), None, None
