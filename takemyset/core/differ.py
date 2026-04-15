"""Differ：对比当前环境配置与快照（或 ai-setup.json）的差异。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from takemyset.core.models import SetupBundle, SetupItem


DiffStatus = Literal["added", "removed", "modified", "unchanged"]


@dataclass
class DiffEntry:
    """单条差异记录。"""
    target_path: str
    status: DiffStatus
    item_type: str = ""
    source: str = ""
    detail: str = ""  # 变更说明


@dataclass
class DiffReport:
    """差异报告。"""
    entries: list[DiffEntry] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        from collections import Counter
        return dict(Counter(e.status for e in self.entries))

    def summary_text(self) -> str:
        counts = self.counts
        total = len(self.entries)
        lines = [
            f"Diff Summary: {total} items compared",
            f"  Added:     {counts.get('added', 0)}",
            f"  Removed:   {counts.get('removed', 0)}",
            f"  Modified:  {counts.get('modified', 0)}",
            f"  Unchanged: {counts.get('unchanged', 0)}",
        ]
        return "\n".join(lines)

    def detail_text(self) -> str:
        lines = [self.summary_text(), ""]
        for status_label, status_key in [
            ("Added (in current, not in snapshot)", "added"),
            ("Removed (in snapshot, not in current)", "removed"),
            ("Modified (content changed)", "modified"),
        ]:
            items = [e for e in self.entries if e.status == status_key]
            if not items:
                continue
            lines.append(f"\n{status_label}:")
            for e in items:
                detail = f" — {e.detail}" if e.detail else ""
                lines.append(f"  [{e.item_type}] {e.target_path}{detail}")
        return "\n".join(lines)

    def to_markdown(self) -> str:
        counts = self.counts
        lines = [
            "# Configuration Diff Report",
            "",
            "## Summary",
            "",
            "| Status | Count |",
            "|--------|------:|",
        ]
        for s in ("added", "removed", "modified", "unchanged"):
            lines.append(f"| {s.capitalize()} | {counts.get(s, 0)} |")

        lines += ["", "## Details", ""]

        for status_label, status_key in [
            ("Added", "added"),
            ("Removed", "removed"),
            ("Modified", "modified"),
        ]:
            items = [e for e in self.entries if e.status == status_key]
            if not items:
                continue
            lines.append(f"### {status_label} ({len(items)})")
            lines.append("")
            lines.append("| Type | Source | Target Path | Detail |")
            lines.append("|------|--------|-------------|--------|")
            for e in items:
                lines.append(f"| {e.item_type} | {e.source} | `{e.target_path}` | {e.detail} |")
            lines.append("")

        return "\n".join(lines)


class Differ:
    """对比两个 SetupBundle 的差异。

    用法：
        current_items = CollectorRegistry.collect_all()
        current_bundle = SetupBundle(items=current_items)
        snapshot_bundle = BundleSerializer.from_json(...)
        report = Differ(current_bundle, snapshot_bundle).diff()
    """

    def __init__(self, current: SetupBundle, snapshot: SetupBundle):
        self.current = current
        self.snapshot = snapshot

    def diff(self) -> DiffReport:
        """执行差异对比。

        以 target_path 为 key 进行匹配：
        - 仅在 current → added
        - 仅在 snapshot → removed
        - 两者都有但 sha256 不同 → modified
        - 两者都有且 sha256 相同 → unchanged
        """
        report = DiffReport()

        # 建立索引
        current_map: dict[str, SetupItem] = {}
        for item in self.current.items:
            current_map[item.target_path] = item

        snapshot_map: dict[str, SetupItem] = {}
        for item in self.snapshot.items:
            snapshot_map[item.target_path] = item

        all_paths = set(current_map.keys()) | set(snapshot_map.keys())

        for path in sorted(all_paths):
            cur = current_map.get(path)
            snap = snapshot_map.get(path)

            if cur and not snap:
                report.entries.append(DiffEntry(
                    target_path=path,
                    status="added",
                    item_type=cur.type,
                    source=cur.source,
                    detail="new in current environment",
                ))
            elif snap and not cur:
                report.entries.append(DiffEntry(
                    target_path=path,
                    status="removed",
                    item_type=snap.type,
                    source=snap.source,
                    detail="exists in snapshot but not current",
                ))
            elif cur and snap:
                if cur.sha256 == snap.sha256:
                    report.entries.append(DiffEntry(
                        target_path=path,
                        status="unchanged",
                        item_type=cur.type,
                        source=cur.source,
                    ))
                else:
                    report.entries.append(DiffEntry(
                        target_path=path,
                        status="modified",
                        item_type=cur.type,
                        source=cur.source,
                        detail=f"sha256 changed",
                    ))

        return report
