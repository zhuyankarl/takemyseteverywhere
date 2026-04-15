"""Trae 和 CodeBuddy 采集器测试。"""

from __future__ import annotations

import base64
import json
import sqlite3
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from takemyset.collectors.trae import TraeMCPCollector, TraePluginCollector
from takemyset.collectors.codebuddy import (
    CodeBuddyMCPCollector,
    CodeBuddyPluginCollector,
    CodeBuddyChatStateCollector,
    CodeBuddyVscdbCollector,
)
from takemyset.core.path_resolver import PathResolver, _BUILTIN_NAMESPACES


# ---------------------------------------------------------------------------
# PathResolver: 新 namespace 注册验证
# ---------------------------------------------------------------------------

class TestNewNamespaces:
    def test_trae_cn_namespace_registered(self):
        assert "trae-cn" in _BUILTIN_NAMESPACES

    def test_trae_namespace_registered(self):
        assert "trae" in _BUILTIN_NAMESPACES

    def test_codebuddy_namespace_registered(self):
        assert "codebuddy" in _BUILTIN_NAMESPACES

    def test_codebuddy_user_namespace_registered(self):
        assert "codebuddy-user" in _BUILTIN_NAMESPACES

    @pytest.mark.parametrize("ns", ["trae-cn", "trae", "codebuddy", "codebuddy-user"])
    def test_namespace_has_all_os_keys(self, ns):
        table = _BUILTIN_NAMESPACES[ns]
        assert "Windows" in table
        assert "Darwin" in table
        assert "Linux" in table

    def test_trae_cn_resolve_windows(self):
        resolver = PathResolver()
        with patch.object(resolver, "_os", "Windows"):
            with patch("takemyset.core.path_resolver._expand") as mock_expand:
                mock_expand.return_value = Path("C:/Users/test/AppData/Roaming/Trae CN/User")
                base = resolver.base_dir("trae-cn")
                mock_expand.assert_called_once()

    def test_codebuddy_resolve_darwin(self):
        resolver = PathResolver()
        with patch.object(resolver, "_os", "Darwin"):
            with patch("takemyset.core.path_resolver._expand") as mock_expand:
                mock_expand.return_value = Path("/Users/test/.codebuddy")
                base = resolver.base_dir("codebuddy")
                mock_expand.assert_called_once()


# ---------------------------------------------------------------------------
# TraeMCPCollector
# ---------------------------------------------------------------------------

