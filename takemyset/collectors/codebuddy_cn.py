"""CodeBuddy CN 版本（中国版）IDE 全量迁移采集器。

CodeBuddy CN 的配置目录与国际版完全独立：
  - 用户级配置: ~/.codebuddycn/
  - IDE 数据:   %APPDATA%/CodeBuddy CN/User/ (Windows)
               ~/Library/Application Support/CodeBuddy CN/User/ (macOS)
               ~/.config/CodeBuddy CN/User/ (Linux)

本模块包含六个采集器：
  - CodeBuddyCNMCPCollector      — MCP 配置 + AI settings
  - CodeBuddyCNPluginCollector   — 扩展插件列表
  - CodeBuddyCNChatStateCollector — state.vscdb AI 键提取
  - CodeBuddyCNVscdbCollector    — state.vscdb 整体打包
  - CodeBuddyCNRulesCollector    — 规则文件采集
  - CodeBuddyCNSkillsCollector   — 技能文件采集
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry, redact_dict
from takemyset.collectors.codebuddy import (
    _read_vscdb_ai_keys, _AI_KEY_PATTERNS,
    _SKILL_EXCLUDE_DIRS, _SKILL_EXCLUDE_EXTS,
    _SKILL_LARGE_BINARY_EXTS, _SKILL_REINSTALL_HINTS,
)
from takemyset.core.models import SetupItem, make_item_from_file


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _codebuddy_cn_home() -> Path:
    """返回 ~/.codebuddycn 目录路径。"""
    return Path.home() / ".codebuddycn"


def _codebuddy_cn_user_dir() -> Path:
    """返回 CodeBuddy CN 的 User 配置目录（Roaming）。"""
    system = platform.system()

    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    if system == "Windows":
        return e(r"%APPDATA%\CodeBuddy CN\User")
    elif system == "Darwin":
        return e("~/Library/Application Support/CodeBuddy CN/User")
    else:
        return e("~/.config/CodeBuddy CN/User")


# ---------------------------------------------------------------------------
# 采集器
# ---------------------------------------------------------------------------

@CollectorRegistry.register
class CodeBuddyCNMCPCollector(Collector):
    """采集 CodeBuddy CN 的 MCP 配置和 AI 相关设置。"""

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []

        # 1. ~/.codebuddycn/mcp.json
        mcp_path = _codebuddy_cn_home() / "mcp.json"
        if mcp_path.exists():
            try:
                raw = json.loads(mcp_path.read_text(encoding="utf-8"))
                clean = redact_dict(raw) if isinstance(raw, dict) else raw
                clean_bytes = json.dumps(clean, ensure_ascii=False, indent=2).encode()
                sha = hashlib.sha256(clean_bytes).hexdigest()
                items.append(SetupItem(
                    id="codebuddy_cn_mcp_json",
                    type="mcp",
                    source="codebuddy-cn",
                    target_path="codebuddy-cn://mcp.json",
                    source_absolute_path=str(mcp_path),
                    content_b64=base64.b64encode(clean_bytes).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as exc:
                print(f"[warn] CodeBuddyCNMCPCollector: skip mcp.json: {exc}")

        # 2. %APPDATA%/CodeBuddy CN/User/settings.json — 提取 AI 相关键
        settings_path = _codebuddy_cn_user_dir() / "settings.json"
        if settings_path.exists():
            try:
                raw = json.loads(settings_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    ai_settings = {
                        k: v for k, v in raw.items()
                        if _AI_KEY_PATTERNS.match(k)
                    }
                    if ai_settings:
                        clean = redact_dict(ai_settings)
                        clean_bytes = json.dumps(clean, ensure_ascii=False, indent=2).encode()
                        sha = hashlib.sha256(clean_bytes).hexdigest()
                        items.append(SetupItem(
                            id="codebuddy_cn_ai_settings",
                            type="mcp",
                            source="codebuddy-cn",
                            target_path="codebuddy-cn-user://settings_ai.json",
                            source_absolute_path=str(settings_path),
                            content_b64=base64.b64encode(clean_bytes).decode(),
                            sha256=sha,
                            overwrite_policy="skip",
                        ))
            except Exception as exc:
                print(f"[warn] CodeBuddyCNMCPCollector: skip settings.json: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddyCNPluginCollector(Collector):
    """采集 CodeBuddy CN 的扩展插件列表（~/.codebuddycn/extensions/）。"""

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        ext_dir = _codebuddy_cn_home() / "extensions"
        if not ext_dir.exists():
            return []

        exts = [d.name for d in ext_dir.iterdir() if d.is_dir()]
        if not exts:
            return []

        content = json.dumps({"extensions": exts}, ensure_ascii=False, indent=2).encode()
        sha = hashlib.sha256(content).hexdigest()
        return [SetupItem(
            id="codebuddy_cn_plugins",
            type="plugin",
            source="codebuddy-cn",
            target_path="codebuddy-cn://extensions.json",
            content_b64=base64.b64encode(content).decode(),
            sha256=sha,
            overwrite_policy="skip",
        )]


@CollectorRegistry.register
class CodeBuddyCNChatStateCollector(Collector):
    """从 state.vscdb 提取 CodeBuddy CN 的 AI 偏好设置和工作区对话状态。

    复用国际版的 _read_vscdb_ai_keys() 函数进行 AI 键提取和 secret 脱敏。
    """

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        user_dir = _codebuddy_cn_user_dir()

        # 1. globalStorage/state.vscdb
        global_db = user_dir / "globalStorage" / "state.vscdb"
        if global_db.exists():
            try:
                data = _read_vscdb_ai_keys(global_db)
                if data:
                    content = json.dumps(data, ensure_ascii=False, indent=2).encode()
                    sha = hashlib.sha256(content).hexdigest()
                    items.append(SetupItem(
                        id="codebuddy_cn_global_chat_state",
                        type="chat_state",
                        source="codebuddy-cn",
                        target_path="codebuddy-cn-user://globalStorage/chat_state.json",
                        source_absolute_path=str(global_db),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
            except Exception as exc:
                print(f"[warn] CodeBuddyCNChatStateCollector: skip globalStorage: {exc}")

        # 2. workspaceStorage/*/state.vscdb
        ws_root = user_dir / "workspaceStorage"
        if ws_root.exists():
            for ws_dir in ws_root.iterdir():
                if not ws_dir.is_dir():
                    continue
                ws_db = ws_dir / "state.vscdb"
                if not ws_db.exists():
                    continue
                try:
                    data = _read_vscdb_ai_keys(ws_db)
                    if not data:
                        continue
                    content = json.dumps(data, ensure_ascii=False, indent=2).encode()
                    sha = hashlib.sha256(content).hexdigest()
                    items.append(SetupItem(
                        id=f"codebuddy_cn_ws_chat_state_{ws_dir.name}",
                        type="chat_state",
                        source="codebuddy-cn",
                        target_path=f"codebuddy-cn-user://workspaceStorage/{ws_dir.name}/chat_state.json",
                        source_absolute_path=str(ws_db),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
                except Exception as exc:
                    print(f"[warn] CodeBuddyCNChatStateCollector: skip ws {ws_dir.name}: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddyCNVscdbCollector(Collector):
    """将 CodeBuddy CN globalStorage/state.vscdb 整体打包为 binary item。

    支持同版本迁移时直接覆盖还原，overwrite_policy 默认 skip 防止误覆盖。
    """

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        db_path = _codebuddy_cn_user_dir() / "globalStorage" / "state.vscdb"
        if not db_path.exists():
            return []
        try:
            return [make_item_from_file(
                item_id="codebuddy_cn_global_state_vscdb",
                item_type="binary",
                source="codebuddy-cn",
                target_path="codebuddy-cn-user://globalStorage/state.vscdb",
                absolute_path=db_path,
                overwrite_policy="skip",
            )]
        except Exception as exc:
            print(f"[warn] CodeBuddyCNVscdbCollector: {exc}")
            return []


@CollectorRegistry.register
class CodeBuddyCNRulesCollector(Collector):
    """采集 CodeBuddy CN 的规则文件（~/.codebuddycn/rules/）。

    扫描 rules/ 下的 **/*.md 和 **/*.mdc 文件，每个文件生成一个 rule 类型 SetupItem。
    """

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        rules_dir = _codebuddy_cn_home() / "rules"
        if not rules_dir.exists():
            return []

        items: list[SetupItem] = []
        for pattern in ("**/*.md", "**/*.mdc"):
            for filepath in rules_dir.glob(pattern):
                if not filepath.is_file():
                    continue
                try:
                    content = filepath.read_bytes()
                    sha = hashlib.sha256(content).hexdigest()
                    rel = filepath.relative_to(rules_dir).as_posix()
                    items.append(SetupItem(
                        id=f"codebuddy_cn_rule_{rel.replace('/', '_').replace('.', '_')}",
                        type="rule",
                        source="codebuddy-cn",
                        target_path=f"codebuddy-cn://rules/{rel}",
                        source_absolute_path=str(filepath),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
                except Exception as exc:
                    print(f"[warn] CodeBuddyCNRulesCollector: skip {filepath}: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddyCNSkillsCollector(Collector):
    """采集 CodeBuddy CN 的技能文件（~/.codebuddycn/skills/）。

    递归扫描 skills/ 下每个 skill 目录的所有文件，
    每个文件生成一个 skill 类型 SetupItem。
    """

    source = "codebuddy-cn"

    def collect(self) -> list[SetupItem]:
        skills_dir = _codebuddy_cn_home() / "skills"
        if not skills_dir.exists():
            return []

        items: list[SetupItem] = []
        seen_skip_dirs: set[str] = set()
        for filepath in skills_dir.rglob("*"):
            if not filepath.is_file():
                continue
            rel_parts = filepath.relative_to(skills_dir).parts
            rel = filepath.relative_to(skills_dir).as_posix()

            excluded_dir = next((p for p in rel_parts if p in _SKILL_EXCLUDE_DIRS), None)
            if excluded_dir:
                skill_name = rel_parts[0] if rel_parts else ""
                dir_key = f"{skill_name}/{excluded_dir}"
                if dir_key not in seen_skip_dirs:
                    seen_skip_dirs.add(dir_key)
                    hint = _SKILL_REINSTALL_HINTS.get(excluded_dir, "")
                    if hint:
                        print(f"[info] CodeBuddyCNSkillsCollector: skipping {dir_key}/ — {hint}")
                continue

            if filepath.suffix.lower() in _SKILL_EXCLUDE_EXTS:
                continue

            is_large_binary = (
                filepath.suffix.lower() in _SKILL_LARGE_BINARY_EXTS
                or ("bin" in rel_parts and not filepath.suffix)
            )
            if is_large_binary:
                hint = _SKILL_REINSTALL_HINTS.get("bin_binary", "")
                print(f"[info] CodeBuddyCNSkillsCollector: skipping binary {rel} — {hint}")
                continue

            try:
                content = filepath.read_bytes()
                sha = hashlib.sha256(content).hexdigest()
                items.append(SetupItem(
                    id=f"codebuddy_cn_skill_{rel.replace('/', '_').replace('.', '_')}",
                    type="skill",
                    source="codebuddy-cn",
                    target_path=f"codebuddy-cn://skills/{rel}",
                    source_absolute_path=str(filepath),
                    content_b64=base64.b64encode(content).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as exc:
                print(f"[warn] CodeBuddyCNSkillsCollector: skip {filepath}: {exc}")

        return items
