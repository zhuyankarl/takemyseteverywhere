"""Claude CLI Skill 采集器。"""

from __future__ import annotations

from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry
from takemyset.collectors.codebuddy import (
    _SKILL_EXCLUDE_DIRS, _SKILL_EXCLUDE_EXTS,
    _SKILL_LARGE_BINARY_EXTS,
)
from takemyset.core.models import SetupItem


@CollectorRegistry.register
class ClaudeSkillCollector(Collector):
    source = "claude"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        skills_dir = Path.home() / ".claude" / "skills"

        if not skills_dir.exists():
            return items

        for skill_dir in skills_dir.iterdir():
            if not skill_dir.is_dir():
                continue
            skill_name = skill_dir.name
            for fpath in skill_dir.rglob("*"):
                if not fpath.is_file():
                    continue
                rel_parts = fpath.relative_to(skills_dir).parts
                if any(part in _SKILL_EXCLUDE_DIRS for part in rel_parts):
                    continue
                if fpath.suffix.lower() in _SKILL_EXCLUDE_EXTS:
                    continue
                if fpath.suffix.lower() in _SKILL_LARGE_BINARY_EXTS:
                    continue
                if "bin" in rel_parts and not fpath.suffix:
                    continue
                rel = fpath.relative_to(Path.home() / ".claude")
                semantic = f"claude://{rel.as_posix()}"
                item_id = f"claude_skill_{skill_name}_{fpath.name}_{hash(str(fpath)) & 0xFFFF:04x}"
                try:
                    items.append(self._make_item(item_id, "skill", semantic, fpath))
                except Exception as e:
                    print(f"[warn] ClaudeSkillCollector: skip {fpath}: {e}")

        return items
