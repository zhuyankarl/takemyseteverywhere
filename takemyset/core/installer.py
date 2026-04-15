"""Installer：在目标机上还原 SetupBundle 中的配置。

支持三种恢复模式：
- skip（默认）：目标已存在则跳过
- overwrite（--force）：备份后覆盖
- merge（--merge）：智能合并，仅对 settings_ai.json 和 chat_state 类型生效

特殊处理：
- settings_ai.json（type="mcp"）：合并写入目标 settings.json，保留本地路径配置
- chat_state（type="chat_state"）：通过 vscdb_writer 写入 SQLite，而非直接文件覆盖
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from takemyset.core.models import SetupBundle, SetupItem, BundleSerializer
from takemyset.core.path_resolver import PathResolver, ResolveError

ActionStatus = Literal["created", "skipped", "overwritten", "merged",
                        "checksum_failed", "unresolved", "target_not_found", "error"]

BACKUP_ROOT = Path.home() / ".takemyset" / "backup"

# settings.json 中应保留目标机器本地值的键模式（路径、Shell 等机器相关配置）
_LOCAL_PATH_KEYS = re.compile(
    r"^("
    r"terminal\.integrated\.(shell|defaultProfile|profiles)"
    r"|python\.(defaultInterpreterPath|pythonPath)"
    r"|git\.path"
    r"|editor\.fontFamily"
    r"|remote\."
    r"|files\.associations"
    r")",
    re.IGNORECASE,
)


@dataclass
class InstallAction:
    item_id: str
    item_type: str
    source: str
    semantic_path: str
    resolved_path: str = ""
    status: ActionStatus = "skipped"
    message: str = ""


@dataclass
class InstallReport:
    actions: list[InstallAction] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        from collections import Counter
        return dict(Counter(a.status for a in self.actions))

    def to_markdown(self) -> str:
        counts = self.counts
        lines = [
            "# AI Setup Import Report",
            "",
            "## Summary",
            "",
            f"| Status | Count |",
            f"|--------|------:|",
        ]
        for status, cnt in sorted(counts.items()):
            lines.append(f"| {status} | {cnt} |")

        lines += ["", "## Details", "",
                  "| ID | Type | Semantic Path | Resolved Path | Status | Message |",
                  "|----|------|--------------|--------------|--------|---------|"]
        for a in self.actions:
            lines.append(
                f"| {a.item_id} | {a.item_type} | `{a.semantic_path}` "
                f"| `{a.resolved_path}` | {a.status} | {a.message} |"
            )

        # 特别列出需要用户关注的项
        unresolved = [a for a in self.actions if a.status in ("unresolved", "target_not_found")]
        if unresolved:
            lines += ["", "## Action Required", ""]
            for a in unresolved:
                lines.append(f"- **{a.status}** `{a.semantic_path}`: {a.message}")

        return "\n".join(lines)


class Installer:
    def __init__(self, bundle: SetupBundle):
        self.bundle = bundle
        self._resolver = PathResolver()

    # ------------------------------------------------------------------ #
    # Dry-run
    # ------------------------------------------------------------------ #
    def dry_run(self, force: bool = False, merge: bool = False) -> InstallReport:
        """模拟还原，不写任何文件，返回预期操作报告。"""
        report = InstallReport()
        for item in self.bundle.items:
            action = self._plan_action(item, force=force, merge=merge, dry=True)
            report.actions.append(action)
        return report

    # ------------------------------------------------------------------ #
    # Apply
    # ------------------------------------------------------------------ #
    def apply(self, force: bool = False, merge: bool = False) -> InstallReport:
        """执行还原，单项失败不阻塞其余项。"""
        report = InstallReport()
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_dir = BACKUP_ROOT / timestamp

        for item in self.bundle.items:
            action = self._plan_action(item, force=force, merge=merge, dry=False,
                                        backup_dir=backup_dir)
            report.actions.append(action)

        return report

    # ------------------------------------------------------------------ #
    # 内部：计划 / 执行单条
    # ------------------------------------------------------------------ #
    def _plan_action(
        self,
        item: SetupItem,
        force: bool,
        merge: bool = False,
        dry: bool = False,
        backup_dir: Path | None = None,
    ) -> InstallAction:
        action = InstallAction(
            item_id=item.id,
            item_type=item.type,
            source=item.source,
            semantic_path=item.target_path,
        )

        # ---- 特殊分支 1：chat_state → 通过 vscdb_writer 写入 SQLite ---- #
        if item.type == "chat_state":
            return self._handle_chat_state(item, action, force=force, merge=merge,
                                            dry=dry, backup_dir=backup_dir)

        # ---- 特殊分支 2：settings_ai.json → 合并到目标 settings.json ---- #
        if self._is_settings_ai(item) and merge:
            return self._handle_settings_merge(item, action, dry=dry, backup_dir=backup_dir)

        # ---- 通用文件写入路径 ---- #

        # 1. 路径解析
        try:
            resolved = self._resolver.resolve(item.target_path)
            action.resolved_path = str(resolved)
        except ResolveError as e:
            action.status = e.kind  # type: ignore[assignment]
            action.message = str(e)
            return action

        # 2. 内容获取
        if item.content_b64 is None:
            action.status = "error"
            action.message = "zip attachment not yet supported for import"
            return action

        raw = base64.b64decode(item.content_b64)

        # 3. sha256 校验
        actual_sha = hashlib.sha256(raw).hexdigest()
        if actual_sha != item.sha256:
            action.status = "checksum_failed"
            action.message = f"expected {item.sha256}, got {actual_sha}"
            return action

        # 4. 目标存在性检查
        if resolved.exists() and not force:
            action.status = "skipped"
            action.message = "file already exists (use --force to overwrite)"
            return action

        if dry:
            action.status = "overwritten" if (resolved.exists() and force) else "created"
            action.message = "[dry-run]"
            return action

        # 5. 真实写入
        try:
            if resolved.exists() and force:
                _backup_file(resolved, backup_dir)
                action.status = "overwritten"
            else:
                action.status = "created"

            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_bytes(raw)
            action.message = "ok"
        except Exception as e:
            action.status = "error"
            action.message = str(e)

        return action

    # ------------------------------------------------------------------ #
    # settings_ai.json 合并写入
    # ------------------------------------------------------------------ #
    @staticmethod
    def _is_settings_ai(item: SetupItem) -> bool:
        """判断是否为 settings_ai.json 类型（从 settings.json 提取的 AI 键）。"""
        return item.target_path.endswith("/settings_ai.json")

    def _handle_settings_merge(
        self,
        item: SetupItem,
        action: InstallAction,
        dry: bool,
        backup_dir: Path | None,
    ) -> InstallAction:
        """将 settings_ai.json 中的键合并到目标机器的 settings.json。

        合并规则：
        - 保留目标机器的本地路径配置（terminal.integrated.shell.* 等）
        - 覆盖功能开关和 AI 相关设置
        """
        if item.content_b64 is None:
            action.status = "error"
            action.message = "no content to merge"
            return action

        # 解码 AI 设置
        try:
            raw = base64.b64decode(item.content_b64)
            ai_settings: dict = json.loads(raw)
        except Exception as e:
            action.status = "error"
            action.message = f"failed to decode settings_ai.json: {e}"
            return action

        # 找到目标 settings.json 路径
        # settings_ai.json 路径如 codebuddy-user://settings_ai.json
        # 目标 settings.json 在同一 namespace 下
        target_semantic = item.target_path.replace("settings_ai.json", "settings.json")
        try:
            settings_path = self._resolver.resolve(target_semantic)
            action.resolved_path = str(settings_path)
        except ResolveError as e:
            action.status = e.kind  # type: ignore[assignment]
            action.message = str(e)
            return action

        if dry:
            action.status = "merged" if settings_path.exists() else "created"
            action.message = "[dry-run] merge AI keys into settings.json"
            return action

        try:
            # 读取现有 settings.json（如果存在）
            existing: dict = {}
            if settings_path.exists():
                _backup_file(settings_path, backup_dir)
                try:
                    existing = json.loads(settings_path.read_text(encoding="utf-8"))
                except Exception:
                    existing = {}

            # 合并：AI 键覆盖，但保留本地路径相关键
            merged = dict(existing)  # 浅拷贝
            for key, value in ai_settings.items():
                if _LOCAL_PATH_KEYS.match(key):
                    # 保留目标机器的本地路径配置
                    continue
                merged[key] = value

            # 写入
            settings_path.parent.mkdir(parents=True, exist_ok=True)
            settings_path.write_text(
                json.dumps(merged, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            action.status = "merged"
            action.message = f"merged {len(ai_settings)} AI keys into settings.json"
        except Exception as e:
            action.status = "error"
            action.message = str(e)

        return action

    # ------------------------------------------------------------------ #
    # chat_state → vscdb_writer
    # ------------------------------------------------------------------ #
    def _handle_chat_state(
        self,
        item: SetupItem,
        action: InstallAction,
        force: bool,
        merge: bool,
        dry: bool,
        backup_dir: Path | None,
    ) -> InstallAction:
        """将 chat_state 中的键值通过 vscdb_writer 写入 SQLite state.vscdb。

        chat_state 的 target_path 格式如：
          codebuddy-user://globalStorage/chat_state.json
          codebuddy-cn-user://workspaceStorage/{hash}/chat_state.json
        实际目标是同目录下的 state.vscdb。
        """
        if item.content_b64 is None:
            action.status = "error"
            action.message = "no content for chat_state"
            return action

        # 解码键值对
        try:
            raw = base64.b64decode(item.content_b64)
            data: dict = json.loads(raw)
        except Exception as e:
            action.status = "error"
            action.message = f"failed to decode chat_state: {e}"
            return action

        # 从 chat_state.json 路径推导 state.vscdb 路径
        vscdb_semantic = item.target_path.replace("chat_state.json", "state.vscdb")
        try:
            db_path = self._resolver.resolve(vscdb_semantic)
            action.resolved_path = str(db_path)
        except ResolveError as e:
            action.status = e.kind  # type: ignore[assignment]
            action.message = str(e)
            return action

        # 检查 vscdb 文件是否存在
        if not db_path.exists():
            if not (force or merge):
                action.status = "skipped"
                action.message = "state.vscdb not found (target IDE not installed?)"
                return action
            # force/merge 模式下，如果 vscdb 不存在也无法写入
            action.status = "error"
            action.message = "state.vscdb not found; cannot write chat_state without target database"
            return action

        if dry:
            action.status = "merged"
            action.message = f"[dry-run] write {len(data)} keys to state.vscdb via vscdb_writer"
            return action

        try:
            _backup_file(db_path, backup_dir)

            from takemyset.core.vscdb_writer import write_vscdb_keys
            result = write_vscdb_keys(db_path, data)

            action.status = "merged"
            action.message = (
                f"{result.total_written} keys written "
                f"({len(result.inserted)} new, {len(result.updated)} updated)"
            )
            if result.skipped_secret:
                action.message += f"; {len(result.skipped_secret)} secrets skipped (re-login required)"
            if result.errors:
                action.message += f"; {len(result.errors)} error(s)"
        except Exception as e:
            action.status = "error"
            action.message = str(e)

        return action


def _backup_file(src: Path, backup_dir: Path | None) -> None:
    if backup_dir is None:
        return
    # 保持原始目录结构：去掉盘符/根前缀后拼入 backup_dir
    try:
        rel = src.relative_to(src.anchor)
    except ValueError:
        rel = Path(src.name)
    dst = backup_dir / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
