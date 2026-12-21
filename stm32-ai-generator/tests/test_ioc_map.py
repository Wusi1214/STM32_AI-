"""ioc map 命令测试。"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from app.cli import main

FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "ioc" / "stm32g431_basic" / "project.ioc"
)


def test_map_defaults_to_yaml(capsys) -> None:
    assert main(["ioc", "map", str(FIXTURE)]) == 0

    payload = yaml.safe_load(capsys.readouterr().out)

    assert payload["schema_version"] == "1.0"
    assert payload["mcu"]["name"] == "STM32G431CBTx"
    assert len(payload["pins"]) == 3
    assert payload["clocks"]["system_clock_hz"] == 170000000


def test_map_json_format(capsys) -> None:
    assert main(["ioc", "map", str(FIXTURE), "--format", "json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload["peripherals"][0]["name"] == "USART1"
    assert payload["dma"][0]["direction"] == "PERIPHERAL_TO_MEMORY"


def test_map_writes_output_file(tmp_path: Path, capsys) -> None:
    target = tmp_path / "reports" / "hardware_resource_map.yaml"

    assert main(["ioc", "map", str(FIXTURE), "--output", str(target)]) == 0

    payload = yaml.safe_load(target.read_text(encoding="utf-8"))
    assert payload["source"]["parse_status"] == "PARTIAL"

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "资源映射已写入" in captured.err


def test_map_invalid_line_returns_one(tmp_path: Path) -> None:
    path = tmp_path / "bad.ioc"
    path.write_text("Mcu.Name=STM32G431CBTx\nbroken line\n", encoding="utf-8")

    assert main(["ioc", "map", str(path)]) == 1
