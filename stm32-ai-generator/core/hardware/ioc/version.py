"""CubeMX / IOC 版本识别与兼容性分级。"""

from __future__ import annotations

import re

VERSION_KEYS = (
    "MxCube.Version",
    "ProjectManager.CubeMXVersion",
    "ProjectManager.MxCubeVersion",
    "IOC.Version",
)
_VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?")


def detect_version(index: dict[str, str]) -> str | None:
    for key in VERSION_KEYS:
        value = index.get(key)
        if value:
            return value
    return None


def classify(version: str | None) -> str:
    """返回 SUPPORTED / PARTIAL / UNKNOWN / UNSUPPORTED。

    尚未引入真实工程 fixture 前，任何可识别版本一律标记 PARTIAL，
    避免把“语法可解析”夸大为“语义已完全验证”。
    """

    if not version:
        return "UNKNOWN"

    match = _VERSION_PATTERN.match(version)
    if not match:
        return "UNKNOWN"

    major = int(match.group(1))
    if major < 5:
        return "UNSUPPORTED"
    return "PARTIAL"
