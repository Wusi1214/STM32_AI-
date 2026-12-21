"""IOC 解析与 Hardware Resource Map 测试。"""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from core.hardware.ioc.loader import load_ioc
from core.hardware.ioc.normalizer import normalize_ioc
from core.hardware.ioc.parser import parse_ioc
from core.hardware.ioc.version import classify, detect_version
from core.paths import DEFAULT_HARDWARE_SCHEMA

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "ioc" / "stm32g431_basic"
FIXTURE = FIXTURE_DIR / "project.ioc"
EXPECTED = FIXTURE_DIR / "expected_resource_map.json"


def _resource_map() -> dict:
    return normalize_ioc(parse_ioc(load_ioc(FIXTURE)), "0.7.0")


def test_parser_keeps_comments_and_indexes_keys() -> None:
    raw = parse_ioc(load_ioc(FIXTURE))

    assert raw.comments[0].startswith("#MicroXplorer")
    assert raw.issues == []
    assert raw.duplicates == []
    assert raw.index["Mcu.Name"] == "STM32G431CBTx"
    assert len(raw.entries) == 21


def test_duplicate_and_invalid_lines_are_reported(tmp_path: Path) -> None:
    path = tmp_path / "bad.ioc"
    path.write_text("A.B=1\nA.B=2\nbroken line\n", encoding="utf-8")

    raw = parse_ioc(load_ioc(path))

    assert raw.duplicates == [("A.B", 1, 2)]
    assert [issue.line for issue in raw.issues] == [3]
    assert raw.index["A.B"] == "1"


def test_normalized_map_matches_golden() -> None:
    resource_map = _resource_map()
    resource_map["source"]["ioc_sha256"] = "<sha256>"

    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    assert resource_map == expected


def test_map_validates_against_hardware_schema() -> None:
    schema = json.loads(DEFAULT_HARDWARE_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)

    errors = list(Draft202012Validator(schema).iter_errors(_resource_map()))

    assert errors == []


def test_version_detection_and_classification() -> None:
    raw = parse_ioc(load_ioc(FIXTURE))

    assert detect_version(raw.index) == "6.10.0"
    assert classify("6.10.0") == "PARTIAL"
    assert classify(None) == "UNKNOWN"
    assert classify("4.27.0") == "UNSUPPORTED"


def test_missing_clock_values_stay_null(tmp_path: Path) -> None:
    path = tmp_path / "minimal.ioc"
    path.write_text("Mcu.Name=STM32G431CBTx\n", encoding="utf-8")

    resource_map = normalize_ioc(parse_ioc(load_ioc(path)), "0.7.0")

    assert resource_map["clocks"]["system_clock_hz"] is None
    assert resource_map["clocks"]["status"] == "PARTIAL"
    assert resource_map["source"]["compatibility"] == "UNKNOWN"
    assert resource_map["source"]["parse_status"] == "PARTIAL"
