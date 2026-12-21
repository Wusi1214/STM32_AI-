"""ioc parse 命令测试。"""

from __future__ import annotations

import json
from pathlib import Path

from app.cli import main

FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "ioc" / "stm32g431_basic" / "project.ioc"
)


def test_ioc_parse_text_summary(capsys) -> None:
    assert main(["ioc", "parse", str(FIXTURE)]) == 0

    captured = capsys.readouterr()
    assert "STM32G431CBTx" in captured.out
    assert "解析状态：PARTIAL" in captured.out
    assert "HW014" in captured.out


def test_ioc_parse_json_output(capsys) -> None:
    assert main(["ioc", "parse", str(FIXTURE), "--format", "json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload["mcu"]["name"] == "STM32G431CBTx"
    assert payload["source"]["parser_version"] == "0.7.0"
    assert payload["peripherals"][0]["name"] == "USART1"


def test_ioc_parse_writes_output_file(tmp_path: Path, capsys) -> None:
    target = tmp_path / "reports" / "hardware_resource_map.json"

    assert main(["ioc", "parse", str(FIXTURE), "--output", str(target)]) == 0

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0"
    assert "资源映射已写入" in capsys.readouterr().out


def test_ioc_parse_missing_file_returns_one(tmp_path: Path, capsys) -> None:
    assert main(["ioc", "parse", str(tmp_path / "missing.ioc")]) == 1

    assert "文件不存在" in capsys.readouterr().err


def test_ioc_parse_invalid_line_returns_one(tmp_path: Path, capsys) -> None:
    path = tmp_path / "bad.ioc"
    path.write_text("Mcu.Name=STM32G431CBTx\nbroken line\n", encoding="utf-8")

    assert main(["ioc", "parse", str(path)]) == 1

    assert "无法解析的行" in capsys.readouterr().out
