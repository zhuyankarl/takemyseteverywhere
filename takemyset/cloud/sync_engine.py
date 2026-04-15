"""增量同步引擎。

基于 ID + SHA256 的三路合并（Local vs Remote vs Base），实现：
  - compute_push_plan: 计算需要上传到云端的 items
  - compute_pull_plan: 计算需要下载到本地的 items
  - execute_push: 执行上传
  - execute_pull: 执行下载
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from takemyset.cloud import MVP_SOURCES
from takemyset.cloud.gist_backend import GistBackend
from takemyset.cloud.local_state import (
    get_device_id, load_cloud_state, update_cloud_state,
)
from takemyset.cloud.manifest import CloudManifest, ManifestEntry
from takemyset.core.models import SetupItem


@dataclass
class SyncAction:
    """单个同步动作。"""
    item_id: str
    action: str  # "add", "update", "skip", "skip_binary", "skip_source"
    reason: str = ""


@dataclass
class SyncPlan:
    """同步计划。"""
    actions: list[SyncAction] = field(default_factory=list)

    @property
    def adds(self) -> list[SyncAction]:
        return [a for a in self.actions if a.action == "add"]

    @property
    def updates(self) -> list[SyncAction]:
        return [a for a in self.actions if a.action == "update"]

    @property
    def skips(self) -> list[SyncAction]:
        return [a for a in self.actions if a.action.startswith("skip")]

    @property
    def effective(self) -> list[SyncAction]:
        return [a for a in self.actions if a.action in ("add", "update")]


def _filter_items(items: list[SetupItem], sources: set[str] | None = None) -> list[SetupItem]:
    src = sources or MVP_SOURCES
    return [i for i in items if i.source in src]


def compute_push_plan(
    local_items: list[SetupItem],
    remote_manifest: CloudManifest,
    base_manifest: CloudManifest,
) -> SyncPlan:
    plan = SyncPlan()
    for item in local_items:
        if item.source not in MVP_SOURCES:
            plan.actions.append(SyncAction(item.id, "skip_source", f"source={item.source}"))
            continue
        if item.type == "binary":
            plan.actions.append(SyncAction(item.id, "skip_binary", "binary type excluded"))
            continue

        remote_entry = remote_manifest.get(item.id)
        if remote_entry is None:
            plan.actions.append(SyncAction(item.id, "add", "new item"))
            continue

        if remote_entry.sha256 == item.sha256:
            plan.actions.append(SyncAction(item.id, "skip", "same sha256"))
            continue

        base_entry = base_manifest.get(item.id)
        if base_entry and base_entry.sha256 == remote_entry.sha256:
            plan.actions.append(SyncAction(item.id, "update", "local changed since last sync"))
        elif base_entry and base_entry.sha256 == item.sha256:
            plan.actions.append(SyncAction(item.id, "skip", "remote newer"))
        else:
            plan.actions.append(SyncAction(item.id, "update", "local update (latest-wins)"))

    return plan


def compute_pull_plan(
    remote_manifest: CloudManifest,
    local_items: list[SetupItem],
    base_manifest: CloudManifest,
) -> SyncPlan:
    local_by_id = {i.id: i for i in local_items if i.source in MVP_SOURCES}

    plan = SyncPlan()
    for item_id, entry in remote_manifest.entries.items():
        if entry.skipped:
            continue
        if entry.source not in MVP_SOURCES:
            continue

        local_item = local_by_id.get(item_id)
        if local_item is None:
            plan.actions.append(SyncAction(item_id, "add", "cloud-only item"))
            continue

        if entry.sha256 == local_item.sha256:
            plan.actions.append(SyncAction(item_id, "skip", "same sha256"))
            continue

        base_entry = base_manifest.get(item_id)
        if base_entry and base_entry.sha256 == local_item.sha256:
            plan.actions.append(SyncAction(item_id, "update", "cloud changed since last sync"))
        elif base_entry and base_entry.sha256 == entry.sha256:
            plan.actions.append(SyncAction(item_id, "skip", "local newer"))
        else:
            plan.actions.append(SyncAction(item_id, "update", "cloud update (latest-wins)"))

    return plan


def execute_push(
    plan: SyncPlan,
    items: list[SetupItem],
    backend: GistBackend,
) -> CloudManifest:
    """执行 push：按 source 分组打包 items → 上传 Gist → 返回更新后的 manifest。"""
    state = load_cloud_state()
    gist_id = state.get("gist_id")
    device_id = get_device_id()
    now = datetime.now(timezone.utc).isoformat()

    effective_ids = {a.item_id for a in plan.effective}
    items_by_id = {i.id: i for i in items}

    # 加载或创建远端 manifest
    if gist_id:
        try:
            content = backend.get_file_content(gist_id, "manifest.json")
            remote_manifest = CloudManifest.from_json(content) if content else CloudManifest.empty()
        except Exception:
            remote_manifest = CloudManifest.empty()
    else:
        remote_manifest = CloudManifest.empty()

    # 按 source 分组要上传的 items
    source_groups: dict[str, dict[str, dict]] = {}
    for item_id in effective_ids:
        item = items_by_id.get(item_id)
        if not item:
            continue
        source_key = item.source.replace("-", "_")
        group = source_groups.setdefault(source_key, {})
        group[item.id] = item.to_dict()

        remote_manifest.add(ManifestEntry(
            id=item.id,
            type=item.type,
            source=item.source,
            target_path=item.target_path,
            sha256=item.sha256,
            synced_at=now,
            pushed_by=device_id,
        ))

    # 标记 binary 跳过项
    for action in plan.actions:
        if action.action == "skip_binary":
            item = items_by_id.get(action.item_id)
            if item:
                remote_manifest.add(ManifestEntry(
                    id=item.id,
                    type=item.type,
                    source=item.source,
                    target_path=item.target_path,
                    sha256=item.sha256,
                    synced_at=now,
                    pushed_by=device_id,
                    skipped=True,
                    skip_reason="binary",
                ))

    # 构建 Gist 文件
    gist_files: dict[str, str] = {"manifest.json": remote_manifest.to_json()}
    for source_key, group_items in source_groups.items():
        # 合并已有的远端 items
        if gist_id:
            try:
                existing = backend.get_file_content(gist_id, f"items_{source_key}.json")
                if existing:
                    existing_data = json.loads(existing)
                    existing_data.update(group_items)
                    group_items = existing_data
            except Exception:
                pass
        gist_files[f"items_{source_key}.json"] = json.dumps(
            group_items, ensure_ascii=False, indent=2
        )

    # 创建或更新 Gist
    if gist_id:
        backend.update_gist(gist_id, gist_files)
    else:
        result = backend.create_gist(gist_files, "takemyset cloud sync")
        gist_id = result["id"]

    # 更新本地状态
    update_cloud_state(
        gist_id=gist_id,
        device_id=device_id,
        last_push_at=now,
        base_manifest=json.loads(remote_manifest.to_json()),
    )

    return remote_manifest


def execute_pull(
    plan: SyncPlan,
    backend: GistBackend,
    remote_manifest: CloudManifest,
) -> dict[str, str]:
    """执行 pull：下载 item 文件 → 写入本地 → 返回 {item_id: 写入路径}。"""
    from takemyset.core.path_resolver import PathResolver

    state = load_cloud_state()
    gist_id = state.get("gist_id")
    if not gist_id:
        raise RuntimeError("No gist_id in cloud_state. Run `cloud push` first.")

    resolver = PathResolver()
    now = datetime.now(timezone.utc).isoformat()
    effective_ids = {a.item_id for a in plan.effective}
    written: dict[str, str] = {}

    # 按 source 分组下载
    sources_needed: set[str] = set()
    for item_id in effective_ids:
        entry = remote_manifest.get(item_id)
        if entry:
            sources_needed.add(entry.source.replace("-", "_"))

    source_items: dict[str, dict] = {}
    for source_key in sources_needed:
        try:
            content = backend.get_file_content(gist_id, f"items_{source_key}.json")
            if content:
                source_items.update(json.loads(content))
        except Exception as exc:
            print(f"[warn] Failed to download items_{source_key}.json: {exc}")

    for item_id in effective_ids:
        item_data = source_items.get(item_id)
        if not item_data:
            print(f"[warn] Item {item_id} not found in cloud data, skipping")
            continue

        target_path = item_data.get("target_path", "")
        content_b64 = item_data.get("content_b64")
        if not content_b64:
            print(f"[warn] Item {item_id} has no content_b64, skipping")
            continue

        resolved = resolver.resolve(target_path)
        try:
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_bytes(base64.b64decode(content_b64))
            written[item_id] = str(resolved)
        except Exception as exc:
            print(f"[warn] Failed to write {item_id} → {resolved}: {exc}")

    # 更新本地状态
    update_cloud_state(
        last_pull_at=now,
        base_manifest=json.loads(remote_manifest.to_json()),
    )

    return written
