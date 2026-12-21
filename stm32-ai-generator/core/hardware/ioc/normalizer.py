"""RawIOCConfig → Hardware Resource Map（规范 5.5）。

原则：只输出 `.ioc` 中可直接观察到的信息；无法确认的字段保持 null 并降级状态。
"""

from __future__ import annotations

import re
from typing import Any

from core.hardware.ioc.models import ParseStatus, RawIOCConfig
from core.hardware.ioc.version import classify, detect_version

PIN_KEY = re.compile(r"^(P[A-Z]\d{1,2})\.([A-Za-z0-9_]+)$")
INSTANCE_MODE_KEY = re.compile(r"^([A-Z][A-Z0-9_]*)\.Mode$")
DMA_KEY = re.compile(r"^Dma\.([A-Za-z0-9_]+)\.(\d+)\.(Instance|Direction|Mode|Priority)$")
NVIC_KEY = re.compile(r"^NVIC\.([A-Za-z0-9_]+?)(?:\.(Priority|SubPriority))?$")
FAMILY_PATTERN = re.compile(r"^STM32([A-Z])(\d)")
PERIPHERAL_FAMILY = re.compile(r"^([A-Z]+)")

NON_PERIPHERAL_BLOCKS = {"RCC", "NVIC", "Dma", "Mcu", "VP", "ProjectManager", "MxCube", "IOC"}
METADATA_PREFIXES = (
    "Mcu.",
    "MxCube.",
    "ProjectManager.",
    "IOC.",
    "VP_",
    "board",
    "Boards",
    "KeepUserPlacement",
)

TYPE_BY_PREFIX = {
    "USART": "UART",
    "UART": "UART",
    "LPUART": "UART",
    "SPI": "SPI",
    "I2C": "I2C",
    "FDCAN": "CAN",
    "CAN": "CAN",
    "ADC": "ADC",
    "TIM": "TIMER",
    "GPIO": "GPIO",
    "USB": "USB",
    "ETH": "ETHERNET",
}

DIRECTION_MAP = {
    "DMA_PERIPH_TO_MEMORY": "PERIPHERAL_TO_MEMORY",
    "DMA_MEMORY_TO_PERIPH": "MEMORY_TO_PERIPHERAL",
    "DMA_MEMORY_TO_MEMORY": "MEMORY_TO_MEMORY",
}

MODE_MAP = {"DMA_CIRCULAR": "CIRCULAR", "DMA_NORMAL": "NORMAL"}


def normalize_ioc(raw: RawIOCConfig, parser_version: str) -> dict[str, Any]:
    index = raw.index
    version = detect_version(index)
    compatibility = classify(version)

    pins = _pins(index)
    peripherals = _peripherals(index, pins)
    clocks = _clocks(index)
    dma = _dma(index)
    interrupts = _interrupts(index)
    unrecognized = sorted(key for key in index if not _is_recognized(key))
    diagnostics = _diagnostics(raw, unrecognized, version, compatibility)

    return {
        "schema_version": "1.0",
        "source": {
            "ioc_file": raw.path.name,
            "ioc_sha256": raw.sha256,
            "cubemx_version": version,
            "compatibility": compatibility,
            "parser_version": parser_version,
            "rule_set_version": "1.0",
            "parse_status": _parse_status(raw, unrecognized, version).value,
        },
        "mcu": _mcu(index),
        "pins": pins,
        "peripherals": peripherals,
        "clocks": clocks,
        "dma": dma,
        "interrupts": interrupts,
        "constraints": [],
        "diagnostics": diagnostics,
        "unrecognized_keys": unrecognized,
    }


def _int_value(value: str | None) -> int | None:
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _parse_status(
    raw: RawIOCConfig,
    unrecognized: list[str],
    version: str | None,
) -> ParseStatus:
    if not raw.entries:
        return ParseStatus.INVALID
    if raw.issues or raw.duplicates or unrecognized or version is None:
        return ParseStatus.PARTIAL
    return ParseStatus.CONFIRMED


def _mcu(index: dict[str, str]) -> dict[str, Any]:
    name = index.get("Mcu.Name") or index.get("ProjectManager.DeviceId")
    package = index.get("Mcu.Package")

    match = FAMILY_PATTERN.match(name) if name else None
    family = f"STM32{match.group(1)}{match.group(2)}" if match else None

    if name and package:
        status = ParseStatus.CONFIRMED
    elif name:
        status = ParseStatus.PARTIAL
    else:
        status = ParseStatus.UNKNOWN

    return {
        "name": name,
        "family": family,
        "package": package,
        "status": status.value,
    }


