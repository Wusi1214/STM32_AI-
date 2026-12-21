"""stm32gen 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from app.application import run_analyze, run_validate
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
    except Exception as exc:  # 工具自身异常必须与规格错误区分
        print(f"内部错误：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 4

    return 4


if __name__ == "__main__":
    raise SystemExit(main())
