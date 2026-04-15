"""Sync engine unit tests — compute_push_plan and compute_pull_plan."""

from __future__ import annotations

import pytest

from takemyset.cloud.manifest import CloudManifest, ManifestEntry
from takemyset.cloud.sync_engine import (
    compute_push_plan, compute_pull_plan, SyncAction,
)
from takemyset.core.models import SetupItem


def _item(id: str, source: str = "codebuddy", sha: str = "aaa", type: str = "rule") -> SetupItem:
    return SetupItem(id=id, type=type, source=source, target_path=f"{source}://{id}", sha256=sha)


def _entry(id: str, source: str = "codebuddy", sha: str = "aaa", synced_at: str = "") -> ManifestEntry:
    return ManifestEntry(id=id, type="rule", source=source, target_path=f"{source}://{id}", sha256=sha, synced_at=synced_at)


class TestComputePushPlan:

    def test_new_item_added(self):
        items = [_item("rule1")]
        plan = compute_push_plan(items, CloudManifest.empty(), CloudManifest.empty())
        assert len(plan.adds) == 1
        assert plan.adds[0].item_id == "rule1"

    def test_same_sha_skipped(self):
        items = [_item("rule1", sha="abc")]
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="abc"))
        plan = compute_push_plan(items, remote, CloudManifest.empty())
        assert len(plan.adds) == 0
        assert len(plan.updates) == 0
        assert any(a.action == "skip" for a in plan.actions)

    def test_different_sha_local_changed(self):
        items = [_item("rule1", sha="new")]
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="old"))
        base = CloudManifest()
        base.add(_entry("rule1", sha="old"))
        plan = compute_push_plan(items, remote, base)
        assert len(plan.updates) == 1

    def test_different_sha_remote_newer(self):
        items = [_item("rule1", sha="local")]
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="remote"))
        base = CloudManifest()
        base.add(_entry("rule1", sha="local"))
        plan = compute_push_plan(items, remote, base)
        assert len(plan.updates) == 0
        assert any(a.action == "skip" and "remote newer" in a.reason for a in plan.actions)

    def test_binary_skipped(self):
        items = [_item("vscdb", type="binary")]
        plan = compute_push_plan(items, CloudManifest.empty(), CloudManifest.empty())
        assert len(plan.adds) == 0
        assert any(a.action == "skip_binary" for a in plan.actions)

    def test_non_mvp_source_skipped(self):
        items = [_item("cursor_rule", source="cursor")]
        plan = compute_push_plan(items, CloudManifest.empty(), CloudManifest.empty())
        assert len(plan.adds) == 0
        assert any(a.action == "skip_source" for a in plan.actions)

    def test_codebuddy_cn_included(self):
        items = [_item("cn_rule", source="codebuddy-cn")]
        plan = compute_push_plan(items, CloudManifest.empty(), CloudManifest.empty())
        assert len(plan.adds) == 1

    def test_mixed_items(self):
        items = [
            _item("rule1", source="codebuddy"),
            _item("rule2", source="cursor"),
            _item("vscdb", type="binary"),
            _item("rule3", source="codebuddy-cn"),
        ]
        plan = compute_push_plan(items, CloudManifest.empty(), CloudManifest.empty())
        assert len(plan.adds) == 2
        add_ids = {a.item_id for a in plan.adds}
        assert add_ids == {"rule1", "rule3"}


class TestComputePullPlan:

    def test_cloud_only_item_added(self):
        remote = CloudManifest()
        remote.add(_entry("rule1"))
        plan = compute_pull_plan(remote, [], CloudManifest.empty())
        assert len(plan.adds) == 1
        assert plan.adds[0].item_id == "rule1"

    def test_same_sha_skipped(self):
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="abc"))
        local = [_item("rule1", sha="abc")]
        plan = compute_pull_plan(remote, local, CloudManifest.empty())
        assert len(plan.adds) == 0
        assert len(plan.updates) == 0

    def test_cloud_changed_updates_local(self):
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="new"))
        local = [_item("rule1", sha="old")]
        base = CloudManifest()
        base.add(_entry("rule1", sha="old"))
        plan = compute_pull_plan(remote, local, base)
        assert len(plan.updates) == 1

    def test_local_newer_preserved(self):
        remote = CloudManifest()
        remote.add(_entry("rule1", sha="remote"))
        local = [_item("rule1", sha="local")]
        base = CloudManifest()
        base.add(_entry("rule1", sha="remote"))
        plan = compute_pull_plan(remote, local, base)
        assert len(plan.updates) == 0
        assert any(a.action == "skip" and "local newer" in a.reason for a in plan.actions)

    def test_skipped_entries_ignored(self):
        remote = CloudManifest()
        entry = _entry("vscdb")
        entry.skipped = True
        remote.add(entry)
        plan = compute_pull_plan(remote, [], CloudManifest.empty())
        assert len(plan.adds) == 0

    def test_non_mvp_source_ignored(self):
        remote = CloudManifest()
        remote.add(_entry("cursor_rule", source="cursor"))
        plan = compute_pull_plan(remote, [], CloudManifest.empty())
        assert len(plan.adds) == 0
