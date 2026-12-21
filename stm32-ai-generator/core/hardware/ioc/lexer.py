"""IOC 词法辅助：注释、键值切分与键名校验。"""

from __future__ import annotations

import re

KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")


def is_comment(line: str) -> bool:
    return line.startswith("#") or line.startswith("!")


def split_key_value(line: str) -> tuple[str, str] | None:
    if "=" not in line:
        return None
    key, value = line.split("=", 1)
    return key.strip(), value.strip()


def is_valid_key(key: str) -> bool:
    return bool(KEY_PATTERN.match(key))
