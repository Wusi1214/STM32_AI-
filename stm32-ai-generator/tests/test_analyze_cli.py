"""analyze 命令与依赖图导出测试。"""

from __future__ import annotations

import json
from pathlib import Path

from app.cli import main
from core.analyzer.analyzer import analyze_project
from core.project.loader import load_project
from core.specification.validator import validate_project_source

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "project.yaml"


def test_example_analysis_is_clean() -> None:
    spec = validate_project_source(load_project(EXAMPLE))
    result = analyze_project(spec.data, str(EXAMPLE), spec.locations)

    assert result.diagnostics == []
    assert result.graph.topological_order() is not None


def test_analyze_cli_exports_dependency_graph(tmp_path: Path, capsys) -> None:
    graph_path = tmp_path / "reports" / "dependency_graph.json"

    assert main(["analyze", str(EXAMPLE), "--graph", str(graph_path)]) == 0

    payload = json.loads(graph_path.read_text(encoding="utf-8"))
    names = [node["name"] for node in payload["nodes"]]

    assert payload["topological_order"]
    assert "bsp_uart" in names
    assert "app_main" in names
    assert any(
        edge["from"] == "app_main" and edge["to"] == "communication_service"
        for edge in payload["edges"]
    )

    captured = capsys.readouterr()
    assert "结果：PASS" in captured.out


def test_analyze_cli_json_contains_graph(capsys) -> None:
    assert main(["analyze", str(EXAMPLE), "--format", "json"]) == 0

    report = json.loads(capsys.readouterr().out)

    assert report["overall_status"] == "PASS"
    assert report["checks"]["architecture"] == "PASS"
    assert "dependency_graph" in report
    assert report["dependency_graph"]["cycles"] == []
