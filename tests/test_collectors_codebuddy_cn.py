"""CodeBuddy CN 版本采集器测试。"""

from __future__ import annotations

import base64
import json
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest

from takemyset.collectors.codebuddy_cn import (
    CodeBuddyCNMCPCollector,
    CodeBuddyCNPluginCollector,
    CodeBuddyCNChatStateCollector,
    CodeBuddyCNVscdbCollector,
    CodeBuddyCNRulesCollector,
    CodeBuddyCNSkillsCollector,
)
from takemyset.core.path_resolver import PathResolver, _BUILTIN_NAMESPACES


# ---------------------------------------------------------------------------
# PathResolver: CodeBuddy CN namespace 注册验证
# ---------------------------------------------------------------------------

class TestCodeBuddyCNNamespaces:
    def test_codebuddy_cn_namespace_registered(self):
        assert "codebuddy-cn" in _BUILTIN_NAMESPACES

    def test_codebuddy_cn_user_namespace_registered(self):
        assert "codebuddy-cn-user" in _BUILTIN_NAMESPACES

    @pytest.mark.parametrize("ns", ["codebuddy-cn", "codebuddy-cn-user"])
    def test_namespace_has_all_os_keys(self, ns):
        table = _BUILTIN_NAMESPACES[ns]
        assert "Windows" in table
        assert "Darwin" in table
        assert "Linux" in table

    def test_codebuddy_cn_resolve_windows(self):
        resolver = PathResolver()
        with patch.object(resolver, "_os", "Windows"):
            with patch("takemyset.core.path_resolver._expand") as mock_expand:
                mock_expand.return_value = Path("C:/Users/test/.codebuddycn")
                base = resolver.base_dir("codebuddy-cn")
                mock_expand.assert_called_once()

    def test_codebuddy_cn_user_resolve_darwin(self):
        resolver = PathResolver()
        with patch.object(resolver, "_os", "Darwin"):
            with patch("takemyset.core.path_resolver._expand") as mock_expand:
                mock_expand.return_value = Path("/Users/test/Library/Application Support/CodeBuddy CN/User")
                base = resolver.base_dir("codebuddy-cn-user")
                mock_expand.assert_called_once()

    def test_codebuddy_cn_resolve_linux(self):
        resolver = PathResolver()
        with patch.object(resolver, "_os", "Linux"):
            with patch("takemyset.core.path_resolver._expand") as mock_expand:
                mock_expand.return_value = Path("/home/test/.codebuddycn")
                base = resolver.base_dir("codebuddy-cn")
                mock_expand.assert_called_once()


