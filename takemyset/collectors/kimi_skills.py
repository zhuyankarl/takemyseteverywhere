"""Kimi Code CLI Skill 采集器。"""

from __future__ import annotations

import os
import platform
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry
from takemyset.collectors.codebuddy import (
    _SKILL_EXCLUDE_DIRS, _SKILL_EXCLUDE_EXTS,
    _SKILL_LARGE_BINARY_EXTS,
)
from takemyset.core.models import SetupItem


def _kimi_skill_dirs() -> list[Path]:
    """返回 Kimi Code CLI 可能的 Skill 目录候选。"""
    system = platform.system()
    candidates = []

    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    if system == "Windows":
        candidates = [
            e(r"%APPDATA%\kimi-code\skills"),
            e(r"%USERPROFILE%\.kimi-code\skills"),
        ]
    elif system == "Darwin":
        candidates = [
            e("~/.kimi-code/skills"),
            e("~/Library/Application Support/kimi-code/skills"),
        ]
    else:
        candidates = [
            e("~/.kimi-code/skills"),
            e("~/.config/kimi-code/skills"),
        ]
    return candidates


@CollectorRegistry.register
class KimiSkillCollector(Collector):
    source = "kimi"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        found_any_dir = False

        for skills_dir in _kimi_skill_dirs():
            if not skills_dir.exists():
                continue
            found_any_dir = True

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
                    rel = fpath.relative_to(skills_dir.parent)
                    semantic = f"kimi://{rel.as_posix()}"
                    item_id = f"kimi_skill_{skill_name}_{fpath.name}_{hash(str(fpath)) & 0xFFFF:04x}"
                    try:
                        items.append(self._make_item(item_id, "skill", semantic, fpath))
                    except Exception as e:
                        print(f"[warn] KimiSkillCollector: skip {fpath}: {e}")

        if not found_any_dir:
            print("[warn] KimiSkillCollector: no Kimi skill directory found, skipping")

        return items
