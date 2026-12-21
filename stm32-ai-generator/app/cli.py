"""stm32gen 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from app.application import run_validate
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.command == "validate":
            return run_validate(args.project, args.schema, args.format)
    except Exception as exc:  # 工具自身异常必须与规格错误区分
        print(f"内部错误：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 4

    return 4


if __name__ == "__main__":
    raise SystemExit(main())
