"""CloudManifest — 云端配置索引模型。

manifest.json 存储在 Gist 中，记录每个 item 的元信息用于三路合并。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class ManifestEntry:
    """单个 item 在 manifest 中的索引条目。"""

    id: str
    type: str
    source: str
    target_path: str
    sha256: str
    synced_at: str = ""
    pushed_by: str = ""
    skipped: bool = False
    skip_reason: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        if not self.skipped:
            d.pop("skip_reason", None)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> ManifestEntry:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class CloudManifest:
    """云端 manifest 全局索引。"""

    schema_version: str = "1.0"
    entries: dict[str, ManifestEntry] = field(default_factory=dict)

    def add(self, entry: ManifestEntry) -> None:
        self.entries[entry.id] = entry

    def get(self, item_id: str) -> Optional[ManifestEntry]:
        return self.entries.get(item_id)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps({
            "schema_version": self.schema_version,
            "entries": {k: v.to_dict() for k, v in self.entries.items()},
        }, ensure_ascii=False, indent=indent)

    @classmethod
    def from_json(cls, text: str) -> CloudManifest:
        d = json.loads(text)
        entries = {}
        for item_id, entry_data in d.get("entries", {}).items():
            entries[item_id] = ManifestEntry.from_dict(entry_data)
        return cls(
            schema_version=d.get("schema_version", "1.0"),
            entries=entries,
        )

    @classmethod
    def empty(cls) -> CloudManifest:
        return cls()
