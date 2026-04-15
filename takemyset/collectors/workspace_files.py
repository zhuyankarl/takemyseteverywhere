"""工作区级 AI 配置文件采集器。

采集当前工作区中的：
- openspec/ 目录（规范驱动开发配置）
- .claude/ 目录（Claude Code 规则、技能、命令）
- AGENTS.md / .cursorrules / CLAUDE.md 等 AI 指令文件
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from takemyset.collectors.base import Collector, CollectorRegistry

# 通过环境变量传递工作区路径，CLI 层设置
_WORKSPACE_ENV = "TAKEMYSET_WORKSPACE"

# 已知的 AI 指令文件名（工作区根目录）
_AI_INSTRUCTION_FILES = [
    "AGENTS.md",
    "CLAUDE.md",
    ".cursorrules",
    ".cursorignore",
]


def _get_workspace() -> Optional[Path]:
    """获取工作区路径。优先使用环境变量，否则使用 cwd。"""
    ws = os.environ.get(_WORKSPACE_ENV)
    if ws:
        p = Path(ws)
        return p if p.exists() else None
    return Path.cwd()


@CollectorRegistry.register
class WorkspaceOpenspecCollector(Collector):
    """采集工作区的 openspec/ 配置目录。"""

    source = "workspace"

    def collect(self):
        ws = _get_workspace()
        if ws is None:
            return []

        openspec_dir = ws / "openspec"
        if not openspec_dir.exists():
            return []

        items = []
        for f in self._iter_files(openspec_dir):
            # 排除 node_modules 和隐藏目录中的文件（但保留 .openspec.yaml）
            rel = f.relative_to(openspec_dir)
            parts = rel.parts
            if any(p.startswith(".") and p != ".openspec.yaml" for p in parts):
                continue
            if "node_modules" in parts:
                continue

            try:
                item = self._make_item(
                    item_id=f"workspace_openspec_{rel.as_posix().replace('/', '_')}",
                    item_type="rule",
                    target_path=f"home://openspec/{rel.as_posix()}",
                    absolute_path=f,
                    overwrite_policy="skip",
                )
                items.append(item)
            except Exception as e:
                print(f"[warn] WorkspaceOpenspecCollector: skip {rel}: {e}")

        return items


@CollectorRegistry.register
class WorkspaceClaudeCollector(Collector):
    """采集工作区的 .claude/ 目录（规则、技能、命令）。"""

    source = "workspace"

    def collect(self):
        ws = _get_workspace()
        if ws is None:
            return []

        claude_dir = ws / ".claude"
        if not claude_dir.exists():
            return []

        items = []
        for f in self._iter_files(claude_dir):
            rel = f.relative_to(claude_dir)
            try:
                item = self._make_item(
                    item_id=f"workspace_claude_{rel.as_posix().replace('/', '_')}",
                    item_type="rule",
                    target_path=f"home://.claude/{rel.as_posix()}",
                    absolute_path=f,
                    overwrite_policy="skip",
                )
                items.append(item)
            except Exception as e:
                print(f"[warn] WorkspaceClaudeCollector: skip {rel}: {e}")

        return items


@CollectorRegistry.register
class WorkspaceAgentFilesCollector(Collector):
    """采集工作区根目录的 AI 指令文件。"""

    source = "workspace"

    def collect(self):
        ws = _get_workspace()
        if ws is None:
            return []

        items = []
        for filename in _AI_INSTRUCTION_FILES:
            f = ws / filename
            if not f.exists():
                continue
            try:
                item = self._make_item(
                    item_id=f"workspace_agent_{filename.replace('.', '_')}",
                    item_type="agent",
                    target_path=f"home://{filename}",
                    absolute_path=f,
                    overwrite_policy="skip",
                )
                items.append(item)
            except Exception as e:
                print(f"[warn] WorkspaceAgentFilesCollector: skip {filename}: {e}")

        return items
