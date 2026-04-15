"""Trae IDE（字节跳动）MCP 配置和插件列表采集器。

支持 Trae CN（国内版，目录名 'Trae CN'）和 Trae 国际版（目录名 'Trae'）。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry, redact_dict
from takemyset.core.models import SetupItem


def _trae_user_dirs() -> list[tuple[str, Path]]:
    """返回 Trae 各版本的 User 配置目录候选列表，(namespace, path)。"""
    system = platform.system()

    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    if system == "Windows":
        return [
            ("trae-cn", e(r"%APPDATA%\Trae CN\User")),
            ("trae",    e(r"%APPDATA%\Trae\User")),
        ]
    elif system == "Darwin":
        return [
            ("trae-cn", e("~/Library/Application Support/Trae CN/User")),
            ("trae",    e("~/Library/Application Support/Trae/User")),
        ]
    else:
        return [
            ("trae-cn", e("~/.config/Trae CN/User")),
            ("trae",    e("~/.config/Trae/User")),
        ]


def _trae_ext_dirs() -> list[tuple[str, Path]]:
    """返回 Trae 各版本的扩展目录候选列表。"""
    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    return [
        ("trae-cn", e("~/.trae-cn/extensions")),
        ("trae",    e("~/.trae/extensions")),
    ]


def _trae_cmds() -> list[tuple[str, list[str]]]:
    return [
        ("trae-cn", ["trae-cn", "--list-extensions"]),
        ("trae",    ["trae",    "--list-extensions"]),
    ]


def _run_list_extensions(cmd: list[str]) -> list[str] | None:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            return [ln.strip() for ln in result.stdout.splitlines() if ln.strip()]
    except Exception:
        pass
    return None


@CollectorRegistry.register
class TraeMCPCollector(Collector):
    """采集 Trae CN / Trae 的 MCP 服务器配置。"""

    source = "trae-cn"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        for ns, user_dir in _trae_user_dirs():
            for fname in ("mcp.json", "settings.json"):
                fpath = user_dir / fname
                if not fpath.exists():
                    continue
                try:
                    raw = json.loads(fpath.read_text(encoding="utf-8"))
                except Exception:
                    continue

                mcp_data = None
                if fname == "mcp.json":
                    mcp_data = raw
                elif isinstance(raw, dict) and ("mcpServers" in raw or "mcp" in raw):
                    mcp_data = raw.get("mcpServers") or raw.get("mcp")

                if mcp_data is None:
                    continue

                clean = redact_dict(mcp_data) if isinstance(mcp_data, dict) else mcp_data
                clean_bytes = json.dumps(clean, ensure_ascii=False, indent=2).encode()
                sha = hashlib.sha256(clean_bytes).hexdigest()

                items.append(SetupItem(
                    id=f"{ns}_mcp_{fname.replace('.', '_')}",
                    type="mcp",
                    source=ns,
                    target_path=f"{ns}://{fname}",
                    source_absolute_path=str(fpath),
                    content_b64=base64.b64encode(clean_bytes).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
        return items


@CollectorRegistry.register
class TraePluginCollector(Collector):
    """采集 Trae CN / Trae 的扩展插件列表。"""

    source = "trae-cn"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []

        for ns, ext_dir in _trae_ext_dirs():
            # 优先尝试 CLI
            exts: list[str] | None = None
            for cli_ns, cmd in _trae_cmds():
                if cli_ns == ns:
                    exts = _run_list_extensions(cmd)
                    break

            # 降级：扫目录
            if exts is None and ext_dir.exists():
                exts = [d.name for d in ext_dir.iterdir() if d.is_dir()]

            if not exts:
                continue

            content = json.dumps({"extensions": exts}, ensure_ascii=False, indent=2).encode()
            sha = hashlib.sha256(content).hexdigest()
            items.append(SetupItem(
                id=f"{ns}_plugins",
                type="plugin",
                source=ns,
                target_path=f"{ns}://extensions.json",
                content_b64=base64.b64encode(content).decode(),
                sha256=sha,
                overwrite_policy="skip",
            ))

        return items