def _pins(index: dict[str, str]) -> list[dict[str, Any]]:
    fields_by_pin: dict[str, dict[str, str]] = {}
    for key, value in index.items():
        match = PIN_KEY.match(key)
        if not match:
            continue
        pin, field = match.groups()
        fields_by_pin.setdefault(pin, {})[field] = value

    pins: list[dict[str, Any]] = []
    for name in sorted(fields_by_pin):
        fields = fields_by_pin[name]
        signal = fields.get("Signal")
        mode = _pin_mode(signal) if signal else None
        if mode is None and fields.get("Mode"):
            mode = fields["Mode"]

        pins.append(
            {
                "name": name,
                "mode": mode,
                "signal": signal,
                "peripheral": _peripheral_from_signal(signal),
                "alternate_function": None,
                "pull": fields.get("Pull"),
                "speed": fields.get("Speed"),
                "source_key": f"{name}.Signal" if signal else None,
                "status": (
                    ParseStatus.CONFIRMED.value
                    if signal
                    else ParseStatus.PARTIAL.value
                ),
            }
        )
    return pins


def _pin_mode(signal: str) -> str | None:
    if signal.startswith("GPIO_"):
        suffix = signal[5:].lower()
        return suffix if suffix in {"output", "input", "analog"} else None
    return "AlternateFunction"


def _peripheral_from_signal(signal: str | None) -> str | None:
    if not signal or signal.startswith("GPIO_"):
        return None
    token = signal.split("_", 1)[0]
    return token or None


def _peripheral_type(name: str) -> str | None:
    match = PERIPHERAL_FAMILY.match(name)
    if not match:
        return None
    return TYPE_BY_PREFIX.get(match.group(1))


def _new_peripheral(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "type": _peripheral_type(name),
        "enabled": True,
        "mode": None,
        "signals": [],
        "pins": [],
        "clock_domain": None,
        "status": ParseStatus.PARTIAL.value,
    }


def _peripherals(
    index: dict[str, str],
    pins: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    aggregated: dict[str, dict[str, Any]] = {}

    for pin in pins:
        name = pin["peripheral"]
        if not name:
            continue
        entry = aggregated.setdefault(name, _new_peripheral(name))
        entry["signals"].append(pin["signal"])
        entry["pins"].append(pin["name"])
        entry["status"] = ParseStatus.CONFIRMED.value

    for key, value in index.items():
        match = INSTANCE_MODE_KEY.match(key)
        if not match:
            continue
        name = match.group(1)
        if name in NON_PERIPHERAL_BLOCKS:
            continue
        entry = aggregated.setdefault(name, _new_peripheral(name))
        entry["mode"] = value or None
        entry["enabled"] = True

    result: list[dict[str, Any]] = []
    for name in sorted(aggregated):
        entry = aggregated[name]
        entry["signals"].sort()
        result.append(entry)
    return result


def _clocks(index: dict[str, str]) -> dict[str, Any]:
    system_clock = _int_value(index.get("RCC.SYSCLKFreq_VALUE"))
    source = index.get("RCC.PLLSourceVirtual") or index.get("RCC.SYSCLKSource")

    frequency: int | None = None
    if source:
        if "HSE" in source.upper():
            frequency = _int_value(index.get("RCC.HSE_VALUE"))
        elif "HSI" in source.upper():
            frequency = _int_value(index.get("RCC.HSI_VALUE"))

    pll_dividers = ("RCC.PLLM", "RCC.PLLN", "RCC.PLLP", "RCC.PLLQ", "RCC.PLLR")
    has_pll = any(key in index for key in pll_dividers)

    return {
        "status": (
            ParseStatus.CONFIRMED.value
            if system_clock is not None
            else ParseStatus.PARTIAL.value
        ),
        "system_clock_hz": system_clock,
        "hclk_hz": _int_value(index.get("RCC.HCLKFreq_Value")),
        "pclk1_hz": _int_value(index.get("RCC.PCLK1Freq_Value")),
        "pclk2_hz": _int_value(index.get("RCC.PCLK2Freq_Value")),
        "oscillator": {"source": source, "frequency_hz": frequency},
        "pll": {
            "enabled": True if has_pll else None,
            "source": index.get("RCC.PLLSourceVirtual"),
            "m": _int_value(index.get("RCC.PLLM")),
            "n": _int_value(index.get("RCC.PLLN")),
            "p": _int_value(index.get("RCC.PLLP")),
            "q": _int_value(index.get("RCC.PLLQ")),
            "r": _int_value(index.get("RCC.PLLR")),
        },
    }


def _dma(index: dict[str, str]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, int], dict[str, str]] = {}
    for key, value in index.items():
        match = DMA_KEY.match(key)
        if not match:
            continue
        request, channel, field = match.groups()
        groups.setdefault((request, int(channel)), {})[field] = value

    result: list[dict[str, Any]] = []
    for (request, channel), fields in sorted(groups.items()):
        instance = fields.get("Instance")
        direction = fields.get("Direction")
        mode = fields.get("Mode")
        result.append(
            {
                "name": instance or f"DMA_{request}_{channel}",
                "request": request,
                "peripheral": request.split("_", 1)[0] or None,
                "direction": DIRECTION_MAP.get(direction) if direction else None,
                "mode": MODE_MAP.get(mode) if mode else None,
                "priority": fields.get("Priority"),
                "status": (
                    ParseStatus.PARTIAL.value
                    if instance
                    else ParseStatus.UNKNOWN.value
                ),
            }
        )
    return result


