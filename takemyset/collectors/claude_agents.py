"""Claude CLI Agent 采集器。"""

from __future__ import annotations

from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry
from takemyset.collectors.codebuddy import (
    _SKILL_EXCLUDE_DIRS, _SKILL_EXCLUDE_EXTS,
    _SKILL_LARGE_BINARY_EXTS,
)
from takemyset.core.models import SetupItem


@CollectorRegistry.register
class ClaudeAgentCollector(Collector):
    source = "claude"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        agents_dir = Path.home() / ".claude" / "agents"

        if not agents_dir.exists():
            return items

        for fpath in agents_dir.rglob("*"):
            if not fpath.is_file():
                continue
            rel_parts = fpath.relative_to(agents_dir).parts
            if any(part in _SKILL_EXCLUDE_DIRS for part in rel_parts):
                continue
            if fpath.suffix.lower() in _SKILL_EXCLUDE_EXTS:
                continue
            if fpath.suffix.lower() in _SKILL_LARGE_BINARY_EXTS:
                continue
            rel = fpath.relative_to(Path.home() / ".claude")
            semantic = f"claude://{rel.as_posix()}"
            item_id = f"claude_agent_{fpath.stem}_{hash(str(fpath)) & 0xFFFF:04x}"
            try:
                items.append(self._make_item(item_id, "agent", semantic, fpath))
            except Exception as e:
                print(f"[warn] ClaudeAgentCollector: skip {fpath}: {e}")

        return items
