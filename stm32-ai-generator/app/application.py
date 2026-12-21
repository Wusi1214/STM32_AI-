"""validate / analyze 命令的应用层实现。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TextIO

from core.analyzer.analyzer import AnalysisResult, analyze_project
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
    return _execute(
        project_path,
        schema_path,
        output_format,
        graph_path=None,
        with_analysis=False,
        stdout=stdout,
        stderr=stderr,
    )


def run_analyze(
    project_path: str,
    schema_path: str | None = None,
    output_format: str = "text",
    graph_path: str | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    return _execute(
        project_path,
        schema_path,
        output_format,
        graph_path=graph_path,
        with_analysis=True,
        stdout=stdout,
        stderr=stderr,
    )


def _execute(
    project_path: str,
    schema_path: str | None,
    output_format: str,
    graph_path: str | None,
    with_analysis: bool,
    stdout: TextIO | None,
    stderr: TextIO | None,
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
        spec = validate_project_source(
            source,
            Path(schema_path) if schema_path else None,
        )
    except SchemaLoadError as exc:
        print(f"内部错误：{exc}", file=err)
        return 4

    checks = dict(spec.checks)
    diagnostics = list(spec.diagnostics)
    analysis: AnalysisResult | None = None
    graph = None

    if spec.checks.get("schema") is Status.PASS and isinstance(spec.data, dict):
        analysis = analyze_project(spec.data, str(path), spec.locations)
        if with_analysis:
            diagnostics.extend(analysis.diagnostics)
            checks.update(analysis.checks)
            graph = analysis.graph
        else:
            semantic = [
                item
                for item in analysis.diagnostics
                if item.rule_id.startswith("CFG")
            ]
            diagnostics.extend(semantic)
            checks["semantic"] = Status.FAIL if semantic else Status.PASS
    else:
        checks["semantic"] = Status.NOT_RUN
        if with_analysis:
            checks["architecture"] = Status.NOT_RUN
            checks["runtime"] = Status.NOT_RUN

    report = ValidationReport(
        project=_project_name(spec.data),
        spec_version=_spec_version(spec.data),
        input_file=str(path),
        input_sha256=source.sha256,
        checks=checks,
        diagnostics=diagnostics,
    )

    if output_format == "json":
        payload = report.to_dict()
        if graph is not None:
            payload["dependency_graph"] = graph.to_dict()
        json.dump(payload, out, ensure_ascii=False, indent=2)
        out.write("\n")
    else:
        render_text(report, out)

    if graph_path:
        if graph is None:
            print("警告：分析未执行，跳过依赖图导出。", file=err)
        else:
            target = Path(graph_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(graph.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            if output_format != "json":
                print(f"依赖图已写入：{target}", file=out)

    if spec.checks.get("yaml_parse") is Status.FAIL:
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