def _interrupts(index: dict[str, str]) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for key, value in index.items():
        match = NVIC_KEY.match(key)
        if not match:
            continue
        name, field = match.groups()
        entry = groups.setdefault(
            name,
            {"enabled": None, "preemption_priority": None, "subpriority": None},
        )
        if field is None:
            if value.lower() in {"true", "false"}:
                entry["enabled"] = value.lower() == "true"
        elif field == "Priority":
            entry["preemption_priority"] = _int_value(value)
        else:
            entry["subpriority"] = _int_value(value)

    result: list[dict[str, Any]] = []
    for name in sorted(groups):
        entry = groups[name]
        result.append(
            {
                "name": name,
                "peripheral": _irq_peripheral(name),
                "enabled": entry["enabled"],
                "preemption_priority": entry["preemption_priority"],
                "subpriority": entry["subpriority"],
                "handler_name": None,
                "status": ParseStatus.PARTIAL.value,
            }
        )
    return result


def _irq_peripheral(name: str) -> str | None:
    token = name[:-5] if name.endswith("_IRQn") else name
    token = token[:-4] if token.endswith("_IRQ") else token
    return token or None


def _is_recognized(key: str) -> bool:
    if key.startswith(METADATA_PREFIXES):
        return True
    if PIN_KEY.match(key):
        return True
    if key.startswith(("RCC.", "NVIC.", "Dma.")):
        return True
    return bool(re.match(r"^[A-Z][A-Z0-9_]*\.[A-Za-z0-9_.]+$", key))


def _diagnostics(
    raw: RawIOCConfig,
    unrecognized: list[str],
    version: str | None,
    compatibility: str,
) -> list[dict[str, Any]]:
    diagnostics: list[dict[str, Any]] = []

    for issue in raw.issues:
        diagnostics.append(
            {
                "rule_id": "HW017",
                "severity": "WARNING",
                "status": "FAIL",
                "message": f"无法解析的行：{issue.message}",
                "key": None,
                "line": issue.line,
            }
        )

    for key, first_line, duplicate_line in raw.duplicates:
        diagnostics.append(
            {
                "rule_id": "HW017",
                "severity": "WARNING",
                "status": "FAIL",
                "message": f"重复键 '{key}'（首次出现于第 {first_line} 行）",
                "key": key,
                "line": duplicate_line,
            }
        )

    if unrecognized:
        diagnostics.append(
            {
                "rule_id": "HW014",
                "severity": "WARNING",
                "status": "PARTIAL",
                "message": f"存在 {len(unrecognized)} 个未识别字段",
                "key": None,
                "line": None,
            }
        )

    if compatibility == "UNSUPPORTED":
        diagnostics.append(
            {
                "rule_id": "HW016",
                "severity": "ERROR",
                "status": "PARTIAL",
                "message": f"IOC 版本 {version} 不受支持",
                "key": None,
                "line": None,
            }
        )

    return diagnostics
