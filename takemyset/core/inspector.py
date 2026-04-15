"""Inspector：清单查看器，用于迁移前验证采集完整性。"""

from __future__ import annotations

import base64
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from takemyset.core.models import SetupBundle, SetupItem

# 工具预期应采集到的类型列表
EXPECTED_TYPES = ["mcp", "plugin", "rule", "memory", "skill", "agent"]

# 各类型缺失时的路径提示
_MISSING_HINTS: dict[str, str] = {
    "mcp":    "Check IDE MCP config files (mcp.json / settings.json)",
    "plugin": "Check IDE extension list (run: code --list-extensions)",
    "rule":   "Check ~/.claude/rules/",
    "memory": "Check ~/.claude/memories/",
    "skill":  "Check ~/.claude/skills/ or ~/.kimi-code/skills/",
    "agent":  "Check ~/.claude/agents/",
}


@dataclass
class SummaryRow:
    item_type: str
    source: str
    count: int
    has_warning: bool  # count == 0


class Inspector:
    """清单查看器。"""

    def __init__(self, bundle: SetupBundle):
        self.bundle = bundle

    # ------------------------------------------------------------------ #
    # 汇总摘要
    # ------------------------------------------------------------------ #
    def summary(self) -> list[SummaryRow]:
        """按 type × source 分组统计。"""
        counter: dict[tuple[str, str], int] = defaultdict(int)
        for item in self.bundle.items:
            counter[(item.type, item.source)] += 1

        rows: list[SummaryRow] = []
        for (t, s), cnt in sorted(counter.items()):
            rows.append(SummaryRow(item_type=t, source=s, count=cnt, has_warning=cnt == 0))

        return rows

    def missing_type_warnings(self) -> list[str]:
        """返回完全缺失的预期类型告警信息列表。"""
        present_types = {item.type for item in self.bundle.items}
        warnings = []
        for t in EXPECTED_TYPES:
            if t not in present_types:
                hint = _MISSING_HINTS.get(t, "")
                warnings.append(f"No '{t}' items found. {hint}")
        return warnings

    # ------------------------------------------------------------------ #
    # 按类型筛选
    # ------------------------------------------------------------------ #
    def list_by_type(self, item_type: str) -> list[SetupItem]:
        return [i for i in self.bundle.items if i.type == item_type]

    # ------------------------------------------------------------------ #
    # 单项预览
    # ------------------------------------------------------------------ #
    def preview(self, item_id: str) -> str:
        item = next((i for i in self.bundle.items if i.id == item_id), None)
        if item is None:
            return f"[error] Item not found: {item_id}"

        lines = [
            f"ID:           {item.id}",
            f"Type:         {item.type}",
            f"Source:       {item.source}",
            f"Target path:  {item.target_path}",
            f"SHA256:       {item.sha256}",
        ]

        if item.content_b64 is None:
            lines.append(f"Content:      [stored in zip] {item.zip_path}")
        else:
            try:
                text = base64.b64decode(item.content_b64).decode("utf-8", errors="replace")
                lines.append("Content:\n" + "-" * 40)
                lines.append(text)
            except Exception as e:
                lines.append(f"Content:      [decode error] {e}")

        return "\n".join(lines)

    # ------------------------------------------------------------------ #
    # 打印汇总
    # ------------------------------------------------------------------ #
    def print_summary(self) -> None:
        print(f"\nBundle: {self.bundle.source_machine} ({self.bundle.source_os})  "
              f"exported at {self.bundle.exported_at}")
        print(f"Total items: {len(self.bundle.items)}\n")

        rows = self.summary()
        if not rows:
            print("  (no items)")
        else:
            print(f"  {'Type':<10} {'Source':<12} {'Count':>6}")
            print("  " + "-" * 32)
            for r in rows:
                flag = " ⚠" if r.has_warning else ""
                print(f"  {r.item_type:<10} {r.source:<12} {r.count:>6}{flag}")

        warnings = self.missing_type_warnings()
        if warnings:
            print("\nWarnings:")
            for w in warnings:
                print(f"  ⚠ {w}")

    # ------------------------------------------------------------------ #
    # 导出 Markdown 报告
    # ------------------------------------------------------------------ #
    def export_report(self, output_path: Path) -> None:
        lines = [
            "# AI Setup Inspect Report",
            "",
            f"**Source machine:** {self.bundle.source_machine}  ",
            f"**Source OS:** {self.bundle.source_os}  ",
            f"**Exported at:** {self.bundle.exported_at}  ",
            f"**Total items:** {len(self.bundle.items)}",
            "",
            "## Summary",
            "",
            "| Type | Source | Count |",
            "|------|--------|------:|",
        ]
        for r in self.summary():
            flag = " ⚠" if r.has_warning else ""
            lines.append(f"| {r.item_type} | {r.source} | {r.count}{flag} |")

        warnings = self.missing_type_warnings()
        if warnings:
            lines += ["", "## Warnings", ""]
            for w in warnings:
                lines.append(f"- ⚠ {w}")

        # 各类型条目列表（不含文件正文）
        lines += ["", "## Items by Type", ""]
        for t in EXPECTED_TYPES:
            type_items = self.list_by_type(t)
            lines.append(f"### {t.capitalize()} ({len(type_items)})")
            lines.append("")
            if not type_items:
                lines.append("_None_")
            else:
                lines.append("| ID | Source | Target Path | Size |")
                lines.append("|----|--------|-------------|------|")
                for item in type_items:
                    if item.content_b64:
                        size = f"{len(item.content_b64) * 3 // 4 // 1024} KB"
                    else:
                        size = "zip"
                    lines.append(f"| {item.id} | {item.source} | `{item.target_path}` | {size} |")
            lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[inspect] Report saved to: {output_path}")
