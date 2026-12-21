"""validate 命令的应用层实现。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TextIO

from core.diagnostics import Severity, Status, ValidationReport
from core.project.loader import ProjectLoadError, load_project
from core.specification.schema_validator import SchemaLoadError
from core.specification.validator import validate_project_source


def run_validate(
    project_path: str,
    schema_path: str | None = None,
    output_format: str = "text",
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    path = Path(project_path)

    try:
        source = load_project(path)
    except ProjectLoadError as exc:
        print(f"错误：{exc.message}", file=err)
        return 1

    try:
        result = validate_project_source(
            source,
            Path(schema_path) if schema_path else None,
        )
    except SchemaLoadError as exc:
        print(f"内部错误：{exc}", file=err)
        return 4

    report = ValidationReport(
        project=_project_name(result.data),
        spec_version=_spec_version(result.data),
        input_file=str(path),
        input_sha256=source.sha256,
        checks=result.checks,
        diagnostics=result.diagnostics,
    )

    if output_format == "json":
        json.dump(report.to_dict(), out, ensure_ascii=False, indent=2)
        out.write("\n")
    else:
        render_text(report, out)

    if result.checks.get("yaml_parse") is Status.FAIL:
        return 1
    if report.blockers():
        return 2
    return 0


def _project_name(data: object) -> str | None:
    if not isinstance(data, dict):
        return None
    project = data.get("project")
    if not isinstance(project, dict):
        return None
    name = project.get("name")
    return name if isinstance(name, str) else None


def _spec_version(data: object) -> str | None:
    if not isinstance(data, dict):
        return None
    version = data.get("spec_version")
    return version if isinstance(version, str) else None


def render_text(report: ValidationReport, stream: TextIO) -> None:
    print(f"STM32 AI Generator {report.generator_version}", file=stream)
    print(f"输入：{report.input_file}", file=stream)
    if report.project:
        print(f"项目：{report.project}", file=stream)
    if report.spec_version:
        print(f"规范版本：{report.spec_version}", file=stream)

    if report.checks:
        print("检查：", file=stream)
        for name, status in report.checks.items():
            print(f"  {name:<12} {status.value}", file=stream)

    print(file=stream)
    if report.diagnostics:
        print("诊断：", file=stream)
        for item in report.diagnostics:
            location = item.location.render() if item.location else ""
            header = f"  [{item.status.value}][{item.severity.value}] {item.rule_id}"
            print(f"{header} {location}".rstrip(), file=stream)
            print(f"    {item.message}", file=stream)
            if item.expected:
                print(f"    期望：{item.expected}", file=stream)
            if item.actual:
                print(f"    实际：{item.actual}", file=stream)
            if item.suggestion:
                print(f"    建议：{item.suggestion}", file=stream)
    else:
        print("未发现问题。", file=stream)

    print(file=stream)
    print(
        "结果：{}（错误 {}，警告 {}，未执行 {}）".format(
            report.overall_status.value,
            report.count(Severity.ERROR),
            report.count(Severity.WARNING),
            report.count_status(Status.NOT_RUN),
        ),
        file=stream,
    )
