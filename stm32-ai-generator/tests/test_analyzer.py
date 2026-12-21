"""语义与架构分析规则测试（M2）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.analyzer.analyzer import AnalysisResult, analyze_project
from core.diagnostics import Status
from core.project.loader import load_project
from core.specification.validator import validate_project_source


def _base() -> dict[str, Any]:
    return {
        "spec_version": "0.7",
        "project": {
            "name": "Demo",
            "version": "0.1.0",
            "mcu": {"family": "STM32G4", "part_number": "STM32G431CBT6"},
            "toolchain": {"ide": "STM32CubeIDE", "language": "C", "standard": "C11"},
        },
        "hardware": {
            "peripherals": [
                {"name": "debug_uart", "type": "uart", "cubemx_instance": "USART1"}
            ],
            "gpio": [{"name": "led_status", "cubemx_pin": "PB5", "mode": "output"}],
        },
        "types": [
            {"name": "bsp_status_t", "kind": "enum", "values": ["OK", "ERROR"]}
        ],
        "modules": [
            {
                "name": "bsp_uart",
                "layer": "BSP",
                "type": "peripheral",
                "hardware": ["debug_uart"],
                "files": {"header": "bsp_uart.h", "source": "bsp_uart.c"},
                "api": [
                    {
                        "name": "init",
                        "return": {"type": "bsp_status_t"},
                        "context": ["task"],
                    }
                ],
            }
        ],
    }


def _module(name: str, layer: str, module_type: str, **extra: Any) -> dict[str, Any]:
    module = {
        "name": name,
        "layer": layer,
        "type": module_type,
        "files": {"header": f"{name}.h", "source": f"{name}.c"},
    }
    module.update(extra)
    return module


def _analyze(tmp_path: Path, data: dict[str, Any]) -> AnalysisResult:
    path = tmp_path / "project.yaml"
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    spec = validate_project_source(load_project(path))
    assert spec.checks["schema"] is Status.PASS, [
        item.message for item in spec.diagnostics
    ]
    return analyze_project(spec.data, str(path), spec.locations)


def _rule_ids(result: AnalysisResult) -> list[str]:
    return [item.rule_id for item in result.diagnostics]


def test_duplicate_module_name_uses_cfg005(tmp_path: Path) -> None:
    data = _base()
    data["modules"].append(_module("bsp_uart", "BSP", "peripheral"))

    result = _analyze(tmp_path, data)

    assert "CFG005" in _rule_ids(result)


def test_unknown_dependency_uses_cfg006(tmp_path: Path) -> None:
    data = _base()
    data["modules"][0]["depends_on"] = ["ghost"]

    result = _analyze(tmp_path, data)

    assert "CFG006" in _rule_ids(result)
    assert any("不存在的模块" in item.message for item in result.diagnostics)


def test_unknown_hardware_resource_uses_cfg006(tmp_path: Path) -> None:
    data = _base()
    data["modules"][0]["hardware"] = ["ghost_uart"]

    result = _analyze(tmp_path, data)

    assert "CFG006" in _rule_ids(result)
    assert any("硬件资源" in item.message for item in result.diagnostics)


def test_unknown_type_uses_cfg006(tmp_path: Path) -> None:
    data = _base()
    data["modules"][0]["api"][0]["parameters"] = [
        {"name": "value", "type": "ghost_t"}
    ]

    result = _analyze(tmp_path, data)

    assert "CFG006" in _rule_ids(result)
    assert any("未定义的类型" in item.message for item in result.diagnostics)


def test_reverse_layer_dependency_uses_arc001(tmp_path: Path) -> None:
    data = _base()
    data["modules"].append(
        _module("app_main", "Application", "application", depends_on=["bsp_uart"])
    )
    data["modules"].append(
        _module("bsp_extra", "BSP", "peripheral", depends_on=["app_main"])
    )

    result = _analyze(tmp_path, data)

    assert "ARC001" in _rule_ids(result)
    assert result.checks["architecture"] is Status.FAIL


def test_layer_type_mismatch_uses_arc004(tmp_path: Path) -> None:
    data = _base()
    data["modules"][0]["type"] = "service"

    result = _analyze(tmp_path, data)

    assert "ARC004" in _rule_ids(result)


def test_cycle_uses_arc002(tmp_path: Path) -> None:
    data = _base()
    data["modules"] = [
        _module("mod_a", "BSP", "peripheral", depends_on=["mod_b"]),
        _module("mod_b", "BSP", "peripheral", depends_on=["mod_a"]),
    ]

    result = _analyze(tmp_path, data)

    assert "ARC002" in _rule_ids(result)
    assert result.graph.find_cycles()
    assert result.graph.topological_order() is None


def test_queue_without_endpoints_uses_rt004(tmp_path: Path) -> None:
    data = _base()
    data["queues"] = [
        {"name": "can_queue", "item_type": "bsp_status_t", "length": 4}
    ]

    result = _analyze(tmp_path, data)

    assert _rule_ids(result).count("RT004") == 2
    assert result.checks["runtime"] is Status.FAIL


def test_invalid_trigger_uses_rt005(tmp_path: Path) -> None:
    data = _base()
    data["tasks"] = [
        {
            "name": "communication_task",
            "entry": "Communication_Task",
            "trigger": {"type": "queue", "source": "ghost_queue"},
        }
    ]

    result = _analyze(tmp_path, data)

    assert "RT005" in _rule_ids(result)


def test_deferred_callback_requires_isr_context(tmp_path: Path) -> None:
    data = _base()
    data["modules"][0]["callback"] = [
        {
            "name": "rx_callback",
            "typedef": "BSP_UART_RxCallback",
            "context": ["task"],
            "deferred": True,
        }
    ]

    result = _analyze(tmp_path, data)

    assert "RT006" in _rule_ids(result)


def test_external_mutex_without_mutex_uses_rt007(tmp_path: Path) -> None:
    data = _base()
    data["drivers"] = [
        {
            "instance": "external_flash",
            "template": "storage/w25q64",
            "version": "1.0.0",
            "module": "bsp_uart",
            "bus": {"type": "spi", "logical_resource": "debug_uart"},
            "execution": {"concurrency": "external_mutex", "mutex": "ghost_mutex"},
        }
    ]

    result = _analyze(tmp_path, data)

    assert "RT007" in _rule_ids(result)