# ---------------------------------------------------------------------------
# CodeBuddyCNMCPCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNMCPCollector:
    def test_collect_empty_no_files(self, tmp_path):
        collector = CodeBuddyCNMCPCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=tmp_path / "cb"), \
             patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path / "cbuser"):
            items = collector.collect()
        assert items == []

    def test_collect_mcp_json(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        cb_home.mkdir()
        mcp_data = {"mcpServers": {"mcp1": {"command": "python", "token": "tok_secret"}}}
        (cb_home / "mcp.json").write_text(json.dumps(mcp_data), encoding="utf-8")

        collector = CodeBuddyCNMCPCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path / "nonexistent"):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_cn_mcp_json"
        assert item.target_path == "codebuddy-cn://mcp.json"
        assert item.type == "mcp"
        assert item.source == "codebuddy-cn"
        content = json.loads(base64.b64decode(item.content_b64))
        assert content["mcpServers"]["mcp1"]["token"] == "***REDACTED***"
        assert content["mcpServers"]["mcp1"]["command"] == "python"

    def test_collect_ai_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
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

        collector = CodeBuddyCNMCPCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=cb_user):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_cn_ai_settings"
        assert item.target_path == "codebuddy-cn-user://settings_ai.json"
        content = json.loads(base64.b64decode(item.content_b64))
        assert "CodeBuddy.preferredLanguage" in content
        assert "codingcopilot.selectedCompletionModel" in content
        assert "editor.fontSize" not in content
        assert "git.autofetch" not in content

    def test_collect_both_mcp_and_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        cb_home.mkdir()
        cb_user = tmp_path / "cbuser"
        cb_user.mkdir()
        (cb_home / "mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
        settings = {"CodeBuddy.feature": "on"}
        (cb_user / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = CodeBuddyCNMCPCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=cb_user):
            items = collector.collect()

        assert len(items) == 2
        target_paths = {i.target_path for i in items}
        assert "codebuddy-cn://mcp.json" in target_paths
        assert "codebuddy-cn-user://settings_ai.json" in target_paths

    def test_collect_no_ai_keys_in_settings(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        cb_home.mkdir()
        cb_user = tmp_path / "cbuser"
        cb_user.mkdir()
        settings = {"editor.fontSize": 14, "git.autofetch": True}
        (cb_user / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        collector = CodeBuddyCNMCPCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home), \
             patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=cb_user):
            items = collector.collect()

        assert items == []


# ---------------------------------------------------------------------------
# CodeBuddyCNPluginCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNPluginCollector:
    def test_collect_empty_no_ext_dir(self, tmp_path):
        collector = CodeBuddyCNPluginCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_collect_plugins(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        ext_dir = cb_home / "extensions"
        ext_dir.mkdir(parents=True)
        for ext in ["basedpyright.basedpyright-1.0.0", "rainbow-csv.rainbow-csv-2.0.0"]:
            (ext_dir / ext).mkdir()

        collector = CodeBuddyCNPluginCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_cn_plugins"
        assert item.target_path == "codebuddy-cn://extensions.json"
        assert item.type == "plugin"
        assert item.source == "codebuddy-cn"
        content = json.loads(base64.b64decode(item.content_b64))
        assert set(content["extensions"]) == {
            "basedpyright.basedpyright-1.0.0",
            "rainbow-csv.rainbow-csv-2.0.0",
        }

    def test_collect_empty_ext_dir(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        (cb_home / "extensions").mkdir(parents=True)

        collector = CodeBuddyCNPluginCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert items == []


# ---------------------------------------------------------------------------
# CodeBuddyCNChatStateCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNChatStateCollector:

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
        collector = CodeBuddyCNChatStateCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir",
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

        collector = CodeBuddyCNChatStateCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_cn_global_chat_state"
        assert item.type == "chat_state"
        assert item.source == "codebuddy-cn"
        assert item.target_path == "codebuddy-cn-user://globalStorage/chat_state.json"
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

        collector = CodeBuddyCNChatStateCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path):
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

        collector = CodeBuddyCNChatStateCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        assert items[0].id == "codebuddy_cn_ws_chat_state_abc123"
        assert items[0].source == "codebuddy-cn"
        assert "workspaceStorage/abc123" in items[0].target_path


# ---------------------------------------------------------------------------
# CodeBuddyCNVscdbCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNVscdbCollector:

    def test_missing_file_returns_empty(self, tmp_path):
        collector = CodeBuddyCNVscdbCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir",
                   return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_small_file_inline_b64(self, tmp_path):
        gs_dir = tmp_path / "globalStorage"
        gs_dir.mkdir(parents=True)
        db = gs_dir / "state.vscdb"
        db.write_bytes(b"SQLite format 3\x00" + b"\x00" * 100)

        collector = CodeBuddyCNVscdbCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_user_dir", return_value=tmp_path):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_cn_global_state_vscdb"
        assert item.type == "binary"
        assert item.source == "codebuddy-cn"
        assert item.target_path == "codebuddy-cn-user://globalStorage/state.vscdb"
        assert item.overwrite_policy == "skip"
        assert item.content_b64 is not None
        raw = base64.b64decode(item.content_b64)
        assert raw[:16] == b"SQLite format 3\x00"


# ---------------------------------------------------------------------------
# CodeBuddyCNRulesCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNRulesCollector:

    def test_empty_no_rules_dir(self, tmp_path):
        collector = CodeBuddyCNRulesCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_collect_md_rules(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        rules_dir = cb_home / "rules"
        rules_dir.mkdir(parents=True)
        (rules_dir / "my-rule.md").write_text("# My Rule\nDo this.", encoding="utf-8")
        (rules_dir / "another.md").write_text("# Another\nDo that.", encoding="utf-8")

        collector = CodeBuddyCNRulesCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 2
        assert all(i.type == "rule" for i in items)
        assert all(i.source == "codebuddy-cn" for i in items)
        target_paths = {i.target_path for i in items}
        assert "codebuddy-cn://rules/my-rule.md" in target_paths
        assert "codebuddy-cn://rules/another.md" in target_paths

    def test_collect_mdc_rules(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        rules_dir = cb_home / "rules"
        rules_dir.mkdir(parents=True)
        (rules_dir / "auto-rule.mdc").write_text("---\nalwaysApply: true\n---\n# Auto", encoding="utf-8")

        collector = CodeBuddyCNRulesCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 1
        assert items[0].target_path == "codebuddy-cn://rules/auto-rule.mdc"

    def test_collect_nested_rules(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        nested = cb_home / "rules" / "sub" / "deep"
        nested.mkdir(parents=True)
        (nested / "nested-rule.md").write_text("# Nested", encoding="utf-8")

        collector = CodeBuddyCNRulesCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 1
        assert items[0].target_path == "codebuddy-cn://rules/sub/deep/nested-rule.md"

    def test_empty_rules_dir(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        (cb_home / "rules").mkdir(parents=True)

        collector = CodeBuddyCNRulesCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert items == []


# ---------------------------------------------------------------------------
# CodeBuddyCNSkillsCollector
# ---------------------------------------------------------------------------

class TestCodeBuddyCNSkillsCollector:

    def test_empty_no_skills_dir(self, tmp_path):
        collector = CodeBuddyCNSkillsCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=tmp_path / "nonexistent"):
            items = collector.collect()
        assert items == []

    def test_collect_single_skill(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        skill_dir = cb_home / "skills" / "my-skill"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("# My Skill\nDoes things.", encoding="utf-8")
        (skill_dir / "config.json").write_text('{"name": "my-skill"}', encoding="utf-8")

        collector = CodeBuddyCNSkillsCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 2
        assert all(i.type == "skill" for i in items)
        assert all(i.source == "codebuddy-cn" for i in items)
        target_paths = {i.target_path for i in items}
        assert "codebuddy-cn://skills/my-skill/SKILL.md" in target_paths
        assert "codebuddy-cn://skills/my-skill/config.json" in target_paths

    def test_collect_multiple_skills(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        for skill in ["skill-a", "skill-b"]:
            sd = cb_home / "skills" / skill
            sd.mkdir(parents=True)
            (sd / "SKILL.md").write_text(f"# {skill}", encoding="utf-8")

        collector = CodeBuddyCNSkillsCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert len(items) == 2
        target_paths = {i.target_path for i in items}
        assert "codebuddy-cn://skills/skill-a/SKILL.md" in target_paths
        assert "codebuddy-cn://skills/skill-b/SKILL.md" in target_paths

    def test_empty_skills_dir(self, tmp_path):
        cb_home = tmp_path / ".codebuddycn"
        (cb_home / "skills").mkdir(parents=True)

        collector = CodeBuddyCNSkillsCollector()
        with patch("takemyset.collectors.codebuddy_cn._codebuddy_cn_home", return_value=cb_home):
            items = collector.collect()

        assert items == []
