"""模块依赖图：拓扑排序与循环检测。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DependencyGraph:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: list[tuple[str, str]] = field(default_factory=list)

    def add_node(self, name: str, **attributes: Any) -> None:
        self.nodes[name] = {"name": name, **attributes}

    def add_edge(self, source: str, target: str) -> None:
        self.edges.append((source, target))

    def adjacency(self) -> dict[str, set[str]]:
        adjacency = {name: set() for name in self.nodes}
        for source, target in self.edges:
            if source in adjacency and target in adjacency:
                adjacency[source].add(target)
        return adjacency

    def topological_order(self) -> list[str] | None:
        adjacency = self.adjacency()
        indegree = {name: 0 for name in self.nodes}
        for targets in adjacency.values():
            for target in targets:
                indegree[target] += 1

        ready = sorted(name for name, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for target in sorted(adjacency[node]):
                indegree[target] -= 1
                if indegree[target] == 0:
                    ready.append(target)
                    ready.sort()

        return order if len(order) == len(self.nodes) else None

    def find_cycles(self) -> list[list[str]]:
        adjacency = self.adjacency()
        state: dict[str, int] = {}
        stack: list[str] = []
        position_in_stack: dict[str, int] = {}
        cycles: list[list[str]] = []
        seen: set[tuple[str, ...]] = set()

        def visit(node: str) -> None:
            state[node] = 1
            position_in_stack[node] = len(stack)
            stack.append(node)

            for target in sorted(adjacency[node]):
                if state.get(target, 0) == 0:
                    visit(target)
                elif state.get(target) == 1:
                    cycle = stack[position_in_stack[target] :] + [target]
                    key = tuple(sorted(cycle[:-1]))
                    if key not in seen:
                        seen.add(key)
                        cycles.append(cycle)

            stack.pop()
            position_in_stack.pop(node, None)
            state[node] = 2

        for node in sorted(self.nodes):
            if state.get(node, 0) == 0:
                visit(node)

        return cycles

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [self.nodes[name] for name in sorted(self.nodes)],
            "edges": [{"from": source, "to": target} for source, target in self.edges],
            "topological_order": self.topological_order(),
            "cycles": self.find_cycles(),
        }