class TestTraeMCPCollector:
    def _make_collector(self):
        return TraeMCPCollector()

    def test_collect_empty_when_no_dirs(self, tmp_path):
        collector = self._make_collector()
        with patch("takemyset.collectors.trae._trae_user_dirs") as mock_dirs:
            mock_dirs.return_value = [("trae-cn", tmp_path / "nonexistent")]
            items = collector.collect()
        assert items == []

    def test_collect_mcp_json(self, tmp_path):
        user_dir = tmp_path / "trae-cn" / "User"
        user_dir.mkdir(parents=True)
        mcp_data = {"mcpServers": {"myServer": {"command": "node", "apiKey": "secret123"}}}
        (user_dir / "mcp.json").write_text(json.dumps(mcp_data), encoding="utf-8")

        collector = self._make_collector()
        with patch("takemyset.collectors.trae._trae_user_dirs") as mock_dirs:
            mock_dirs.return_value = [("trae-cn", user_dir)]
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.type == "mcp"
        assert item.source == "trae-cn"
        assert item.target_path == "trae-cn://mcp.json"
        # 验证脱敏
        content = json.loads(base64.b64decode(item.content_b64))
        assert content["mcpServers"]["myServer"]["apiKey"] == "***REDACTED***"
        assert content["mcpServers"]["myServer"]["command"] == "node"

    def test_collect_skips_settings_without_mcp(self, tmp_path):
        user_dir = tmp_path / "trae" / "User"
        user_dir.mkdir(parents=True)
        settings = {"editor.fontSize": 14, "theme": "dark"}
        (user_dir / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = self._make_collector()
        with patch("takemyset.collectors.trae._trae_user_dirs") as mock_dirs:
            mock_dirs.return_value = [("trae", user_dir)]
            items = collector.collect()

        assert items == []

    def test_collect_settings_with_mcp_servers(self, tmp_path):
        user_dir = tmp_path / "trae" / "User"
        user_dir.mkdir(parents=True)
        settings = {"editor.fontSize": 14, "mcpServers": {"srv": {"command": "go"}}}
        (user_dir / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = self._make_collector()
        with patch("takemyset.collectors.trae._trae_user_dirs") as mock_dirs:
            mock_dirs.return_value = [("trae", user_dir)]
            items = collector.collect()

        assert len(items) == 1
        assert items[0].target_path == "trae://settings.json"

    def test_collect_both_versions(self, tmp_path):
        for ns in ("trae-cn", "trae"):
            d = tmp_path / ns / "User"
            d.mkdir(parents=True)
            (d / "mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")

        collector = self._make_collector()
        with patch("takemyset.collectors.trae._trae_user_dirs") as mock_dirs:
            mock_dirs.return_value = [
                ("trae-cn", tmp_path / "trae-cn" / "User"),
                ("trae",    tmp_path / "trae" / "User"),
            ]
            items = collector.collect()

        assert len(items) == 2
        sources = {i.source for i in items}
        assert sources == {"trae-cn", "trae"}


# ---------------------------------------------------------------------------
# TraePluginCollector
# ---------------------------------------------------------------------------

class TestTraePluginCollector:
    def test_collect_empty_no_ext_dir(self, tmp_path):
        collector = TraePluginCollector()
        with patch("takemyset.collectors.trae._trae_ext_dirs") as mock_dirs, \
             patch("takemyset.collectors.trae._trae_cmds") as mock_cmds:
            mock_dirs.return_value = [("trae-cn", tmp_path / "nonexistent")]
            mock_cmds.return_value = []
            items = collector.collect()
        assert items == []

    def test_collect_plugins_from_dir(self, tmp_path):
        ext_dir = tmp_path / "trae-cn" / "extensions"
        ext_dir.mkdir(parents=True)
        for ext in ["ms-python.python-1.0.0", "prettier.prettier-2.0.0"]:
            (ext_dir / ext).mkdir()

        collector = TraePluginCollector()
        with patch("takemyset.collectors.trae._trae_ext_dirs") as mock_dirs, \
             patch("takemyset.collectors.trae._run_list_extensions", return_value=None), \
             patch("takemyset.collectors.trae._trae_cmds") as mock_cmds:
            mock_dirs.return_value = [("trae-cn", ext_dir)]
            mock_cmds.return_value = [("trae-cn", ["trae-cn", "--list-extensions"])]
            items = collector.collect()

        assert len(items) == 1
        content = json.loads(base64.b64decode(items[0].content_b64))
        assert set(content["extensions"]) == {"ms-python.python-1.0.0", "prettier.prettier-2.0.0"}
        assert items[0].target_path == "trae-cn://extensions.json"
        assert items[0].type == "plugin"


# ---------------------------------------------------------------------------
# CodeBuddyMCPCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyMCPCollector:
    def test_collect_empty_no_files(self, tmp_path):
        collector = CodeBuddyMCPCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "cb"), \
             patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path / "cbuser"):
            items = collector.collect()
        assert items == []

    def test_collect_mcp_json(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        cb_home.mkdir()
        mcp_data = {"mcpServers": {"mcp1": {"command": "python", "token": "tok_secret"}}}
        (cb_home / "mcp.json").write_text(json.dumps(mcp_data), encoding="utf-8")

        collector = CodeBuddyMCPCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path / "nonexistent"):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_mcp_json"
        assert item.target_path == "codebuddy://mcp.json"
        assert item.type == "mcp"
        assert item.source == "codebuddy"
        content = json.loads(base64.b64decode(item.content_b64))
        assert content["mcpServers"]["mcp1"]["token"] == "***REDACTED***"
        assert content["mcpServers"]["mcp1"]["command"] == "python"

    def test_collect_ai_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        cb_home.mkdir()
        cb_user = tmp_path / "cbuser"
        cb_user.mkdir()
        settings = {
            "editor.fontSize": 14,
            "CodeBuddy.preferredLanguage": "zh-cn",
            "codingcopilot.selectedCompletionModel": "some-model",
            "git.autofetch": True,
        }
        (cb_user / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = CodeBuddyMCPCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=cb_user):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_ai_settings"
        assert item.target_path == "codebuddy-user://settings_ai.json"
        content = json.loads(base64.b64decode(item.content_b64))
        assert "CodeBuddy.preferredLanguage" in content
        assert "codingcopilot.selectedCompletionModel" in content
        # 非 AI 键不应出现
        assert "editor.fontSize" not in content
        assert "git.autofetch" not in content

    def test_collect_both_mcp_and_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        cb_home.mkdir()
        cb_user = tmp_path / "cbuser"
        cb_user.mkdir()
        (cb_home / "mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
        settings = {"CodeBuddy.feature": "on"}
        (cb_user / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = CodeBuddyMCPCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=cb_user):
            items = collector.collect()

        assert len(items) == 2
        target_paths = {i.target_path for i in items}
        assert "codebuddy://mcp.json" in target_paths
        assert "codebuddy-user://settings_ai.json" in target_paths

    def test_collect_no_ai_keys_in_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        cb_home.mkdir()
        cb_user = tmp_path / "cbuser"
        cb_user.mkdir()
        settings = {"editor.fontSize": 14, "git.autofetch": True}
        (cb_user / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = CodeBuddyMCPCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=cb_user):
            items = collector.collect()

        assert items == []


# ---------------------------------------------------------------------------
# CodeBuddyPluginCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyPluginCollector:
    def test_collect_empty_no_ext_dir(self, tmp_path):
        collector = CodeBuddyPluginCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_collect_plugins(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        ext_dir = cb_home / "extensions"
        ext_dir.mkdir(parents=True)
        for ext in ["anthropic.claude-code-2.1.76", "ms-python.python-2026.4.0-universal"]:
            (ext_dir / ext).mkdir()

        collector = CodeBuddyPluginCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_plugins"
        assert item.target_path == "codebuddy://extensions.json"
        assert item.type == "plugin"
        assert item.source == "codebuddy"
        content = json.loads(base64.b64decode(item.content_b64))
        assert set(content["extensions"]) == {
            "anthropic.claude-code-2.1.76",
            "ms-python.python-2026.4.0-universal",
        }

    def test_collect_empty_ext_dir(self, tmp_path):
        cb_home = tmp_path / ".codebuddy"
        (cb_home / "extensions").mkdir(parents=True)

        collector = CodeBuddyPluginCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb_home):
            items = collector.collect()

        assert items == []


# ---------------------------------------------------------------------------
# CodeBuddyChatStateCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyChatStateCollector:

    def _make_vscdb(self, tmp_path: Path, rows: list[tuple]) -> Path:
        """在 tmp_path 创建 state.vscdb 并插入若干 (key, value) 行。"""
        db = tmp_path / "state.vscdb"
        con = sqlite3.connect(str(db))
        con.execute("CREATE TABLE ItemTable (key TEXT PRIMARY KEY, value TEXT)")
        con.executemany("INSERT INTO ItemTable VALUES (?, ?)", rows)
        con.commit()
        con.close()
        return db

    def test_missing_db_returns_empty(self, tmp_path):
        collector = CodeBuddyChatStateCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir",
                   return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_extracts_ai_keys_from_global(self, tmp_path):
        gs_dir = tmp_path / "globalStorage"
        gs_dir.mkdir(parents=True)
        rows = [
            ("CodeBuddy.settings", json.dumps({"chat": {"defaultMode": "Agent"}})),
            ("Tencent-Cloud.coding-copilot", json.dumps({"chatSelectedMode": "craft"})),
            ("colorThemeData", "dark"),   # 不应被采集
            ("interactive.sessions", "[]"),
        ]
        self._make_vscdb(gs_dir, rows)

        collector = CodeBuddyChatStateCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_global_chat_state"
        assert item.type == "chat_state"
        assert item.target_path == "codebuddy-user://globalStorage/chat_state.json"
        data = json.loads(base64.b64decode(item.content_b64))
        assert "CodeBuddy.settings" in data
        assert "Tencent-Cloud.coding-copilot" in data
        assert "interactive.sessions" in data
        assert "colorThemeData" not in data

    def test_secret_keys_are_redacted(self, tmp_path):
        gs_dir = tmp_path / "globalStorage"
        gs_dir.mkdir(parents=True)
        rows = [
            ('secret://{"extensionId":"tencent-cloud.coding-copilot","key":"token"}', "supersecret"),
            ("CodeBuddy.settings", "{}"),
        ]
        self._make_vscdb(gs_dir, rows)

        collector = CodeBuddyChatStateCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        data = json.loads(base64.b64decode(items[0].content_b64))
        secret_key = 'secret://{"extensionId":"tencent-cloud.coding-copilot","key":"token"}'
        assert data[secret_key] == "<redacted>"

    def test_workspace_dbs_collected(self, tmp_path):
        gs_dir = tmp_path / "globalStorage"
        gs_dir.mkdir(parents=True)
        # global db — no AI keys
        self._make_vscdb(gs_dir, [("colorThemeData", "dark")])

        ws_dir = tmp_path / "workspaceStorage" / "abc123"
        ws_dir.mkdir(parents=True)
        self._make_vscdb(ws_dir, [
            ("chat.workspaceTransfer", "{}"),
            ("irrelevant.key", "x"),
        ])

        collector = CodeBuddyChatStateCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        assert items[0].id == "codebuddy_ws_chat_state_abc123"
        assert "workspaceStorage/abc123" in items[0].target_path


# ---------------------------------------------------------------------------
# CodeBuddyVscdbCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyVscdbCollector:

    def test_missing_file_returns_empty(self, tmp_path):
        collector = CodeBuddyVscdbCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir",
                   return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_small_file_inline_b64(self, tmp_path):
        gs_dir = tmp_path / "globalStorage"
        gs_dir.mkdir(parents=True)
        db = gs_dir / "state.vscdb"
        db.write_bytes(b"SQLite format 3\x00" + b"\x00" * 100)

        collector = CodeBuddyVscdbCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_global_state_vscdb"
        assert item.type == "binary"
        assert item.target_path == "codebuddy-user://globalStorage/state.vscdb"
        assert item.overwrite_policy == "skip"
        assert item.content_b64 is not None
        raw = base64.b64decode(item.content_b64)
        assert raw[:16] == b"SQLite format 3\x00"
