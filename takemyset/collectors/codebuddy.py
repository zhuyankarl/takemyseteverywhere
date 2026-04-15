"""CodeBuddy IDE（腾讯）全量配置采集器。

采集 ~/.codebuddy/ 下的：
  - MCP 配置 (mcp.json) + AI settings
  - 扩展插件列表 (extensions/)
  - 对话状态 (state.vscdb)
  - 规则文件 (rules/)
  - 技能文件 (skills/)
  - 全局设置 (settings.json)
  - MCP 工具禁用配置 (mcp-disabled-tools.json)
  - 自动化钩子 (hooks/)
  - 会话记录 (sessions/)
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import re
import sqlite3
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry, redact_dict
from takemyset.core.models import SetupItem, make_item_from_file

# CodeBuddy AI 相关的 settings.json 键前缀
_AI_KEY_PATTERNS = re.compile(
    r"^(CodeBuddy\.|codingcopilot\.|codebuddy\.)",
    re.IGNORECASE,
)

_SKILL_EXCLUDE_DIRS = {"node_modules", "__pycache__", ".git", ".venv", "venv"}
_SKILL_EXCLUDE_EXTS = {".pyc", ".pyo"}
_SKILL_LARGE_BINARY_EXTS = {
    ".exe", ".dll", ".so", ".dylib", ".node", ".bin", ".wasm",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp",
    ".mp3", ".mp4", ".wav", ".avi", ".mov",
    ".zip", ".tar", ".gz", ".7z", ".rar",
    ".ttf", ".otf", ".woff", ".woff2",
}
_SKILL_REINSTALL_HINTS: dict[str, str] = {
    "node_modules": "Run `npm install` in the skill's scripts/ directory to restore dependencies.",
    "bin_binary": "Download or reinstall the CLI tool. See the skill's SKILL.md for instructions.",
    "__pycache__": "",
}


def _codebuddy_home() -> Path:
    """返回 ~/.codebuddy 目录路径。"""
    return Path.home() / ".codebuddy"


def _codebuddy_user_dir() -> Path:
    """返回 CodeBuddy 的 User 配置目录（Roaming）。"""
    system = platform.system()

    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    if system == "Windows":
        return e(r"%APPDATA%\CodeBuddy\User")
    elif system == "Darwin":
        return e("~/Library/Application Support/CodeBuddy/User")
    else:
        return e("~/.config/CodeBuddy/User")


@CollectorRegistry.register
class CodeBuddyMCPCollector(Collector):
    """采集 CodeBuddy 的 MCP 配置和 AI 相关设置。"""

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []

        # 1. ~/.codebuddy/mcp.json（CodeBuddy 特有位置）
        mcp_path = _codebuddy_home() / "mcp.json"
        if mcp_path.exists():
            try:
                raw = json.loads(mcp_path.read_text(encoding="utf-8"))
                clean = redact_dict(raw) if isinstance(raw, dict) else raw
                clean_bytes = json.dumps(clean, ensure_ascii=False, indent=2).encode()
                sha = hashlib.sha256(clean_bytes).hexdigest()
                items.append(SetupItem(
                    id="codebuddy_mcp_json",
                    type="mcp",
                    source="codebuddy",
                    target_path="codebuddy://mcp.json",
                    source_absolute_path=str(mcp_path),
                    content_b64=base64.b64encode(clean_bytes).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as e:
                print(f"[warn] CodeBuddyMCPCollector: skip mcp.json: {e}")

        # 2. %APPDATA%/CodeBuddy/User/settings.json — 提取 AI 相关键
        settings_path = _codebuddy_user_dir() / "settings.json"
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
                            id="codebuddy_ai_settings",
                            type="mcp",
                            source="codebuddy",
                            target_path="codebuddy-user://settings_ai.json",
                            source_absolute_path=str(settings_path),
                            content_b64=base64.b64encode(clean_bytes).decode(),
                            sha256=sha,
                            overwrite_policy="skip",
                        ))
            except Exception as e:
                print(f"[warn] CodeBuddyMCPCollector: skip settings.json: {e}")

        return items


@CollectorRegistry.register
class CodeBuddyPluginCollector(Collector):
    """采集 CodeBuddy 的扩展插件列表（~/.codebuddy/extensions/）。"""

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        ext_dir = _codebuddy_home() / "extensions"
        if not ext_dir.exists():
            return []

        exts = [d.name for d in ext_dir.iterdir() if d.is_dir()]
        if not exts:
            return []

        content = json.dumps({"extensions": exts}, ensure_ascii=False, indent=2).encode()
        sha = hashlib.sha256(content).hexdigest()
        return [SetupItem(
            id="codebuddy_plugins",
            type="plugin",
            source="codebuddy",
            target_path="codebuddy://extensions.json",
            content_b64=base64.b64encode(content).decode(),
            sha256=sha,
            overwrite_policy="skip",
        )]


# AI 相关键名前缀过滤（用于 state.vscdb）
_VSCDB_AI_KEY_RE = re.compile(
    r"^(CodeBuddy\.|Tencent-Cloud\.|interactive\.|chat\.|memento/webviewView\.coding-copilot|secret://)",
    re.IGNORECASE,
)
# secret:// 前缀的键含 token，value 需脱敏
_SECRET_KEY_RE = re.compile(r"^secret://", re.IGNORECASE)


def _read_vscdb_ai_keys(db_path: Path) -> dict:
    """从 state.vscdb 的 ItemTable 读取 AI 相关键值，secret 值脱敏。"""
    result: dict = {}
    # 先尝试以只读 URI 模式打开（防止与运行中的 CodeBuddy 冲突）
    uri = db_path.as_uri() + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except Exception:
        con = sqlite3.connect(str(db_path))
    try:
        cur = con.cursor()
        cur.execute("SELECT key, value FROM ItemTable")
        for key, value in cur.fetchall():
            if not _VSCDB_AI_KEY_RE.match(key):
                continue
            if _SECRET_KEY_RE.match(key):
                result[key] = "<redacted>"
                continue
            # 尝试解析 JSON value，失败则保留字符串
            try:
                result[key] = json.loads(value) if value else value
            except Exception:
                result[key] = value
    finally:
        con.close()
    return result


@CollectorRegistry.register
class CodeBuddyChatStateCollector(Collector):
    """从 state.vscdb 提取 CodeBuddy AI 偏好设置和工作区对话状态。

    CodeBuddy 对话历史存储于云端，本地 state.vscdb 存有 AI 设置（CodeBuddy.settings）
    和工作区级对话模式（Tencent-Cloud.coding-copilot 等），采集后序列化为 JSON。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        user_dir = _codebuddy_user_dir()

        # 1. globalStorage/state.vscdb
        global_db = user_dir / "globalStorage" / "state.vscdb"
        if global_db.exists():
            try:
                data = _read_vscdb_ai_keys(global_db)
                if data:
                    content = json.dumps(data, ensure_ascii=False, indent=2).encode()
                    sha = hashlib.sha256(content).hexdigest()
                    items.append(SetupItem(
                        id="codebuddy_global_chat_state",
                        type="chat_state",
                        source="codebuddy",
                        target_path="codebuddy-user://globalStorage/chat_state.json",
                        source_absolute_path=str(global_db),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
            except Exception as e:
                print(f"[warn] CodeBuddyChatStateCollector: skip globalStorage: {e}")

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
                        id=f"codebuddy_ws_chat_state_{ws_dir.name}",
                        type="chat_state",
                        source="codebuddy",
                        target_path=f"codebuddy-user://workspaceStorage/{ws_dir.name}/chat_state.json",
                        source_absolute_path=str(ws_db),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
                except Exception as e:
                    print(f"[warn] CodeBuddyChatStateCollector: skip ws {ws_dir.name}: {e}")

        return items


@CollectorRegistry.register
class CodeBuddyVscdbCollector(Collector):
    """将 CodeBuddy globalStorage/state.vscdb 整体打包为 binary item。

    支持同版本迁移时直接覆盖还原，overwrite_policy 默认 skip 防止误覆盖。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        db_path = _codebuddy_user_dir() / "globalStorage" / "state.vscdb"
        if not db_path.exists():
            return []
        try:
            return [make_item_from_file(
                item_id="codebuddy_global_state_vscdb",
                item_type="binary",
                source="codebuddy",
                target_path="codebuddy-user://globalStorage/state.vscdb",
                absolute_path=db_path,
                overwrite_policy="skip",
            )]
        except Exception as e:
            print(f"[warn] CodeBuddyVscdbCollector: {e}")
            return []


@CollectorRegistry.register
class CodeBuddyRulesCollector(Collector):
    """采集 CodeBuddy 的规则文件（~/.codebuddy/rules/）。

    扫描 rules/ 下的 **/*.md 和 **/*.mdc 文件，每个文件生成一个 rule 类型 SetupItem。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        rules_dir = _codebuddy_home() / "rules"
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
                        id=f"codebuddy_rule_{rel.replace('/', '_').replace('.', '_')}",
                        type="rule",
                        source="codebuddy",
                        target_path=f"codebuddy://rules/{rel}",
                        source_absolute_path=str(filepath),
                        content_b64=base64.b64encode(content).decode(),
                        sha256=sha,
                        overwrite_policy="skip",
                    ))
                except Exception as exc:
                    print(f"[warn] CodeBuddyRulesCollector: skip {filepath}: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddySkillsCollector(Collector):
    """采集 CodeBuddy 的技能文件（~/.codebuddy/skills/）。

    递归扫描 skills/ 下每个 skill 目录的所有文件，
    每个文件生成一个 skill 类型 SetupItem。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        skills_dir = _codebuddy_home() / "skills"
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
                        print(f"[info] CodeBuddySkillsCollector: skipping {dir_key}/ — {hint}")
                continue

            if filepath.suffix.lower() in _SKILL_EXCLUDE_EXTS:
                continue

            is_large_binary = (
                filepath.suffix.lower() in _SKILL_LARGE_BINARY_EXTS
                or ("bin" in rel_parts and not filepath.suffix)
            )
            if is_large_binary:
                hint = _SKILL_REINSTALL_HINTS.get("bin_binary", "")
                print(f"[info] CodeBuddySkillsCollector: skipping binary {rel} — {hint}")
                continue

            try:
                content = filepath.read_bytes()
                sha = hashlib.sha256(content).hexdigest()
                items.append(SetupItem(
                    id=f"codebuddy_skill_{rel.replace('/', '_').replace('.', '_')}",
                    type="skill",
                    source="codebuddy",
                    target_path=f"codebuddy://skills/{rel}",
                    source_absolute_path=str(filepath),
                    content_b64=base64.b64encode(content).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as exc:
                print(f"[warn] CodeBuddySkillsCollector: skip {filepath}: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddySettingsCollector(Collector):
    """采集 ~/.codebuddy/settings.json 全局设置。

    包含模型选择、enabledPlugins、sandbox 规则、trustedDirectories、agentTeam 配置等。
    注意：这是 ~/.codebuddy/settings.json，与 %APPDATA%/CodeBuddy/User/settings.json 不同。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        settings_path = _codebuddy_home() / "settings.json"
        if not settings_path.exists():
            return []

        try:
            raw = json.loads(settings_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return []
            content = json.dumps(raw, ensure_ascii=False, indent=2).encode()
            sha = hashlib.sha256(content).hexdigest()
            return [SetupItem(
                id="codebuddy_settings_json",
                type="mcp",
                source="codebuddy",
                target_path="codebuddy://settings.json",
                source_absolute_path=str(settings_path),
                content_b64=base64.b64encode(content).decode(),
                sha256=sha,
                overwrite_policy="merge",
            )]
        except Exception as exc:
            print(f"[warn] CodeBuddySettingsCollector: skip settings.json: {exc}")
            return []


@CollectorRegistry.register
class CodeBuddyMCPDisabledToolsCollector(Collector):
    """采集 ~/.codebuddy/mcp-disabled-tools.json MCP 工具禁用配置。"""

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        path = _codebuddy_home() / "mcp-disabled-tools.json"
        if not path.exists():
            return []

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            content = json.dumps(raw, ensure_ascii=False, indent=2).encode()
            sha = hashlib.sha256(content).hexdigest()
            return [SetupItem(
                id="codebuddy_mcp_disabled_tools",
                type="mcp",
                source="codebuddy",
                target_path="codebuddy://mcp-disabled-tools.json",
                source_absolute_path=str(path),
                content_b64=base64.b64encode(content).decode(),
                sha256=sha,
                overwrite_policy="skip",
            )]
        except Exception as exc:
            print(f"[warn] CodeBuddyMCPDisabledToolsCollector: skip: {exc}")
            return []


@CollectorRegistry.register
class CodeBuddyHooksCollector(Collector):
    """采集 CodeBuddy 的自动化钩子（~/.codebuddy/hooks/）。

    递归扫描 hooks/ 下所有文件（.cmd、脚本等），
    每个文件生成一个 rule 类型 SetupItem。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        hooks_dir = _codebuddy_home() / "hooks"
        if not hooks_dir.exists():
            return []

        items: list[SetupItem] = []
        for filepath in hooks_dir.rglob("*"):
            if not filepath.is_file():
                continue
            try:
                content = filepath.read_bytes()
                sha = hashlib.sha256(content).hexdigest()
                rel = filepath.relative_to(hooks_dir).as_posix()
                items.append(SetupItem(
                    id=f"codebuddy_hook_{rel.replace('/', '_').replace('.', '_')}",
                    type="rule",
                    source="codebuddy",
                    target_path=f"codebuddy://hooks/{rel}",
                    source_absolute_path=str(filepath),
                    content_b64=base64.b64encode(content).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as exc:
                print(f"[warn] CodeBuddyHooksCollector: skip {filepath}: {exc}")

        return items


@CollectorRegistry.register
class CodeBuddySessionsCollector(Collector):
    """采集 CodeBuddy 的会话记录（~/.codebuddy/sessions/）。

    扫描 sessions/ 下的 .json 和 .md 文件（session.meta.json、summary.md、turn-*.md），
    每个文件生成一个 memory 类型 SetupItem。
    """

    source = "codebuddy"

    def collect(self) -> list[SetupItem]:
        sessions_dir = _codebuddy_home() / "sessions"
        if not sessions_dir.exists():
            return []

        items: list[SetupItem] = []
        for filepath in sessions_dir.rglob("*"):
            if not filepath.is_file():
                continue
            if filepath.suffix.lower() not in (".json", ".md"):
                continue
            try:
                content = filepath.read_bytes()
                sha = hashlib.sha256(content).hexdigest()
                rel = filepath.relative_to(sessions_dir).as_posix()
                items.append(SetupItem(
                    id=f"codebuddy_session_{rel.replace('/', '_').replace('.', '_')}",
                    type="memory",
                    source="codebuddy",
                    target_path=f"codebuddy://sessions/{rel}",
                    source_absolute_path=str(filepath),
                    content_b64=base64.b64encode(content).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
            except Exception as exc:
                print(f"[warn] CodeBuddySessionsCollector: skip {filepath}: {exc}")

        return items
