"""硬件验证报告：JSON 负载与 Markdown 渲染。"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from core.diagnostics import Severity, Status, ValidationReport
from core.hardware.validator.cross_validator import HardwareValidationResult


def build_report(
    result: HardwareValidationResult,
    project_name: str | None,
    input_file: str | None,
    sha256: str | None = None,
) -> ValidationReport:
    return ValidationReport(
        project=project_name,
        input_file=input_file,
        input_sha256=sha256,
        checks=result.checks,
        diagnostics=result.diagnostics,
    )


def build_payload(
    result: HardwareValidationResult,
    report: ValidationReport,
    ioc_file: str | None,
) -> dict[str, Any]:
    payload = report.to_dict()
    payload["mcu"] = result.mcu
    payload["ioc"] = {
        "file": ioc_file,
        "parse_status": result.ioc_parse_status,
    }
    payload["resources"] = [asdict(row) for row in result.resources]
    return payload


def render_markdown(
    result: HardwareValidationResult,
    report: ValidationReport,
    ioc_file: str | None,
) -> str:
    lines: list[str] = ["# 硬件资源验证报告", "", "## 概要", ""]
    lines += ["| 项目 | 值 |", "| --- | --- |"]
    lines.append(f"| 工程 | {report.project or '-'} |")
    lines.append(f"| MCU | {result.mcu or '-'} |")
    lines.append(f"| IOC 文件 | {ioc_file or '-'} |")
    lines.append(f"| IOC 解析状态 | {result.ioc_parse_status or '-'} |")
    for name, status in report.checks.items():
        lines.append(f"| {name} | {status.value} |")
    lines.append(f"| 总体结果 | {report.overall_status.value} |")
    lines.append("")

    lines += ["## 资源映射", ""]
    if result.resources:
        lines += [
            "| 逻辑资源 | 物理实例/引脚 | IOC 状态 | 验证 |",
            "| --- | --- | --- | --- |",
        ]
        for row in result.resources:
            lines.append(
                f"| {row.logical} | {row.resource} | {row.ioc_status} | "
                f"{row.validation} |"
            )
    else:
        lines.append("无资源记录。")
    lines.append("")

    sections = (
        ("错误", lambda item: item.severity is Severity.ERROR),
        ("警告", lambda item: item.severity is Severity.WARNING),
        (
            "未执行与提示",
            lambda item: item.severity is Severity.INFO
            or item.status is Status.NOT_RUN,
        ),
    )
    for title, predicate in sections:
        items = [item for item in report.diagnostics if predicate(item)]
        lines += [f"## {title}", ""]
        if not items:
            lines.append("无。")
        else:
            for item in items:
                location = f" — `{item.location.render()}`" if item.location else ""
                lines.append(
                    f"- **{item.rule_id}** [{item.status.value}] "
                    f"{item.message}{location}"
                )
        lines.append("")

    lines += [
        "---",
        f"生成器版本：{report.generator_version}",
    ]
    return "\n".join(lines) + "\n"
