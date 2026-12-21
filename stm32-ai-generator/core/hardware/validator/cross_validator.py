"""project.yaml ↔ .ioc 交叉验证（HW001–HW021）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from core.diagnostics import Diagnostic, Location, Severity, Status
from core.hardware.database.interface import DeviceCapability, McuCapabilityProvider
from core.specification.yaml_parser import lookup_location

CANONICAL_TYPE = {
    "uart": "UART",
    "usart": "UART",
    "spi": "SPI",
    "i2c": "I2C",
    "can": "CAN",
    "fdcan": "CAN",
    "adc": "ADC",
    "timer": "TIMER",
    "tim": "TIMER",
    "pwm": "TIMER",
    "gpio": "GPIO",
    "usb": "USB",
    "eth": "ETHERNET",
    "ethernet": "ETHERNET",
}

MAPPING_RULES = {
    "HW001",
    "HW002",
    "HW003",
    "HW004",
    "HW005",
    "HW006",
    "HW007",
    "HW008",
    "HW009",
    "HW010",
    "HW011",
    "HW012",
    "HW019",
    "HW020",
}

STATE_RANK = {"PASS": 0, "NOT_RUN": 1, "WARNING": 2, "FAIL": 3}


@dataclass
class ResourceRow:
    logical: str
    resource: str
    ioc_status: str
    validation: str


@dataclass
class HardwareValidationResult:
    diagnostics: list[Diagnostic] = field(default_factory=list)
    checks: dict[str, Status] = field(default_factory=dict)
    resources: list[ResourceRow] = field(default_factory=list)
    mcu: str | None = None
    ioc_parse_status: str | None = None


def validate_hardware(
    data: dict[str, Any],
    hardware_map: dict[str, Any] | None,
    locations: dict[str, tuple[int, int]],
    file_path: str,
    provider: McuCapabilityProvider | None = None,
) -> HardwareValidationResult:
    result = HardwareValidationResult()
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    mcu = project.get("mcu") if isinstance(project.get("mcu"), dict) else {}
    result.mcu = mcu.get("part_number")
    part_number = mcu.get("part_number")

    if hardware_map is None:
        _add(
            result,
            "HW021",
            Severity.WARNING,
            Status.NOT_RUN,
            "未提供 .ioc 文件，硬件交叉验证未执行",
            file_path,
            locations,
            "project.mcu",
        )
        result.checks = {
            "ioc_parse": Status.NOT_RUN,
            "hardware_mapping": Status.NOT_RUN,
            "capability_db": Status.NOT_RUN,
            "pin_capability": Status.NOT_RUN,
        }
        result.resources = _rows(data, {}, set(), None)
        return result

    state: dict[str, str] = {}
    ioc_peripherals = {
        item["name"]: item
        for item in hardware_map.get("peripherals", [])
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    ioc_pins = {
        item["name"]: item
        for item in hardware_map.get("pins", [])
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    signal_pins = {
        item["signal"]: item["name"]
        for item in hardware_map.get("pins", [])
        if isinstance(item, dict) and item.get("signal")
    }
    dma_channels = hardware_map.get("dma", [])
    interrupts = hardware_map.get("interrupts", [])
    clocks = hardware_map.get("clocks", {})
    source = hardware_map.get("source", {})
    result.ioc_parse_status = source.get("parse_status")

    compatibility = source.get("compatibility")
    if compatibility == "UNSUPPORTED":
        _add(
            result,
            "HW016",
            Severity.ERROR,
            Status.PARTIAL,
            f"IOC 版本不受支持：{source.get('cubemx_version') or 'unknown'}",
            file_path,
            locations,
            "project.mcu.part_number",
        )
    elif compatibility == "UNKNOWN":
        _add(
            result,
            "HW016",
            Severity.WARNING,
            Status.PARTIAL,
            "IOC 未声明可识别的 CubeMX 版本",
            file_path,
            locations,
            "project.mcu.part_number",
        )

    device = provider.get_device(part_number) if provider and part_number else None
    if device is None:
        _add(
            result,
            "HW015",
            Severity.WARNING,
            Status.NOT_RUN,
            f"未找到 MCU 能力库条目：{part_number or 'unknown'}",
            file_path,
            locations,
            "project.mcu.part_number",
        )
    elif not device.official:
        # 非官方数据只做提示，不参与硬性判定
        pass

    _propagate_map_diagnostics(result, hardware_map)
    _check_identity(result, data, hardware_map, file_path, locations)

    ioc_instance_owner: dict[str, str] = {}
    ioc_pin_owner: dict[str, str] = {}

    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}

    for index, peripheral in enumerate(hardware.get("peripherals") or []):
        if not isinstance(peripheral, dict):
            continue

        logical = peripheral.get("name", f"peripheral_{index}")
        instance = peripheral.get("cubemx_instance")
        path = f"hardware.peripherals[{index}]"

        if instance in ioc_instance_owner and instance:
            _add(
                result,
                "HW020",
                Severity.ERROR,
                Status.FAIL,
                f"逻辑资源 '{ioc_instance_owner[instance]}' 与 '{logical}' "
                f"重复绑定 {instance}",
                file_path,
                locations,
                f"{path}.cubemx_instance",
                expected="每个物理实例只绑定一个逻辑资源",
                actual=instance,
                resource=logical,
                state=state,
            )
        elif instance:
            ioc_instance_owner[instance] = logical

        ioc = ioc_peripherals.get(instance) if isinstance(instance, str) else None
        if ioc is None:
            _add(
                result,
                "HW004",
                Severity.ERROR,
                Status.FAIL,
                f"外设 '{instance}' 存在但未在 .ioc 中配置",
                file_path,
                locations,
                f"{path}.cubemx_instance",
                expected="IOC 中已配置",
                actual="未配置",
                resource=logical,
                state=state,
            )
        else:
            _check_type(result, peripheral, ioc, logical, path, file_path, locations, state)

        signals = peripheral.get("signals")
        if not signals:
            _add(
                result,
                "HW018",
                Severity.WARNING,
                Status.PARTIAL,
                "未提供信号约束，无法校验引脚功能",
                file_path,
                locations,
                f"{path}.signals",
                expected="声明 tx/rx 等信号",
                resource=logical,
                state=state,
            )
        elif isinstance(signals, dict):
            _check_signals(
                result,
                signals,
                instance,
                ioc,
                ioc_pins,
                signal_pins,
                ioc_pin_owner,
                logical,
                path,
                file_path,
                locations,
                state,
            )

        _check_requirements(
            result,
            peripheral,
            instance,
            ioc,
            dma_channels,
            interrupts,
            clocks,
            logical,
            path,
            file_path,
            locations,
            state,
        )

    _check_gpio(
        result,
        data,
        ioc_pins,
        ioc_pin_owner,
        file_path,
        locations,
        state,
    )
    _check_capability(result, device, data, hardware_map, file_path, locations, state)
    _check_unreferenced(result, data, hardware_map, file_path, locations)

    result.checks = {
        "ioc_parse": _parse_status(source.get("parse_status")),
        "hardware_mapping": _mapping_status(result),
        "capability_db": (
            Status.PASS
            if device is not None and device.official
            else Status.PARTIAL
            if device is not None
            else Status.NOT_RUN
        ),
        "pin_capability": (
            Status.PASS
            if device is not None and device.official
            else Status.NOT_RUN
        ),
    }
    result.resources = _rows(data, ioc_peripherals, set(ioc_pins), state)
    return result


def _add(
    result: HardwareValidationResult,
    rule_id: str,
    severity: Severity,
    status: Status,
    message: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    path: str,
    expected: str | None = None,
    actual: str | None = None,
    resource: str | None = None,
    state: dict[str, str] | None = None,
) -> None:
    line, column = lookup_location(locations, path)
    result.diagnostics.append(
        Diagnostic(
            rule_id=rule_id,
            severity=severity,
            status=status,
            message=message,
            location=Location(file=file_path, line=line, column=column, path=path),
            expected=expected,
            actual=actual,
        )
    )
    if resource and state is not None:
        current = state.get(resource, "PASS")
        candidate = "FAIL" if severity is Severity.ERROR else "NOT_RUN" if status is Status.NOT_RUN else "WARNING"
        if STATE_RANK[candidate] > STATE_RANK[current]:
            state[resource] = candidate


def _propagate_map_diagnostics(
    result: HardwareValidationResult,
    hardware_map: dict[str, Any],
) -> None:
    ioc_file = hardware_map.get("source", {}).get("ioc_file", "project.ioc")
    for item in hardware_map.get("diagnostics", []):
        if item.get("rule_id") not in {"HW014", "HW017"}:
            continue
        line = item.get("line")
        result.diagnostics.append(
            Diagnostic(
                rule_id=item["rule_id"],
                severity=Severity(item["severity"]),
                status=Status(item["status"]),
                message=item["message"],
                location=Location(
                    file=ioc_file,
                    line=line,
                    column=None,
                    path=None,
                ),
            )
        )


def _same_mcu(yaml_name: str, ioc_name: str) -> bool:
    left = yaml_name.upper()
    right = ioc_name.upper()
    if left == right:
        return True
    if right.endswith("X") and left.startswith(right[:-1]):
        return True
    if left.endswith("X") and right.startswith(left[:-1]):
        return True
    return False


def _check_identity(
    result: HardwareValidationResult,
    data: dict[str, Any],
    hardware_map: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    mcu = project.get("mcu") if isinstance(project.get("mcu"), dict) else {}
    ioc_mcu = hardware_map.get("mcu", {})

    yaml_part = mcu.get("part_number")
    ioc_part = ioc_mcu.get("name")

    if not ioc_part:
        _add(
            result,
            "HW001",
            Severity.WARNING,
            Status.NOT_RUN,
            "IOC 未提供 MCU 型号，无法比对",
            file_path,
            locations,
            "project.mcu.part_number",
        )
    elif isinstance(yaml_part, str) and not _same_mcu(yaml_part, ioc_part):
        _add(
            result,
            "HW001",
            Severity.ERROR,
            Status.FAIL,
            "project.yaml 与 .ioc 的 MCU 型号不一致",
            file_path,
            locations,
            "project.mcu.part_number",
            expected=ioc_part,
            actual=yaml_part,
        )

    yaml_package = mcu.get("package")
    ioc_package = ioc_mcu.get("package")
    if yaml_package and ioc_package and yaml_package != ioc_package:
        _add(
            result,
            "HW002",
            Severity.ERROR,
            Status.FAIL,
            "project.yaml 与 .ioc 的封装不一致",
            file_path,
            locations,
            "project.mcu.package",
            expected=ioc_package,
            actual=yaml_package,
        )


def _check_type(
    result: HardwareValidationResult,
    peripheral: dict[str, Any],
    ioc: dict[str, Any],
    logical: str,
    path: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    state: dict[str, str],
) -> None:
    declared = peripheral.get("type")
    if not isinstance(declared, str):
        return
    expected = CANONICAL_TYPE.get(declared.lower())
    actual = ioc.get("type")
    if expected and actual and expected != actual:
        _add(
            result,
            "HW005",
            Severity.ERROR,
            Status.FAIL,
            f"外设类型不一致：project.yaml 声明 {declared}，IOC 为 {actual}",
            file_path,
            locations,
            f"{path}.type",
            expected=actual,
            actual=declared,
            resource=logical,
            state=state,
        )


def _check_signals(
    result: HardwareValidationResult,
    signals: dict[str, Any],
    instance: str | None,
    ioc: dict[str, Any] | None,
    ioc_pins: dict[str, dict[str, Any]],
    signal_pins: dict[str, str],
    pin_owner: dict[str, str],
    logical: str,
    path: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    state: dict[str, str],
) -> None:
    for role, pin in signals.items():
        if not isinstance(pin, str) or not instance:
            continue
        expected_signal = f"{instance}_{role.upper()}"
        actual_pin = signal_pins.get(expected_signal)

        if actual_pin is None:
            if pin in ioc_pins and ioc_pins[pin].get("signal"):
                _add(
                    result,
                    "HW006",
                    Severity.ERROR,
                    Status.FAIL,
                    f"引脚 {pin} 在 IOC 中承载 {ioc_pins[pin]['signal']}，期望 {expected_signal}",
                    file_path,
                    locations,
                    f"{path}.signals.{role}",
                    expected=expected_signal,
                    actual=ioc_pins[pin]["signal"],
                    resource=logical,
                    state=state,
                )
            else:
                _add(
                    result,
                    "HW007",
                    Severity.ERROR,
                    Status.FAIL,
                    f"IOC 中缺少信号 {expected_signal}",
                    file_path,
                    locations,
                    f"{path}.signals.{role}",
                    expected=expected_signal,
                    actual="未配置",
                    resource=logical,
                    state=state,
                )
        elif actual_pin != pin:
            _add(
                result,
                "HW006",
                Severity.ERROR,
                Status.FAIL,
                f"信号 {expected_signal} 的引脚不一致",
                file_path,
                locations,
                f"{path}.signals.{role}",
                expected=actual_pin,
                actual=pin,
                resource=logical,
                state=state,
            )

        owner = pin_owner.get(pin)
        if owner is not None and owner != logical:
            _add(
                result,
                "HW009",
                Severity.ERROR,
                Status.FAIL,
                f"引脚 {pin} 已被 '{owner}' 占用",
                file_path,
                locations,
                f"{path}.signals.{role}",
                expected="一个引脚只承载一个互斥功能",
                actual=pin,
                resource=logical,
                state=state,
            )
        else:
            pin_owner[pin] = logical


def _check_requirements(
    result: HardwareValidationResult,
    peripheral: dict[str, Any],
    instance: str | None,
    ioc: dict[str, Any] | None,
    dma_channels: list[Any],
    interrupts: list[Any],
    clocks: dict[str, Any],
    logical: str,
    path: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    state: dict[str, str],
) -> None:
    requirements = peripheral.get("requirements")
    if not isinstance(requirements, dict) or not instance:
        return

    signals = peripheral.get("signals")
    signal_roles = signals if isinstance(signals, dict) else {}
    ioc_signals = set(ioc.get("signals", [])) if isinstance(ioc, dict) else set()

    for role in ("tx", "rx"):
        if not requirements.get(f"{role}_required"):
            continue
        expected_signal = f"{instance}_{role.upper()}"
        if role in signal_roles or expected_signal in ioc_signals:
            continue
        _add(
            result,
            "HW007",
            Severity.ERROR,
            Status.FAIL,
            f"声明必需信号 {expected_signal}，但未在 project.yaml 或 IOC 中配置",
            file_path,
            locations,
            f"{path}.requirements.{role}_required",
            expected=expected_signal,
            actual="未配置",
            resource=logical,
            state=state,
        )

    if requirements.get("dma_required"):
        if not any(
            isinstance(item, dict) and item.get("peripheral") == instance
            for item in dma_channels
        ):
            _add(
                result,
                "HW010",
                Severity.ERROR,
                Status.FAIL,
                f"声明 DMA 需求，但 IOC 中 {instance} 没有 DMA 通道配置",
                file_path,
                locations,
                f"{path}.requirements.dma_required",
                expected="至少一个 DMA 通道",
                actual="未配置",
                resource=logical,
                state=state,
            )

    if requirements.get("nvic_required"):
        if not any(
            isinstance(item, dict)
            and item.get("peripheral") == instance
            and item.get("enabled") is True
            for item in interrupts
        ):
            _add(
                result,
                "HW011",
                Severity.ERROR,
                Status.FAIL,
                f"声明 NVIC 需求，但 IOC 中 {instance} 中断未启用",
                file_path,
                locations,
                f"{path}.requirements.nvic_required",
                expected="中断已启用",
                actual="未启用",
                resource=logical,
                state=state,
            )

    clock_requirement = requirements.get("clock")
    minimum = (
        clock_requirement.get("min_hz")
        if isinstance(clock_requirement, dict)
        else None
    )
    if isinstance(minimum, int):
        system_clock = clocks.get("system_clock_hz")
        if system_clock is None:
            _add(
                result,
                "HW012",
                Severity.WARNING,
                Status.NOT_RUN,
                "IOC 未提供系统时钟，无法校验时钟需求",
                file_path,
                locations,
                f"{path}.requirements.clock.min_hz",
                expected=f">= {minimum} Hz",
                actual="unknown",
                resource=logical,
                state=state,
            )
        elif system_clock < minimum:
            _add(
                result,
                "HW012",
                Severity.ERROR,
                Status.FAIL,
                "系统时钟低于模块声明的最低需求",
                file_path,
                locations,
                f"{path}.requirements.clock.min_hz",
                expected=f">= {minimum} Hz",
                actual=f"{system_clock} Hz",
                resource=logical,
                state=state,
            )


def _check_gpio(
    result: HardwareValidationResult,
    data: dict[str, Any],
    ioc_pins: dict[str, dict[str, Any]],
    pin_owner: dict[str, str],
    file_path: str,
    locations: dict[str, tuple[int, int]],
    state: dict[str, str],
) -> None:
    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}
    for index, gpio in enumerate(hardware.get("gpio") or []):
        if not isinstance(gpio, dict):
            continue
        logical = gpio.get("name", f"gpio_{index}")
        pin = _physical_pin(gpio)
        path = f"hardware.gpio[{index}]"

        if not pin:
            _add(
                result,
                "HW018",
                Severity.WARNING,
                Status.PARTIAL,
                "GPIO 未提供物理引脚",
                file_path,
                locations,
                path,
                expected="cubemx_pin",
                resource=logical,
                state=state,
            )
            continue

        ioc_pin = ioc_pins.get(pin)
        if ioc_pin is None:
            _add(
                result,
                "HW006",
                Severity.ERROR,
                Status.FAIL,
                f"GPIO 引脚 {pin} 未在 IOC 中配置",
                file_path,
                locations,
                f"{path}.cubemx_pin",
                expected="IOC 中已配置",
                actual=pin,
                resource=logical,
                state=state,
            )
        else:
            desired = str(gpio.get("mode") or "").lower()
            actual = str(ioc_pin.get("mode") or "").lower()
            if desired and actual and desired != actual:
                _add(
                    result,
                    "HW006",
                    Severity.ERROR,
                    Status.FAIL,
                    f"GPIO 模式不一致：声明 {desired}，IOC 为 {actual}",
                    file_path,
                    locations,
                    f"{path}.mode",
                    expected=actual,
                    actual=desired,
                    resource=logical,
                    state=state,
                )

        owner = pin_owner.get(pin)
        if owner is not None and owner != logical:
            _add(
                result,
                "HW009",
                Severity.ERROR,
                Status.FAIL,
                f"引脚 {pin} 已被 '{owner}' 占用",
                file_path,
                locations,
                f"{path}.cubemx_pin",
                resource=logical,
                state=state,
            )
        else:
            pin_owner[pin] = logical


def _physical_pin(gpio: dict[str, Any]) -> str | None:
    pin = gpio.get("cubemx_pin")
    if isinstance(pin, str):
        return pin
    port = gpio.get("port")
    legacy = gpio.get("pin")
    if isinstance(port, str) and isinstance(legacy, str):
        digits = legacy.replace("GPIO_PIN_", "").replace("GPIO_PIN", "")
        return f"{port.replace('GPIO', 'P')}{digits}"
    return None


def _check_capability(
    result: HardwareValidationResult,
    device: DeviceCapability | None,
    data: dict[str, Any],
    hardware_map: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
    state: dict[str, str],
) -> None:
    if device is None or not device.official:
        return

    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}
    for index, peripheral in enumerate(hardware.get("peripherals") or []):
        if not isinstance(peripheral, dict):
            continue
        logical = peripheral.get("name", f"peripheral_{index}")
        instance = peripheral.get("cubemx_instance")
        if instance and instance not in device.peripherals:
            _add(
                result,
                "HW003",
                Severity.ERROR,
                Status.FAIL,
                f"MCU 能力库中不存在外设实例 '{instance}'",
                file_path,
                locations,
                f"hardware.peripherals[{index}].cubemx_instance",
                resource=logical,
                state=state,
            )

        signals = peripheral.get("signals")
        if not isinstance(signals, dict):
            continue
        for role, pin in signals.items():
            if not isinstance(pin, str) or not isinstance(instance, str):
                continue
            capabilities = device.pin_capabilities.get(pin)
            expected_signal = f"{instance}_{role.upper()}"
            if capabilities is None:
                _add(
                    result,
                    "HW019",
                    Severity.ERROR,
                    Status.FAIL,
                    f"引脚 {pin} 不在 {device.package or device.name} 封装内",
                    file_path,
                    locations,
                    f"hardware.peripherals[{index}].signals.{role}",
                    actual=pin,
                    resource=logical,
                    state=state,
                )
            elif expected_signal not in capabilities:
                _add(
                    result,
                    "HW008",
                    Severity.ERROR,
                    Status.FAIL,
                    f"引脚 {pin} 不支持功能 {expected_signal}",
                    file_path,
                    locations,
                    f"hardware.peripherals[{index}].signals.{role}",
                    actual=", ".join(sorted(capabilities)) or "无",
                    resource=logical,
                    state=state,
                )

    for index, gpio in enumerate(hardware.get("gpio") or []):
        if not isinstance(gpio, dict):
            continue
        pin = _physical_pin(gpio)
        if not pin or pin in device.pin_capabilities:
            continue
        _add(
            result,
            "HW019",
            Severity.ERROR,
            Status.FAIL,
            f"引脚 {pin} 不在 {device.package or device.name} 封装内",
            file_path,
            locations,
            f"hardware.gpio[{index}].cubemx_pin",
            actual=pin,
            resource=gpio.get("name"),
            state=state,
        )


def _check_unreferenced(
    result: HardwareValidationResult,
    data: dict[str, Any],
    hardware_map: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}
    logical_to_instance = {
        item.get("name"): item.get("cubemx_instance")
        for item in hardware.get("peripherals") or []
        if isinstance(item, dict)
    }

    referenced_logical: set[str] = set(logical_to_instance)
    for module in data.get("modules") or []:
        if isinstance(module, dict):
            referenced_logical.update(module.get("hardware") or [])
    for driver in data.get("drivers") or []:
        if isinstance(driver, dict):
            bus = driver.get("bus") if isinstance(driver.get("bus"), dict) else {}
            if isinstance(bus.get("logical_resource"), str):
                referenced_logical.add(bus["logical_resource"])

    referenced_instances = {
        logical_to_instance[name]
        for name in referenced_logical
        if name in logical_to_instance and logical_to_instance[name]
    }

    for index, peripheral in enumerate(hardware_map.get("peripherals", [])):
        name = peripheral.get("name") if isinstance(peripheral, dict) else None
        if not name or name not in referenced_instances:
            result.diagnostics.append(
                Diagnostic(
                    rule_id="HW013",
                    severity=Severity.INFO,
                    status=Status.PASS,
                    message=f"IOC 外设 '{name}' 未被 project.yaml 引用",
                    location=Location(
                        file=hardware_map.get("source", {}).get("ioc_file", "project.ioc"),
                        line=None,
                        column=None,
                        path=None,
                    ),
                )
            )


def _parse_status(value: str | None) -> Status:
    return {
        "CONFIRMED": Status.PASS,
        "PARTIAL": Status.PARTIAL,
        "UNKNOWN": Status.NOT_RUN,
        "INVALID": Status.FAIL,
        "UNSUPPORTED": Status.FAIL,
    }.get(value or "", Status.NOT_RUN)


def _mapping_status(result: HardwareValidationResult) -> Status:
    matched = [
        item
        for item in result.diagnostics
        if item.rule_id in MAPPING_RULES or item.rule_id in {"HW013", "HW014", "HW015", "HW016", "HW017"}
    ]
    if any(
        item.rule_id in MAPPING_RULES
        and item.severity is Severity.ERROR
        and item.status is Status.FAIL
        for item in matched
    ):
        return Status.FAIL
    if any(item.status is Status.NOT_RUN for item in matched):
        return Status.PARTIAL
    return Status.PASS


def _rows(
    data: dict[str, Any],
    ioc_peripherals: dict[str, dict[str, Any]],
    ioc_pin_names: set[str],
    state: dict[str, str] | None,
) -> list[ResourceRow]:
    rows: list[ResourceRow] = []
    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}

    for item in hardware.get("peripherals") or []:
        if not isinstance(item, dict):
            continue
        logical = item.get("name", "peripheral")
        resource = item.get("cubemx_instance") or "-"
        configured = resource in ioc_peripherals
        rows.append(
            ResourceRow(
                logical=logical,
                resource=resource,
                ioc_status="Configured" if configured else "Not configured",
                validation=(state or {}).get(logical, "NOT_RUN" if state is None else "PASS"),
            )
        )

    for item in hardware.get("gpio") or []:
        if not isinstance(item, dict):
            continue
        logical = item.get("name", "gpio")
        pin = _physical_pin(item) or "-"
        rows.append(
            ResourceRow(
                logical=logical,
                resource=pin,
                ioc_status="Configured" if pin in ioc_pin_names else "Not configured",
                validation=(state or {}).get(logical, "NOT_RUN" if state is None else "PASS"),
            )
        )
    return sorted(rows, key=lambda row: row.logical)
