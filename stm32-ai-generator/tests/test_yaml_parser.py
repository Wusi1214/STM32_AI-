"""YAML 解析与定位测试。"""

from __future__ import annotations

import pytest

from core.specification.yaml_parser import (
    YamlParseError,
    build_location_index,
    format_path,
    lookup_location,
    parse_yaml,
)


def test_parse_valid_mapping_records_locations() -> None:
    text = "spec_version: '0.7'\nproject:\n  name: Demo\n"
    parsed = parse_yaml(text)

    assert parsed.data["project"]["name"] == "Demo"
    assert parsed.locations["project.name"] == (3, 3)


def test_syntax_error_reports_position() -> None:
    with pytest.raises(YamlParseError) as info:
        parse_yaml("project:\n  name: [unclosed\n")

    assert info.value.line is not None
    assert info.value.line >= 1


def test_duplicate_key_is_rejected() -> None:
    with pytest.raises(YamlParseError) as info:
        parse_yaml("a: 1\nb: 2\na: 3\n")

    assert "duplicate key" in info.value.message
    assert info.value.line == 3
    assert info.value.column == 1


def test_format_path() -> None:
    assert format_path(["modules", 0, "api", 1, "context"]) == "modules[0].api[1].context"
    assert format_path([]) == ""


def test_lookup_location_falls_back_to_parent() -> None:
    index = build_location_index(
        "modules:\n"
        "  - name: a\n"
        "    api:\n"
        "      - name: init\n"
    )

    assert lookup_location(index, "modules[0].name") == (2, 5)
    assert lookup_location(index, "modules[0].api[9].name") == (3, 5)
