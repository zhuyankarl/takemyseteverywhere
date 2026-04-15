"""PathResolver: 语义路径 ↔ 绝对路径双向转换。"""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path
from typing import Optional

# --------------------------------------------------------------------------- #
# 内置 namespace 注册表
# 格式：namespace_key -> {os: base_dir_template}
# --------------------------------------------------------------------------- #
_BUILTIN_NAMESPACES: dict[str, dict[str, str]] = {
    "claude": {
        "Windows": r"%USERPROFILE%\.claude",
        "Darwin":  "~/.claude",
        "Linux":   "~/.claude",
    },
    "vscode": {
        "Windows": r"%APPDATA%\Code\User",
        "Darwin":  "~/Library/Application Support/Code/User",
        "Linux":   "~/.config/Code/User",
    },
    "cursor": {
        "Windows": r"%APPDATA%\Cursor\User",
        "Darwin":  "~/Library/Application Support/Cursor/User",
        "Linux":   "~/.config/Cursor/User",
    },
    "windsurf": {
        "Windows": r"%APPDATA%\Windsurf\User",
        "Darwin":  "~/Library/Application Support/Windsurf/User",
        "Linux":   "~/.config/Windsurf/User",
    },
    "kimi": {
        "Windows": r"%APPDATA%\kimi-code",
        "Darwin":  "~/.kimi-code",
        "Linux":   "~/.kimi-code",
    },
    "trae-cn": {
        "Windows": r"%APPDATA%\Trae CN\User",
        "Darwin":  "~/Library/Application Support/Trae CN/User",
        "Linux":   "~/.config/Trae CN/User",
    },
    "trae": {
        "Windows": r"%APPDATA%\Trae\User",
        "Darwin":  "~/Library/Application Support/Trae/User",
        "Linux":   "~/.config/Trae/User",
    },
    "codebuddy": {
        "Windows": r"%USERPROFILE%\.codebuddy",
        "Darwin":  "~/.codebuddy",
        "Linux":   "~/.codebuddy",
    },
    "codebuddy-user": {
        "Windows": r"%APPDATA%\CodeBuddy\User",
        "Darwin":  "~/Library/Application Support/CodeBuddy/User",
        "Linux":   "~/.config/CodeBuddy/User",
    },
    "codebuddy-cn": {
        "Windows": r"%USERPROFILE%\.codebuddycn",
        "Darwin":  "~/.codebuddycn",
        "Linux":   "~/.codebuddycn",
    },
    "codebuddy-cn-user": {
        "Windows": r"%APPDATA%\CodeBuddy CN\User",
        "Darwin":  "~/Library/Application Support/CodeBuddy CN/User",
        "Linux":   "~/.config/CodeBuddy CN/User",
    },
    "home": {
        "Windows": r"%USERPROFILE%",
        "Darwin":  "~",
        "Linux":   "~",
    },
}

_CONFIG_FILE = Path.home() / ".takemyset" / "config.toml"


def _expand(template: str) -> Path:
    """展开环境变量和 ~ 为绝对路径。"""
    return Path(os.path.expandvars(os.path.expanduser(template)))


def _load_user_overrides() -> dict[str, str]:
    """读取 ~/.takemyset/config.toml 中 [paths] 节的覆盖配置。"""
    if not _CONFIG_FILE.exists():
        return {}
    try:
        # 不引入 tomllib 外部依赖；Python 3.11+ 内置，3.10 用简单解析
        if sys.version_info >= (3, 11):
            import tomllib
            with open(_CONFIG_FILE, "rb") as f:
                data = tomllib.load(f)
        else:
            # 简单解析：只处理 [paths] 节，格式 "ns://" = "/some/path"
            data = _simple_toml_paths(_CONFIG_FILE)
        return {k.rstrip("/").lstrip('"').rstrip('"'): v
                for k, v in data.get("paths", {}).items()}
    except Exception:
        return {}


def _simple_toml_paths(config_file: Path) -> dict:
    """极简 TOML [paths] 解析，仅用于 Python 3.10 兼容。"""
    result: dict[str, dict] = {}
    section = None
    for line in config_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            result.setdefault(section, {})
        elif "=" in line and section:
            k, _, v = line.partition("=")
            k = k.strip().strip('"')
            v = v.strip().strip('"')
            result[section][k] = v
    return result


class ResolveError(Exception):
    """路径解析失败。"""
    def __init__(self, message: str, kind: str = "unresolved"):
        super().__init__(message)
        self.kind = kind  # "unresolved" | "target_not_found"


class PathResolver:
    """
    语义路径解析器。

    语义路径格式：  <namespace>://<相对路径>
    例如：          claude://rules/myRule.md
    """

    def __init__(self):
        self._os = platform.system()  # "Windows" | "Darwin" | "Linux"
        self._overrides = _load_user_overrides()

    def base_dir(self, namespace: str) -> Path:
        """返回 namespace 在当前 OS 下的基础目录。"""
        # 用户覆盖优先
        if namespace in self._overrides:
            return _expand(self._overrides[namespace])

        table = _BUILTIN_NAMESPACES.get(namespace)
        if table is None:
            raise ResolveError(
                f"Unknown namespace '{namespace}://'. "
                f"Add it to ~/.takemyset/config.toml under [paths].",
                kind="unresolved",
            )
        template = table.get(self._os) or table.get("Linux", "~")
        return _expand(template)

    def resolve(self, semantic_path: str) -> Path:
        """
        将语义路径解析为当前机器的绝对路径。
        失败时抛出 ResolveError（kind="unresolved" 或 "target_not_found"）。
        """
        if "://" not in semantic_path:
            raise ResolveError(
                f"Invalid semantic path (missing namespace): {semantic_path!r}",
                kind="unresolved",
            )
        namespace, _, rel = semantic_path.partition("://")
        base = self.base_dir(namespace)
        return base / rel

    def normalize(self, absolute_path: Path) -> str:
        """
        将绝对路径规范化为语义路径。
        无法匹配任何 namespace 时降级为 home://。
        """
        absolute_path = absolute_path.resolve()
        # 按 namespace 匹配（优先用户覆盖，然后内置）
        candidates: list[tuple[str, Path]] = []

        for ns in self._overrides:
            try:
                base = _expand(self._overrides[ns]).resolve()
                candidates.append((ns, base))
            except Exception:
                pass

        for ns, table in _BUILTIN_NAMESPACES.items():
            template = table.get(self._os) or table.get("Linux", "~")
            try:
                base = _expand(template).resolve()
                candidates.append((ns, base))
            except Exception:
                pass

        # 找最长匹配（最具体的 namespace）
        best_ns: Optional[str] = None
        best_base: Optional[Path] = None
        for ns, base in candidates:
            try:
                absolute_path.relative_to(base)
                if best_base is None or len(str(base)) > len(str(best_base)):
                    best_ns = ns
                    best_base = base
            except ValueError:
                continue

        if best_ns and best_base:
            rel = absolute_path.relative_to(best_base)
            return f"{best_ns}://{rel.as_posix()}"

        # 降级：相对于 HOME
        try:
            home = Path.home().resolve()
            rel = absolute_path.relative_to(home)
            return f"home://{rel.as_posix()}"
        except ValueError:
            # 完全无法匹配，原样返回带 home 前缀
            return f"home://{absolute_path.as_posix()}"
