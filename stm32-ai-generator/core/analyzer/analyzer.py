"""语义与架构分析（M2）。

覆盖规则：
- CFG005 名称重复
- CFG006 引用不存在（模块 / 硬件资源 / 类型 / 队列 / 事件 / 计时器 / DMA / 中断 / 驱动绑定）
- ARC001 反向分层依赖
- ARC002 循环依赖
- ARC004 模块层与类型不匹配
- RT004 队列缺少生产者 / 消费者
- RT005 Task trigger 引用无效
- RT006 延迟回调未声明 isr 上下文
- RT007 共享总线缺少互斥量
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from core.analyzer.graph import DependencyGraph
from core.diagnostics import Diagnostic, Location, Severity, Status
from core.specification.yaml_parser import lookup_location

BUILTIN_TYPES = {
    "void",
    "char",
    "short",
    "int",
    "long",
    "float",
    "double",
    "signed",
    "unsigned",
    "bool",
    "_Bool",
    "size_t",
    "ssize_t",
    "ptrdiff_t",
    "uint8_t",
    "uint16_t",
    "uint32_t",
    "uint64_t",
    "int8_t",
    "int16_t",
    "int32_t",
    "int64_t",
    "const",
    "volatile",
    "static",
    "extern",
    "struct",
    "enum",
    "union",
    "NULL",
}

LAYER_RANK = {"BSP": 1, "Driver": 2, "Service": 3, "Application": 4}
EXPECTED_TYPE = {
    "BSP": "peripheral",
    "Driver": "device",
    "Service": "service",
    "Application": "application",
}
EXTERNAL_NODE_SUFFIXES = ("_ISR", "_IRQn", "_IRQHandler", "_DMA")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class AnalysisResult:
    diagnostics: list[Diagnostic] = field(default_factory=list)
    graph: DependencyGraph = field(default_factory=DependencyGraph)
    checks: dict[str, Status] = field(default_factory=dict)


def analyze_project(
    data: Any,
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> AnalysisResult:
    result = AnalysisResult()
    if not isinstance(data, dict):
        result.checks = {
            "semantic": Status.NOT_RUN,
            "architecture": Status.NOT_RUN,
            "runtime": Status.NOT_RUN,
        }
        return result

    _check_duplicates(result, data, file_path, locations)
    _check_references(result, data, file_path, locations)

    result.graph = _build_graph(data)
    _check_architecture(result, data, file_path, locations)
    _check_cycles(result, data, file_path, locations)
    _check_runtime(result, data, file_path, locations)

    result.checks = {
        "semantic": _stage_status(result, ("CFG",)),
        "architecture": _stage_status(result, ("ARC",)),
        "runtime": _stage_status(result, ("RT",)),
    }
    return result


def _stage_status(result: AnalysisResult, prefixes: tuple[str, ...]) -> Status:
    matched = [
        item for item in result.diagnostics if item.rule_id.startswith(prefixes)
    ]
    return Status.FAIL if matched else Status.PASS


def _items(data: dict[str, Any], section: str) -> list[Any]:
    value = data.get(section)
    return value if isinstance(value, list) else []


def _index(data: dict[str, Any], section: str, key: str = "name") -> dict[str, int]:
    mapping: dict[str, int] = {}
    for position, item in enumerate(_items(data, section)):
        if isinstance(item, dict) and isinstance(item.get(key), str):
            mapping[item[key]] = position
    return mapping


def _location(file_path: str, locations: dict[str, tuple[int, int]], path: str) -> Location:
    line, column = lookup_location(locations, path)
    return Location(file=file_path, line=line, column=column, path=path)


def _add(
    result: AnalysisResult,
    rule_id: str,
    severity: Severity,
    message: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    path: str,
    expected: str | None = None,
    actual: str | None = None,
    suggestion: str | None = None,
) -> None:
    result.diagnostics.append(
        Diagnostic(
            rule_id=rule_id,
            severity=severity,
            status=Status.FAIL,
            message=message,
            location=_location(file_path, locations, path),
            expected=expected,
            actual=actual,
            suggestion=suggestion,
        )
    )


def _check_duplicates(
    result: AnalysisResult,
    data: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    for section in (
        "types",
        "modules",
        "tasks",
        "queues",
        "events",
        "semaphores",
        "mutexes",
        "timers",
        "interrupts",
        "dma",
        "runtime_flows",
    ):
        _check_duplicate_entries(
            result, _items(data, section), section, file_path, locations, "name"
        )

    _check_duplicate_entries(
        result, _items(data, "drivers"), "drivers", file_path, locations, "instance"
    )

    hardware = data.get("hardware")
    if isinstance(hardware, dict):
        _check_duplicate_entries(
            result,
            hardware.get("peripherals") or [],
            "hardware.peripherals",
            file_path,
            locations,
            "name",
        )
        _check_duplicate_entries(
            result,
            hardware.get("gpio") or [],
            "hardware.gpio",
            file_path,
            locations,
            "name",
        )


def _check_duplicate_entries(
    result: AnalysisResult,
    items: Any,
    section_path: str,
    file_path: str,
    locations: dict[str, tuple[int, int]],
    key: str,
) -> None:
    seen: dict[str, int] = {}
    if not isinstance(items, list):
        return

    for position, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        name = item.get(key)
        if not isinstance(name, str):
            continue
        path = f"{section_path}[{position}].{key}"
        if name in seen:
            _add(
                result,
                "CFG005",
                Severity.ERROR,
                f"名称 '{name}' 重复（首次出现于 {section_path}[{seen[name]}]）",
                file_path,
                locations,
                path,
                expected="同一集合内名称唯一",
                actual=name,
            )
        else:
            seen[name] = position


def _check_references(
    result: AnalysisResult,
    data: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    modules = _items(data, "modules")
    module_index = _index(data, "modules")
    module_names = set(module_index)

    hardware = data.get("hardware") if isinstance(data.get("hardware"), dict) else {}
    peripheral_items = hardware.get("peripherals") or []
    gpio_items = hardware.get("gpio") or []
    peripheral_names = {
        item.get("name")
        for item in peripheral_items
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    gpio_names = {
        item.get("name")
        for item in gpio_items
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    hardware_names = peripheral_names | gpio_names
    instances = {
        item.get("cubemx_instance")
        for item in peripheral_items
        if isinstance(item, dict) and isinstance(item.get("cubemx_instance"), str)
    }

    queue_names = set(_index(data, "queues"))
    event_names = set(_index(data, "events"))
    timer_names = set(_index(data, "timers"))
    task_names = set(_index(data, "tasks"))
    mutex_names = set(_index(data, "mutexes"))
    type_names = set(_index(data, "types"))
    handler_names = {
        item.get("handler")
        for item in _items(data, "interrupts")
        if isinstance(item, dict) and isinstance(item.get("handler"), str)
    }

    declared_types = set(type_names)
    for module in modules:
        if not isinstance(module, dict):
            continue
        for callback in module.get("callback") or []:
            if isinstance(callback, dict) and isinstance(callback.get("typedef"), str):
                declared_types.add(callback["typedef"])

    def check_type(text: Any, path: str) -> None:
        if not isinstance(text, str):
            return
        for identifier in IDENTIFIER.findall(text):
            if identifier in BUILTIN_TYPES or identifier in declared_types:
                continue
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"引用了未定义的类型 '{identifier}'",
                file_path,
                locations,
                path,
                expected="在 types 或 callback.typedef 中声明",
                actual=identifier,
            )

    for mi, module in enumerate(modules):
        if not isinstance(module, dict):
            continue

        for di, dependency in enumerate(module.get("depends_on") or []):
            if dependency not in module_names:
                _add(
                    result,
                    "CFG006",
                    Severity.ERROR,
                    f"依赖了不存在的模块 '{dependency}'",
                    file_path,
                    locations,
                    f"modules[{mi}].depends_on[{di}]",
                )

        for hi, resource in enumerate(module.get("hardware") or []):
            if resource not in hardware_names:
                _add(
                    result,
                    "CFG006",
                    Severity.ERROR,
                    f"引用了未声明的硬件资源 '{resource}'",
                    file_path,
                    locations,
                    f"modules[{mi}].hardware[{hi}]",
                )

        for ai, api in enumerate(module.get("api") or []):
            if not isinstance(api, dict):
                continue
            returns = api.get("return")
            if isinstance(returns, dict):
                check_type(returns.get("type"), f"modules[{mi}].api[{ai}].return.type")
            for pi, parameter in enumerate(api.get("parameters") or []):
                if isinstance(parameter, dict):
                    check_type(
                        parameter.get("type"),
                        f"modules[{mi}].api[{ai}].parameters[{pi}].type",
                    )

        for ci, callback in enumerate(module.get("callback") or []):
            if not isinstance(callback, dict):
                continue
            for pi, parameter in enumerate(callback.get("parameters") or []):
                if isinstance(parameter, dict):
                    check_type(
                        parameter.get("type"),
                        f"modules[{mi}].callback[{ci}].parameters[{pi}].type",
                    )

    for qi, queue in enumerate(_items(data, "queues")):
        if not isinstance(queue, dict):
            continue
        item_type = queue.get("item_type")
        if isinstance(item_type, str):
            for identifier in IDENTIFIER.findall(item_type):
                if identifier in BUILTIN_TYPES or identifier in declared_types:
                    continue
                _add(
                    result,
                    "CFG006",
                    Severity.ERROR,
                    f"队列引用了未定义的类型 '{identifier}'",
                    file_path,
                    locations,
                    f"queues[{qi}].item_type",
                    actual=identifier,
                )

        for field_name in ("source", "destination"):
            for ri, reference in enumerate(queue.get(field_name) or []):
                if reference in module_names or reference in task_names:
                    continue
                _add(
                    result,
                    "CFG006",
                    Severity.ERROR,
                    f"队列 {field_name} 引用了不存在的模块或任务 '{reference}'",
                    file_path,
                    locations,
                    f"queues[{qi}].{field_name}[{ri}]",
                )

    for di, channel in enumerate(_items(data, "dma")):
        if not isinstance(channel, dict):
            continue
        peripheral = channel.get("peripheral")
        if peripheral not in peripheral_names:
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"DMA 引用了未声明的逻辑外设 '{peripheral}'",
                file_path,
                locations,
                f"dma[{di}].peripheral",
            )

    for ii, interrupt in enumerate(_items(data, "interrupts")):
        if not isinstance(interrupt, dict):
            continue
        source = interrupt.get("source")
        if source not in peripheral_names and source not in instances:
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"中断引用了未声明的外设 '{source}'",
                file_path,
                locations,
                f"interrupts[{ii}].source",
            )

    known_nodes = (
        module_names
        | queue_names
        | event_names
        | task_names
        | {name for name in handler_names if isinstance(name, str)}
    )
    for fi, flow in enumerate(_items(data, "runtime_flows")):
        if not isinstance(flow, dict):
            continue
        for ni, node in enumerate(flow.get("flow") or []):
            if not isinstance(node, str):
                continue
            if node in known_nodes or node.endswith(EXTERNAL_NODE_SUFFIXES):
                continue
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"运行时流引用了未知节点 '{node}'",
                file_path,
                locations,
                f"runtime_flows[{fi}].flow[{ni}]",
            )

    for di, driver in enumerate(_items(data, "drivers")):
        if not isinstance(driver, dict):
            continue
        bus = driver.get("bus") if isinstance(driver.get("bus"), dict) else {}
        resource = bus.get("logical_resource")
        if resource not in peripheral_names:
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"驱动总线引用了未声明的逻辑外设 '{resource}'",
                file_path,
                locations,
                f"drivers[{di}].bus.logical_resource",
            )

        module_name = driver.get("module")
        if module_name not in module_names:
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"驱动绑定了不存在的模块 '{module_name}'",
                file_path,
                locations,
                f"drivers[{di}].module",
            )

        pins = driver.get("pins") if isinstance(driver.get("pins"), dict) else {}
        for pin_key, pin_name in pins.items():
            if pin_name not in gpio_names:
                _add(
                    result,
                    "CFG006",
                    Severity.ERROR,
                    f"驱动引脚 '{pin_key}' 引用了未声明的 GPIO '{pin_name}'",
                    file_path,
                    locations,
                    f"drivers[{di}].pins.{pin_key}",
                )

        execution = driver.get("execution") if isinstance(driver.get("execution"), dict) else {}
        mutex = execution.get("mutex")
        if isinstance(mutex, str) and mutex not in mutex_names:
            _add(
                result,
                "CFG006",
                Severity.ERROR,
                f"驱动引用了未声明的互斥量 '{mutex}'",
                file_path,
                locations,
                f"drivers[{di}].execution.mutex",
            )


def _build_graph(data: dict[str, Any]) -> DependencyGraph:
    graph = DependencyGraph()
    modules = _items(data, "modules")

    for module in modules:
        if isinstance(module, dict) and isinstance(module.get("name"), str):
            graph.add_node(
                module["name"],
                layer=module.get("layer"),
                type=module.get("type"),
                enabled=module.get("enabled", True),
            )

    for module in modules:
        if not isinstance(module, dict) or not isinstance(module.get("name"), str):
            continue
        for dependency in module.get("depends_on") or []:
            if dependency in graph.nodes:
                graph.add_edge(module["name"], dependency)

    return graph


def _check_architecture(
    result: AnalysisResult,
    data: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    modules = _items(data, "modules")
    module_by_name = {
        module["name"]: module
        for module in modules
        if isinstance(module, dict) and isinstance(module.get("name"), str)
    }

    for mi, module in enumerate(modules):
        if not isinstance(module, dict):
            continue

        layer = module.get("layer")
        module_type = module.get("type")
        expected = EXPECTED_TYPE.get(layer)
        if expected and module_type != expected and module_type != "middleware":
            _add(
                result,
                "ARC004",
                Severity.ERROR,
                f"模块层与类型不匹配：layer={layer} 应为 type={expected}",
                file_path,
                locations,
                f"modules[{mi}].type",
                expected=expected,
                actual=module_type,
            )

        for di, dependency in enumerate(module.get("depends_on") or []):
            target = module_by_name.get(dependency)
            if not isinstance(target, dict):
                continue
            target_layer = target.get("layer")
            if layer not in LAYER_RANK or target_layer not in LAYER_RANK:
                continue
            if LAYER_RANK[layer] < LAYER_RANK[target_layer]:
                _add(
                    result,
                    "ARC001",
                    Severity.ERROR,
                    f"反向分层依赖：{layer} 不能依赖 {target_layer}",
                    file_path,
                    locations,
                    f"modules[{mi}].depends_on[{di}]",
                    expected="Application → Service → Driver → BSP",
                    actual=f"{layer} → {target_layer}",
                )


def _check_cycles(
    result: AnalysisResult,
    data: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    graph = _build_graph(data)
    module_index = _index(data, "modules")

    for cycle in graph.find_cycles():
        start = cycle[0]
        first = module_index.get(start)
        path = f"modules[{first}]" if first is not None else "modules"
        if first is not None:
            for di, dependency in enumerate(_items(data, "modules")[first].get("depends_on") or []):
                if dependency == cycle[1]:
                    path = f"modules[{first}].depends_on[{di}]"
                    break

        _add(
            result,
            "ARC002",
            Severity.ERROR,
            "存在循环依赖：" + " → ".join(cycle),
            file_path,
            locations,
            path,
            expected="依赖图必须是有向无环图",
            actual=" → ".join(cycle),
        )


def _check_runtime(
    result: AnalysisResult,
    data: dict[str, Any],
    file_path: str,
    locations: dict[str, tuple[int, int]],
) -> None:
    queue_names = set(_index(data, "queues"))
    event_names = set(_index(data, "events"))
    timer_names = set(_index(data, "timers"))
    task_names = set(_index(data, "tasks"))
    mutex_names = set(_index(data, "mutexes"))

    tasks = _items(data, "tasks")
    triggered_queues: set[str] = set()

    for ti, task in enumerate(tasks):
        if not isinstance(task, dict):
            continue
        trigger = task.get("trigger")
        if not isinstance(trigger, dict):
            continue

        trigger_type = trigger.get("type")
        source = trigger.get("source")
        if trigger_type == "none":
            continue
        if trigger_type not in ("queue", "event", "timer"):
            continue

        allowed = {
            "queue": queue_names,
            "event": event_names,
            "timer": timer_names,
        }[trigger_type]

        if not isinstance(source, str) or source not in allowed:
            _add(
                result,
                "RT005",
                Severity.ERROR,
                f"Task trigger 引用了无效的 {trigger_type} '{source}'",
                file_path,
                locations,
                f"tasks[{ti}].trigger.source",
            )
            continue
        if trigger_type == "queue":
            triggered_queues.add(source)

    for qi, queue in enumerate(_items(data, "queues")):
        if not isinstance(queue, dict):
            continue
        name = queue.get("name")

        if not queue.get("destination") and name not in triggered_queues:
            _add(
                result,
                "RT004",
                Severity.WARNING,
                f"队列 '{name}' 未声明消费者",
                file_path,
                locations,
                f"queues[{qi}].destination",
                expected="声明 destination 或被 task.trigger 引用",
            )

        if not queue.get("source"):
            _add(
                result,
                "RT004",
                Severity.WARNING,
                f"队列 '{name}' 未声明生产者",
                file_path,
                locations,
                f"queues[{qi}].source",
                expected="声明 source",
            )

    for mi, module in enumerate(_items(data, "modules")):
        if not isinstance(module, dict):
            continue
        for ci, callback in enumerate(module.get("callback") or []):
            if not isinstance(callback, dict):
                continue
            context = callback.get("context") or []
            if callback.get("deferred") is True and "isr" not in context:
                _add(
                    result,
                    "RT006",
                    Severity.ERROR,
                    "延迟回调必须声明 isr 上下文",
                    file_path,
                    locations,
                    f"modules[{mi}].callback[{ci}].context",
                    expected="[isr]",
                    actual=str(context),
                )

    for di, driver in enumerate(_items(data, "drivers")):
        if not isinstance(driver, dict):
            continue
        execution = driver.get("execution") if isinstance(driver.get("execution"), dict) else {}
        if execution.get("concurrency") != "external_mutex":
            continue
        mutex = execution.get("mutex")
        if not isinstance(mutex, str) or mutex not in mutex_names:
            _add(
                result,
                "RT007",
                Severity.WARNING,
                "驱动声明外部互斥但未绑定有效 mutex",
                file_path,
                locations,
                f"drivers[{di}].execution.mutex",
                expected="引用已声明的 mutex",
                actual=str(mutex),
            )
