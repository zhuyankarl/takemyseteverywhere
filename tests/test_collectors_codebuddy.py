"""CodeBuddy 国际版新增采集器测试（rules/skills/settings/mcp-disabled-tools/hooks/sessions）。"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from takemyset.collectors.codebuddy import (
    CodeBuddyRulesCollector,
    CodeBuddySkillsCollector,
    CodeBuddySettingsCollector,
    CodeBuddyMCPDisabledToolsCollector,
    CodeBuddyHooksCollector,
    CodeBuddySessionsCollector,
)


class TestCodeBuddyRulesCollector:

    def test_empty_no_dir(self, tmp_path):
        collector = CodeBuddyRulesCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_mdc_files(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        rules = cb / "rules"
        rules.mkdir(parents=True)
        (rules / "agent-teams.mdc").write_text("rule content", encoding="utf-8")
        (rules / "anydev.mdc").write_text("another rule", encoding="utf-8")

        collector = CodeBuddyRulesCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 2
        assert all(i.type == "rule" for i in items)
        assert all(i.source == "codebuddy" for i in items)
        targets = {i.target_path for i in items}
        assert "codebuddy://rules/agent-teams.mdc" in targets
        assert "codebuddy://rules/anydev.mdc" in targets

    def test_id_format(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        rules = cb / "rules"
        rules.mkdir(parents=True)
        (rules / "my-rule.md").write_text("x", encoding="utf-8")

        collector = CodeBuddyRulesCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert items[0].id == "codebuddy_rule_my-rule_md"

    def test_empty_dir(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        (cb / "rules").mkdir(parents=True)
        collector = CodeBuddyRulesCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            assert collector.collect() == []


class TestCodeBuddySkillsCollector:

    def test_empty_no_dir(self, tmp_path):
        collector = CodeBuddySkillsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_skill_files(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        skill = cb / "skills" / "tapd"
        skill.mkdir(parents=True)
        (skill / "skill.md").write_text("# TAPD skill", encoding="utf-8")
        (skill / "config.json").write_text("{}", encoding="utf-8")

        collector = CodeBuddySkillsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 2
        assert all(i.type == "skill" for i in items)
        targets = {i.target_path for i in items}
        assert "codebuddy://skills/tapd/skill.md" in targets
        assert "codebuddy://skills/tapd/config.json" in targets

    def test_empty_dir(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        (cb / "skills").mkdir(parents=True)
        collector = CodeBuddySkillsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            assert collector.collect() == []


class TestCodeBuddySettingsCollector:

    def test_empty_no_file(self, tmp_path):
        collector = CodeBuddySettingsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_settings(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        cb.mkdir(parents=True)
        data = {"model": "claude-opus-4.6", "enabledPlugins": {"a": True}}
        (cb / "settings.json").write_text(json.dumps(data), encoding="utf-8")

        collector = CodeBuddySettingsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 1
        item = items[0]
        assert item.id == "codebuddy_settings_json"
        assert item.target_path == "codebuddy://settings.json"
        assert item.type == "mcp"
        assert item.overwrite_policy == "merge"
        content = json.loads(base64.b64decode(item.content_b64))
        assert content["model"] == "claude-opus-4.6"


class TestCodeBuddyMCPDisabledToolsCollector:

    def test_empty_no_file(self, tmp_path):
        collector = CodeBuddyMCPDisabledToolsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_disabled_tools(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        cb.mkdir(parents=True)
        data = {"disabledTools": {"tool-a": True}}
        (cb / "mcp-disabled-tools.json").write_text(json.dumps(data), encoding="utf-8")

        collector = CodeBuddyMCPDisabledToolsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 1
        assert items[0].id == "codebuddy_mcp_disabled_tools"
        assert items[0].target_path == "codebuddy://mcp-disabled-tools.json"


class TestCodeBuddyHooksCollector:

    def test_empty_no_dir(self, tmp_path):
        collector = CodeBuddyHooksCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_hook_files(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        hooks = cb / "hooks"
        hooks.mkdir(parents=True)
        (hooks / "run-hook.cmd").write_text("echo hi", encoding="utf-8")
        ss = hooks / "session-start"
        ss.mkdir()
        (ss / "init.sh").write_text("#!/bin/bash", encoding="utf-8")

        collector = CodeBuddyHooksCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 2
        assert all(i.type == "rule" for i in items)
        targets = {i.target_path for i in items}
        assert "codebuddy://hooks/run-hook.cmd" in targets
        assert "codebuddy://hooks/session-start/init.sh" in targets


class TestCodeBuddySessionsCollector:

    def test_empty_no_dir(self, tmp_path):
        collector = CodeBuddySessionsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=tmp_path / "nonexistent"):
            assert collector.collect() == []

    def test_collect_session_files(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        session = cb / "sessions" / "proj" / "20260405-104228"
        session.mkdir(parents=True)
        (session / "session.meta.json").write_text('{"id": "1"}', encoding="utf-8")
        (session / "summary.md").write_text("# Summary", encoding="utf-8")
        (session / "turn-001.md").write_text("user: hi", encoding="utf-8")
        (session / "binary.bin").write_bytes(b"\x00\x01")  # should be skipped

        collector = CodeBuddySessionsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            items = collector.collect()

        assert len(items) == 3
        assert all(i.type == "memory" for i in items)
        targets = {i.target_path for i in items}
        assert "codebuddy://sessions/proj/20260405-104228/session.meta.json" in targets
        assert "codebuddy://sessions/proj/20260405-104228/summary.md" in targets
        assert "codebuddy://sessions/proj/20260405-104228/turn-001.md" in targets

    def test_empty_dir(self, tmp_path):
        cb = tmp_path / ".codebuddy"
        (cb / "sessions").mkdir(parents=True)
        collector = CodeBuddySessionsCollector()
        with patch("takemyset.collectors.codebuddy._codebuddy_home", return_value=cb):
            assert collector.collect() == []
