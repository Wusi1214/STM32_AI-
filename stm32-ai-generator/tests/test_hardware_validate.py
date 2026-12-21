"""硬件交叉验证规则测试（M5）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.diagnostics import Severity, Status
from core.hardware.database.interface import DeviceCapability
from core.hardware.database.registry import JsonCapabilityRegistry
from core.hardware.ioc.loader import load_ioc
from core.hardware.ioc.normalizer import normalize_ioc
from core.hardware.ioc.parser import parse_ioc
from core.hardware.validator.cross_validator import validate_hardware
from core.paths import DEFAULT_MCU_DATABASE
from core.project.loader import load_project
from core.specification.validator import validate_project_source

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
NVIC.USART1_IRQn.Priority=1
Dma.USART1_RX.0.Instance=DMA1_Channel3
Dma.USART1_RX.0.Direction=DMA_PERIPH_TO_MEMORY
Dma.USART1_RX.0.Mode=DMA_CIRCULAR
"""


def _project(
    peripheral_overrides: dict[str, Any] | None = None,
    gpio: dict[str, Any] | None = None,
) -> dict[str, Any]:
    peripheral: dict[str, Any] = {
        "name": "debug_uart",
        "type": "uart",
        "cubemx_instance": "USART1",
        "signals": {"tx": "PA9", "rx": "PA10"},
        "requirements": {
            "tx_required": True,
            "rx_required": True,
            "dma_required": True,
            "nvic_required": True,
            "clock": {"min_hz": 8000000},
        },
    }
    if peripheral_overrides:
        peripheral.update(peripheral_overrides)

    return {
        "spec_version": "0.7",
        "project": {
            "name": "Demo",
            "version": "0.1.0",
            "mcu": {
                "family": "STM32G4",
                "part_number": "STM32G431CBT6",
                "package": "LQFP48",
            },
            "toolchain": {
                "ide": "STM32CubeIDE",
                "language": "C",
                "standard": "C11",
            },
        },
        "hardware": {
            "peripherals": [peripheral],
            "gpio": [gpio or {"name": "led_status", "cubemx_pin": "PB5", "mode": "output"}],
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


def _run(
    tmp_path: Path,
    data: dict[str, Any],
    ioc_text: str = IOC_TEXT,
    provider: Any = "default",
):
    project_path = tmp_path / "project.yaml"
    project_path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    spec = validate_project_source(load_project(project_path))
    assert spec.checks["schema"] is Status.PASS, [
        item.message for item in spec.diagnostics
    ]

    ioc_path = tmp_path / "board.ioc"
    ioc_path.write_text(ioc_text, encoding="utf-8")
    hardware_map = normalize_ioc(parse_ioc(load_ioc(ioc_path)), "0.7.0")

    if provider == "default":
        provider = JsonCapabilityRegistry.load(DEFAULT_MCU_DATABASE)

    return validate_hardware(
        spec.data,
        hardware_map,
        spec.locations,
        str(project_path),
        provider,
    )


def _rules(result) -> list[str]:
    return [item.rule_id for item in result.diagnostics]


def test_consistent_project_and_ioc_has_no_errors(tmp_path: Path) -> None:
    result = _run(tmp_path, _project())

    assert [item for item in result.diagnostics if item.severity is Severity.ERROR] == []
    assert result.checks["hardware_mapping"] is Status.PASS
    assert result.checks["ioc_parse"] is Status.PASS


def test_pin_mismatch_uses_hw006(tmp_path: Path) -> None:
    result = _run(tmp_path, _project({"signals": {"tx": "PA10", "rx": "PA9"}}))

    assert "HW006" in _rules(result)
    assert result.checks["hardware_mapping"] is Status.FAIL


def test_unconfigured_instance_uses_hw004(tmp_path: Path) -> None:
    result = _run(tmp_path, _project({"cubemx_instance": "USART2"}))

    assert "HW004" in _rules(result)


def test_type_mismatch_uses_hw005(tmp_path: Path) -> None:
    result = _run(tmp_path, _project({"type": "spi"}))

    assert "HW005" in _rules(result)


def test_dma_requirement_uses_hw010(tmp_path: Path) -> None:
    ioc_without_dma = "\n".join(
        line
        for line in IOC_TEXT.splitlines()
        if not line.startswith("Dma.")
    ) + "\n"

    result = _run(tmp_path, _project(), ioc_text=ioc_without_dma)

    assert "HW010" in _rules(result)


def test_duplicate_instance_binding_uses_hw020(tmp_path: Path) -> None:
    data = _project()
    data["hardware"]["peripherals"].append(
        {
            "name": "backup_uart",
            "type": "uart",
            "cubemx_instance": "USART1",
        }
    )

    result = _run(tmp_path, data)

    assert "HW020" in _rules(result)


def test_gpio_not_in_ioc_uses_hw006(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        _project(gpio={"name": "led_status", "cubemx_pin": "PB6", "mode": "output"}),
    )

    assert "HW006" in _rules(result)


def test_unreferenced_ioc_peripheral_uses_hw013(tmp_path: Path) -> None:
    result = _run(tmp_path, _project(), ioc_text=IOC_TEXT + "USART2.Mode=Asynchronous\n")

    assert "HW013" in _rules(result)
    info = [item for item in result.diagnostics if item.rule_id == "HW013"][0]
    assert info.severity is Severity.INFO


def test_missing_ioc_uses_hw021_and_not_run(tmp_path: Path) -> None:
    data = _project()
    project_path = tmp_path / "project.yaml"
    project_path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    spec = validate_project_source(load_project(project_path))

    result = validate_hardware(spec.data, None, spec.locations, str(project_path), None)

    assert "HW021" in _rules(result)
    assert result.checks["hardware_mapping"] is Status.NOT_RUN


def test_missing_capability_entry_uses_hw015(tmp_path: Path) -> None:
    result = _run(tmp_path, _project(), provider=JsonCapabilityRegistry(devices=()))

    assert "HW015" in _rules(result)
    assert result.checks["capability_db"] is Status.NOT_RUN


def test_unsupported_ioc_version_uses_hw016(tmp_path: Path) -> None:
    ioc = IOC_TEXT.replace("MxCube.Version=6.10.0", "MxCube.Version=4.27.0")

    result = _run(tmp_path, _project(), ioc_text=ioc)

    assert "HW016" in _rules(result)
    hw016 = [item for item in result.diagnostics if item.rule_id == "HW016"][0]
    assert hw016.severity is Severity.ERROR


def test_verified_capability_enables_hw008(tmp_path: Path) -> None:
    device = DeviceCapability(
        name="STM32G431CBTx",
        family="STM32G4",
        package="LQFP48",
        peripherals=("USART1", "GPIOB"),
        dma_requests=(),
        pin_capabilities={"PA9": ("USART1_TX",), "PA10": ("USART1_RX",)},
        trust="OFFICIAL_VERIFIED",
    )
    provider = JsonCapabilityRegistry(devices=(device,))

    result = _run(
        tmp_path,
        _project({"signals": {"tx": "PA9", "rx": "PA10"}}),
        provider=provider,
    )

    # PB5 不在能力库引脚表中 -> HW019，而非静默通过
    assert "HW019" in _rules(result)
