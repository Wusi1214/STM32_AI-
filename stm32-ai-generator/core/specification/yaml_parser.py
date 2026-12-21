"""YAML 语法解析：保留原始位置信息并检测重复键（CFG001）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import yaml


class YamlParseError(Exception):
    def __init__(self, message: str, line: int | None, column: int | None) -> None:
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column


@dataclass(frozen=True)
class ParsedYaml:
    data: Any
    text: str
    sha256: str
    locations: dict[str, tuple[int, int]]


class _StrictSafeLoader(yaml.SafeLoader):
    """标准 SafeLoader 之上增加重复键检测。"""

    def construct_mapping(self, node: Any, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, yaml.MappingNode):
            raise yaml.constructor.ConstructorError(
                None,
                None,
                f"expected a mapping node, but found {node.id}",
                node.start_mark,
            )

        self.flatten_mapping(node)
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                hash(key)
            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found unhashable key: {exc}",
                    key_node.start_mark,
                ) from exc
            if key in mapping:
                raise yaml.constructor.ConstructorError(
                    None,
                    None,
                    f"duplicate key: {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def parse_yaml(text: str, sha256: str = "") -> ParsedYaml:
    try:
        data = yaml.load(text, Loader=_StrictSafeLoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
        message = getattr(exc, "problem", None) or str(exc)
        line = mark.line + 1 if mark is not None else None
        column = mark.column + 1 if mark is not None else None
        raise YamlParseError(message, line, column) from exc

    return ParsedYaml(
        data=data,
        text=text,
        sha256=sha256,
        locations=build_location_index(text),
    )


def build_location_index(text: str) -> dict[str, tuple[int, int]]:
    """建立 YAML 路径到 (行, 列) 的索引，用于定位 Schema 错误。"""

    index: dict[str, tuple[int, int]] = {}
    try:
        root = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        return index
    if root is not None:
        _walk_node(root, "", index)
    return index


def _walk_node(
    node: Any,
    path: str,
    index: dict[str, tuple[int, int]],
    mark: Any = None,
) -> None:
    start = mark if mark is not None else node.start_mark
    index[path] = (start.line + 1, start.column + 1)

    if isinstance(node, yaml.MappingNode):
        for key_node, value_node in node.value:
            key = key_node.value if isinstance(key_node, yaml.ScalarNode) else str(key_node.id)
            child = f"{path}.{key}" if path else str(key)
            _walk_node(value_node, child, index, key_node.start_mark)
    elif isinstance(node, yaml.SequenceNode):
        for position, item in enumerate(node.value):
            _walk_node(item, f"{path}[{position}]", index)


def format_path(parts: list[Any] | tuple[Any, ...]) -> str:
    text = ""
    for part in parts:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text = f"{text}.{part}" if text else str(part)
    return text


def lookup_location(
    index: dict[str, tuple[int, int]], path: str
) -> tuple[int, int]:
    candidates = [path]
    current = path
    while current:
        if current.endswith("]"):
            current = current[: current.rfind("[")]
        elif "." in current:
            current = current.rsplit(".", 1)[0]
        else:
            current = ""
        candidates.append(current)

    for candidate in candidates:
        if candidate in index:
            return index[candidate]
    return (1, 1)
