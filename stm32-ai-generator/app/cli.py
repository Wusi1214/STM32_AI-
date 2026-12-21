"""stm32gen 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from app.application import (
    run_analyze,
    run_hardware_report,
    run_hardware_validate,
    run_ioc_map,
    run_ioc_parse,
    run_validate,
)
from core import GENERATOR_VERSION


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stm32gen",
        description="STM32 AI Generator（规范 V0.7）",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {GENERATOR_VERSION}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser(
        "validate",
        help="校验 project.yaml 的语法与 Schema",
    )
    validate.add_argument("project", help="project.yaml 路径")
    validate.add_argument("--schema", default=None, help="覆盖默认 JSON Schema 路径")
    validate.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="输出格式",
    )

    analyze = subparsers.add_parser(
        "analyze",
        help="分析语义、分层依赖、循环依赖与运行时引用",
    )
    analyze.add_argument("project", help="project.yaml 路径")
    analyze.add_argument("--schema", default=None, help="覆盖默认 JSON Schema 路径")
    analyze.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="输出格式",
    )
    analyze.add_argument(
        "--graph",
        default=None,
        help="导出 dependency_graph.json 的目标路径",
    )

    ioc = subparsers.add_parser("ioc", help="CubeMX .ioc 解析")
    ioc_subparsers = ioc.add_subparsers(dest="ioc_command", required=True)
    ioc_parse = ioc_subparsers.add_parser(
        "parse",
        help="解析 .ioc 并输出 Hardware Resource Map",
    )
    ioc_parse.add_argument("file", help=".ioc 文件路径")
    ioc_parse.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="输出格式",
    )
    ioc_parse.add_argument(
        "--output",
        default=None,
        help="将 Hardware Resource Map 写入指定 JSON 文件",
    )

    ioc_map = ioc_subparsers.add_parser(
        "map",
        help="输出 Hardware Resource Map（yaml / json）",
    )
    ioc_map.add_argument("file", help=".ioc 文件路径")
    ioc_map.add_argument(
        "--format",
        choices=("yaml", "json"),
        default="yaml",
        help="输出格式",
    )
    ioc_map.add_argument(
        "--output",
        default=None,
        help="将资源映射写入指定文件",
    )

    hardware = subparsers.add_parser("hardware", help="project.yaml 与 .ioc 交叉验证")
    hardware_subparsers = hardware.add_subparsers(
        dest="hardware_command",
        required=True,
    )

    hardware_validate = hardware_subparsers.add_parser(
        "validate",
        help="执行硬件资源交叉验证",
    )
    hardware_validate.add_argument("project", help="project.yaml 路径")
    hardware_validate.add_argument("--ioc", default=None, help=".ioc 文件路径")
    hardware_validate.add_argument("--schema", default=None, help="覆盖 Schema 路径")
    hardware_validate.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="输出格式",
    )
    hardware_validate.add_argument(
        "--strict",
        action="store_true",
        help="能力库缺失时以退出码 3 结束",
    )

    hardware_report = hardware_subparsers.add_parser(
        "report",
        help="生成硬件验证报告（markdown / json）",
    )
    hardware_report.add_argument("project", help="project.yaml 路径")
    hardware_report.add_argument("--ioc", default=None, help=".ioc 文件路径")
    hardware_report.add_argument("--schema", default=None, help="覆盖 Schema 路径")
    hardware_report.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="报告格式",
    )
    hardware_report.add_argument("--output", default=None, help="报告输出路径")
    hardware_report.add_argument(
        "--strict",
        action="store_true",
        help="能力库缺失时以退出码 3 结束",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.command == "validate":
            return run_validate(args.project, args.schema, args.format)
        if args.command == "analyze":
            return run_analyze(
                args.project,
                args.schema,
                args.format,
                args.graph,
            )
        if args.command == "ioc":
            if args.ioc_command == "map":
                return run_ioc_map(args.file, args.format, args.output)
            return run_ioc_parse(args.file, args.format, args.output)
        if args.command == "hardware":
            if args.hardware_command == "report":
                return run_hardware_report(
                    args.project,
                    args.ioc,
                    args.schema,
                    args.format,
                    args.output,
                    args.strict,
                )
            return run_hardware_validate(
                args.project,
                args.ioc,
                args.schema,
                args.format,
                args.strict,
            )
    except Exception as exc:  # 工具自身异常必须与规格错误区分
        print(f"内部错误：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 4

    return 4


if __name__ == "__main__":
    raise SystemExit(main())
