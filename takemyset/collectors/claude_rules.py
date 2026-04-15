"""Claude CLI 规则与记忆采集器。"""

from __future__ import annotations

from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry
from takemyset.core.models import SetupItem


@CollectorRegistry.register
class ClaudeRulesCollector(Collector):
    source = "claude"

    # 扫描的子目录及对应条目类型
    _SCAN_DIRS = [
        ("rules",    "rule"),
        ("memories", "memory"),
    ]
    # 额外采集的单文件
    _SINGLE_FILES = [
        ("CLAUDE.md", "rule"),
    ]

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        base = Path.home() / ".claude"

        for subdir, item_type in self._SCAN_DIRS:
            target_dir = base / subdir
            for fpath in self._iter_files(target_dir, "**/*.md"):
                rel = fpath.relative_to(base)
                semantic = f"claude://{rel.as_posix()}"
                item_id = f"claude_{subdir}_{fpath.stem}_{hash(str(fpath)) & 0xFFFF:04x}"
                try:
                    items.append(self._make_item(item_id, item_type, semantic, fpath))
                except Exception as e:
                    print(f"[warn] ClaudeRulesCollector: skip {fpath}: {e}")

        # 采集顶层 CLAUDE.md（如存在）
        for fname, item_type in self._SINGLE_FILES:
            fpath = base / fname
            if fpath.exists():
                semantic = f"claude://{fname}"
                try:
                    items.append(self._make_item(f"claude_{fname.lower().replace('.','_')}", item_type, semantic, fpath))
                except Exception as e:
                    print(f"[warn] ClaudeRulesCollector: skip {fpath}: {e}")

        return items
