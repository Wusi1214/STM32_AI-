"""project.yaml 加载：只读取，不修改。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


class ProjectLoadError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class ProjectSource:
    path: Path
    text: str
    sha256: str


def load_project(path: Path) -> ProjectSource:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise ProjectLoadError("missing", f"文件不存在：{path}") from exc
    except IsADirectoryError as exc:
        raise ProjectLoadError("directory", f"路径是目录而不是文件：{path}") from exc
    except OSError as exc:
        raise ProjectLoadError("io", f"无法读取文件：{path}（{exc}）") from exc

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ProjectLoadError(
            "encoding",
            f"文件不是有效的 UTF-8：{path}（偏移 {exc.start}）",
        ) from exc

    return ProjectSource(path=path, text=text, sha256=hashlib.sha256(raw).hexdigest())
