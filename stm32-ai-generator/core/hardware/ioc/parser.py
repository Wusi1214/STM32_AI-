"""IOC 键值解析：保留原始键值、重复键与非法行。"""

from __future__ import annotations

from core.hardware.ioc.lexer import is_comment, is_valid_key, split_key_value
from core.hardware.ioc.loader import IocSource
from core.hardware.ioc.models import IocIssue, RawEntry, RawIOCConfig


def parse_ioc(source: IocSource) -> RawIOCConfig:
    config = RawIOCConfig(path=source.path, sha256=source.sha256)

    for number, raw_line in enumerate(source.text.splitlines(), start=1):
        line = raw_line.strip()

        if not line:
            continue
        if is_comment(line):
            config.comments.append(line)
            continue

        pair = split_key_value(line)
        if pair is None:
            config.issues.append(IocIssue(number, "缺少 '=' 分隔符"))
            continue

        key, value = pair
        if not key or not is_valid_key(key):
            config.issues.append(IocIssue(number, f"非法键名 '{key}'"))
            continue

        if key in config.index:
            config.duplicates.append((key, config.first_lines[key], number))
            continue

        config.index[key] = value
        config.first_lines[key] = number
        config.entries.append(RawEntry(key=key, value=value, line=number))

    return config
