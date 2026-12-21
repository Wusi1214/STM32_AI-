"""hardware validate / report 命令测试。"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from app.cli import main

IOC_TEXT = """\
MxCube.Version=6.10.0
Mcu.Name=STM32G431CBTx
Mcu.Package=LQFP48
PA9.Signal=USART1_TX
PA10.Signal=USART1_RX
PB5.Signal=GPIO_Output
USART1.Mode=Asynchronous
RCC.SYSCLKFreq_VALUE=170000000
NVIC.USART1_IRQn=true
Dma.USART1_RX.0.Instance=DMA1_Channel3
"""

PROJECT = {
    "spec_version": "0.7",
    "project": {
        "name": "Demo",
        "version": "0.1.0",
        "mcu": {
            "family": "STM32G4",
            "part_number": "STM32G431CBT6",
            "package": "LQFP48",
        },
        "toolchain": {"ide": "STM32CubeIDE", "language": "C", "standard": "C11"},
    },
    "hardware": {
        "peripherals": [
            {
                "name": "debug_uart",
                "type": "uart",
                "cubemx_instance": "USART1",
                "signals": {"tx": "PA9", "rx": "PA10"},
                "requirements": {"tx_required": True, "rx_required": True},
            }
        ],
        "gpio": [
            {"name": "led_status", "cubemx_pin": "PB5", "mode": "output"}
        ],
    },
    "modules": [
        {
            "name": "bsp_uart",
            "layer": "BSP",
            "type": "peripheral",
            "files": {"header": "bsp_uart.h", "source": "bsp_uart.c"},
            "hardware": ["debug_uart"],
        }
    ],
}


def _write(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project.yaml"
    project.write_text(
        yaml.safe_dump(PROJECT, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    ioc = tmp_path / "board.ioc"
    ioc.write_text(IOC_TEXT, encoding="utf-8")
    return project, ioc


def test_hardware_validate_success(tmp_path: Path, capsys) -> None:
    project, ioc = _write(tmp_path)

    assert main(["hardware", "validate", str(project), "--ioc", str(ioc)]) == 0

    captured = capsys.readouterr()
    assert "资源映射" in captured.out
    assert "结果：PASS" in captured.out


def test_hardware_validate_blocked_on_pin_mismatch(tmp_path: Path, capsys) -> None:
    project, ioc = _write(tmp_path)
    ioc.write_text(IOC_TEXT.replace("PA9.Signal=USART1_TX", "PA9.Signal=USART1_RX"), encoding="utf-8")

    assert main(["hardware", "validate", str(project), "--ioc", str(ioc)]) == 2

    assert "HW006" in capsys.readouterr().out


def test_hardware_validate_json_payload(tmp_path: Path, capsys) -> None:
    project, ioc = _write(tmp_path)

    assert (
        main(
            [
                "hardware",
                "validate",
                str(project),
                "--ioc",
                str(ioc),
                "--format",
                "json",
            ]
        )
        == 0
    )

    payload = json.loads(capsys.readouterr().out)

    assert payload["checks"]["hardware_mapping"] == "PASS"
    assert payload["mcu"] == "STM32G431CBT6"
    assert any(row["logical"] == "debug_uart" for row in payload["resources"])


def test_hardware_validate_without_ioc_reports_hw021(tmp_path: Path, capsys) -> None:
    project, _ = _write(tmp_path)

    assert main(["hardware", "validate", str(project)]) == 0

    assert "HW021" in capsys.readouterr().out


def test_hardware_report_writes_markdown(tmp_path: Path, capsys) -> None:
    project, ioc = _write(tmp_path)
    target = tmp_path / "reports" / "hardware.md"

    assert (
        main(
            [
                "hardware",
                "report",
                str(project),
                "--ioc",
                str(ioc),
                "--output",
                str(target),
            ]
        )
        == 0
    )

    text = target.read_text(encoding="utf-8")
    assert text.startswith("# 硬件资源验证报告")
    assert "| debug_uart | USART1 | Configured | PASS |" in text
    assert "报告已写入" in capsys.readouterr().out


def test_hardware_validate_strict_requires_verified_db(tmp_path: Path) -> None:
    project, ioc = _write(tmp_path)

    # 内置能力库为 COMMUNITY_SOURCE，严格模式下应返回 3
    assert (
        main(
            [
                "hardware",
                "validate",
                str(project),
                "--ioc",
                str(ioc),
                "--strict",
            ]
        )
        == 3
    )
