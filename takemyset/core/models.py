"""Core data models for takemyset."""

from __future__ import annotations

import base64
import hashlib
import json
import platform
import socket
import zipfile
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

# 单文件超过此大小时转为 zip 附件引用
LARGE_FILE_THRESHOLD = 1 * 1024 * 1024  # 1 MB

ItemType = Literal["mcp", "plugin", "rule", "memory", "skill", "agent", "chat_state", "binary"]
OverwritePolicy = Literal["skip", "overwrite", "merge"]


@dataclass
class SetupItem:
    """一条配置条目。"""

    id: str
    type: ItemType
    source: str                        # 来源标识，如 "vscode", "claude", "kimi"
    target_path: str                   # 语义路径，如 claude://rules/myRule.md
    source_absolute_path: str = ""     # 旧机原始绝对路径（仅供调试）
    content_b64: Optional[str] = None  # base64 编码内容；大文件时为 None
    sha256: str = ""
    zip_path: Optional[str] = None     # zip 附件内路径（大文件时使用）
    overwrite_policy: OverwritePolicy = "skip"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "SetupItem":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class SetupBundle:
    """完整的迁移清单。"""

    schema_version: str = "1.0"
    exported_at: str = ""
    source_machine: str = ""
    source_os: str = ""
    items: list[SetupItem] = field(default_factory=list)

    def __post_init__(self):
        if not self.exported_at:
            self.exported_at = datetime.now(timezone.utc).isoformat()
        if not self.source_machine:
            self.source_machine = socket.gethostname()
        if not self.source_os:
            self.source_os = platform.system()  # "Windows" / "Darwin" / "Linux"

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "exported_at": self.exported_at,
            "source_machine": self.source_machine,
            "source_os": self.source_os,
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SetupBundle":
        items = [SetupItem.from_dict(i) for i in d.get("items", [])]
        return cls(
            schema_version=d.get("schema_version", "1.0"),
            exported_at=d.get("exported_at", ""),
            source_machine=d.get("source_machine", ""),
            source_os=d.get("source_os", ""),
            items=items,
        )


def _sha256_of_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_item_from_file(
    item_id: str,
    item_type: ItemType,
    source: str,
    target_path: str,
    absolute_path: Path,
    overwrite_policy: OverwritePolicy = "skip",
) -> SetupItem:
    """从磁盘文件创建 SetupItem，自动处理大文件。"""
    raw = absolute_path.read_bytes()
    sha = _sha256_of_bytes(raw)

    if len(raw) > LARGE_FILE_THRESHOLD:
        # 大文件：不内联，稍后由 BundlePacker 写入 zip
        return SetupItem(
            id=item_id,
            type=item_type,
            source=source,
            target_path=target_path,
            source_absolute_path=str(absolute_path),
            content_b64=None,
            sha256=sha,
            zip_path=None,  # BundlePacker 填充
            overwrite_policy=overwrite_policy,
        )
    else:
        return SetupItem(
            id=item_id,
            type=item_type,
            source=source,
            target_path=target_path,
            source_absolute_path=str(absolute_path),
            content_b64=base64.b64encode(raw).decode(),
            sha256=sha,
            zip_path=None,
            overwrite_policy=overwrite_policy,
        )


class BundleSerializer:
    """序列化 / 反序列化 SetupBundle。"""

    @staticmethod
    def to_json(bundle: SetupBundle, indent: int = 2) -> str:
        return json.dumps(bundle.to_dict(), ensure_ascii=False, indent=indent)

    @staticmethod
    def from_json(text: str) -> SetupBundle:
        d = json.loads(text)
        if d.get("schema_version", "1.0") != "1.0":
            raise ValueError(f"Unsupported schema_version: {d['schema_version']}")
        return SetupBundle.from_dict(d)

    @staticmethod
    def verify_item(item: SetupItem) -> bool:
        """校验 content_b64 的 sha256（大文件 zip 引用跳过）。"""
        if item.content_b64 is None:
            return True  # zip 引用由 BundlePacker 另行校验
        raw = base64.b64decode(item.content_b64)
        return _sha256_of_bytes(raw) == item.sha256
