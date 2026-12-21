"""Schema 校验与诊断映射测试。"""

from __future__ import annotations

from pathlib import Path

from core.diagnostics import Severity, Status
from core.project.loader import load_project
from core.specification.validator import SpecValidationResult, validate_project_source

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "project.yaml"


def _validate_text(tmp_path: Path, text: str) -> SpecValidationResult:
    path = tmp_path / "project.yaml"
    path.write_text(text, encoding="utf-8")
    return validate_project_source(load_project(path))


def _rule_ids(result: SpecValidationResult) -> list[str]:
    return [item.rule_id for item in result.diagnostics]


def test_example_project_passes() -> None:
    result = validate_project_source(load_project(EXAMPLE))

    assert result.diagnostics == []
    assert result.checks["yaml_parse"] is Status.PASS
    assert result.checks["schema"] is Status.PASS


def test_missing_required_fields(tmp_path: Path) -> None:
    result = _validate_text(
        tmp_path,
        'spec_version: "0.7"\n'
        "project:\n"
        "  name: Demo\n",
    )

    assert "CFG002" in _rule_ids(result)
    assert result.checks["schema"] is Status.FAIL

    paths = {item.location.path for item in result.diagnostics if item.location}
    assert "project.version" in paths
    assert "project.mcu" in paths
    assert "project.toolchain" in paths

    for item in result.diagnostics:
        assert item.location is not None
        assert item.location.line is not None


def test_missing_spec_version_uses_cfg007(tmp_path: Path) -> None:
    result = _validate_text(
        tmp_path,
        "project:\n"
        "  name: Demo\n"
        '  version: "0.1.0"\n'
        "  mcu: {family: STM32G4, part_number: STM32G431CBT6}\n"
        "  toolchain: {ide: STM32CubeIDE, language: C, standard: C11}\n",
    )

    assert _rule_ids(result) == ["CFG007"]


def test_invalid_enum_uses_cfg004(tmp_path: Path) -> None:
    text = EXAMPLE.read_text(encoding="utf-8").replace("standard: C11", "standard: C89")
    result = _validate_text(tmp_path, text)

    assert _rule_ids(result) == ["CFG004"]
    assert result.diagnostics[0].severity is Severity.ERROR


def test_unknown_field_is_warning_only(tmp_path: Path) -> None:
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "standard: C11",
        "standard: C11\n    vendor: acme",
    )
    result = _validate_text(tmp_path, text)

    assert _rule_ids(result) == ["CFG003"]
    assert result.diagnostics[0].severity is Severity.WARNING
    assert result.diagnostics[0].location.path == "project.toolchain.vendor"
    assert result.checks["schema"] is Status.PASS


def test_placeholder_value_uses_cfg008(tmp_path: Path) -> None:
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "part_number: STM32G431CBT6",
        "part_number: REQUIRED",
    )
    result = _validate_text(tmp_path, text)

    assert _rule_ids(result) == ["CFG008"]
    assert result.diagnostics[0].severity is Severity.ERROR
