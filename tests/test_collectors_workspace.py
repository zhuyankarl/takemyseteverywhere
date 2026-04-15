"""Tests for workspace file collectors."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from takemyset.collectors.workspace_files import (
    WorkspaceOpenspecCollector,
    WorkspaceClaudeCollector,
    WorkspaceAgentFilesCollector,
    _WORKSPACE_ENV,
)


class TestWorkspaceOpenspecCollector:
    """Tests for WorkspaceOpenspecCollector."""

    def test_no_openspec_dir(self, tmp_path):
        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceOpenspecCollector()
            items = c.collect()
        assert items == []

    def test_collects_openspec_files(self, tmp_path):
        openspec = tmp_path / "openspec"
        openspec.mkdir()
        (openspec / "config.yaml").write_text("project: test\n", encoding="utf-8")

        changes = openspec / "changes" / "my-change"
        changes.mkdir(parents=True)
        (changes / "spec.md").write_text("# My Change\n", encoding="utf-8")
        (changes / ".openspec.yaml").write_text("status: draft\n", encoding="utf-8")

        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceOpenspecCollector()
            items = c.collect()

        # config.yaml + spec.md + .openspec.yaml = 3 files
        assert len(items) == 3
        paths = {i.target_path for i in items}
        assert "home://openspec/config.yaml" in paths
        assert "home://openspec/changes/my-change/spec.md" in paths

    def test_ignores_node_modules(self, tmp_path):
        openspec = tmp_path / "openspec"
        nm = openspec / "node_modules" / "pkg"
        nm.mkdir(parents=True)
        (nm / "index.js").write_text("module.exports = {};", encoding="utf-8")

        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceOpenspecCollector()
            items = c.collect()

        assert items == []


class TestWorkspaceClaudeCollector:
    """Tests for WorkspaceClaudeCollector."""

    def test_no_claude_dir(self, tmp_path):
        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceClaudeCollector()
            items = c.collect()
        assert items == []

    def test_collects_claude_files(self, tmp_path):
        claude = tmp_path / ".claude"
        claude.mkdir()
        (claude / "CLAUDE.md").write_text("# Rules\n", encoding="utf-8")

        rules = claude / "rules"
        rules.mkdir()
        (rules / "my-rule.md").write_text("Rule content\n", encoding="utf-8")

        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceClaudeCollector()
            items = c.collect()

        assert len(items) == 2
        paths = {i.target_path for i in items}
        assert "home://.claude/CLAUDE.md" in paths
        assert "home://.claude/rules/my-rule.md" in paths


class TestWorkspaceAgentFilesCollector:
    """Tests for WorkspaceAgentFilesCollector."""

    def test_no_agent_files(self, tmp_path):
        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceAgentFilesCollector()
            items = c.collect()
        assert items == []

    def test_collects_agents_md(self, tmp_path):
        (tmp_path / "AGENTS.md").write_text("# My Agent\n", encoding="utf-8")
        (tmp_path / "CLAUDE.md").write_text("# Claude rules\n", encoding="utf-8")

        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceAgentFilesCollector()
            items = c.collect()

        assert len(items) == 2
        ids = {i.id for i in items}
        assert "workspace_agent_AGENTS_md" in ids
        assert "workspace_agent_CLAUDE_md" in ids
        assert all(i.type == "agent" for i in items)

    def test_collects_cursorrules(self, tmp_path):
        (tmp_path / ".cursorrules").write_text("rules content\n", encoding="utf-8")

        with patch.dict(os.environ, {_WORKSPACE_ENV: str(tmp_path)}):
            c = WorkspaceAgentFilesCollector()
            items = c.collect()

        assert len(items) == 1
        assert items[0].target_path == "home://.cursorrules"
