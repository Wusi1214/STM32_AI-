"""CLI 行为与退出码测试。"""

from __future__ import annotations

import json
from pathlib import Path

from app.cli import main

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "project.yaml"


def test_validate_example_returns_zero(capsys) -> None:
    assert main(["validate", str(EXAMPLE)]) == 0

    captured = capsys.readouterr()
    assert "结果：PASS" in captured.out


def test_missing_file_returns_one(tmp_path: Path, capsys) -> None:
    assert main(["validate", str(tmp_path / "missing.yaml")]) == 1

    captured = capsys.readouterr()
    assert "文件不存在" in captured.err


def test_yaml_syntax_error_returns_one(tmp_path: Path, capsys) -> None:
    project = tmp_path / "project.yaml"
    project.write_text("project:\n  name: [unclosed\n", encoding="utf-8")

    assert main(["validate", str(project)]) == 1

    captured = capsys.readouterr()
    assert "CFG001" in captured.out


def test_schema_error_returns_two(tmp_path: Path, capsys) -> None:
    project = tmp_path / "project.yaml"
    project.write_text('spec_version: "0.7"\n', encoding="utf-8")

    assert main(["validate", str(project)]) == 2

    captured = capsys.readouterr()
    assert "CFG002" in captured.out


def test_json_report_contains_overall_status(capsys) -> None:
    assert main(["validate", str(EXAMPLE), "--format", "json"]) == 0

    captured = capsys.readouterr()
    report = json.loads(captured.out)

    assert report["overall_status"] == "PASS"
    assert report["checks"]["yaml_parse"] == "PASS"
    assert report["checks"]["schema"] == "PASS"
    assert report["checks"]["semantic"] == "PASS"
    assert report["generator_version"] == "0.7.0"
    assert report["input"]["sha256"]
