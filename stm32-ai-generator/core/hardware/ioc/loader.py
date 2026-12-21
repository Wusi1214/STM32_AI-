"""IOC 文件加载：只读，保留哈希与编码信息。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


class IocLoadError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class IocSource:
    path: Path
    text: str
    sha256: str


def load_ioc(path: Path) -> IocSource:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise IocLoadError("missing", f"文件不存在：{path}") from exc
    except IsADirectoryError as exc:
        raise IocLoadError("directory", f"路径是目录而不是文件：{path}") from exc
    except OSError as exc:
        raise IocLoadError("io", f"无法读取文件：{path}（{exc}）") from exc

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise IocLoadError(
            "encoding",
            f"文件不是有效的 UTF-8：{path}（偏移 {exc.start}）",
        ) from exc

    return IocSource(path=path, text=text, sha256=hashlib.sha256(raw).hexdigest())
