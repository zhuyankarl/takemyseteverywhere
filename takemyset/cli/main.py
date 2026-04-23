"""takemyset CLI 主入口。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def cmd_export(args: argparse.Namespace) -> int:
    from takemyset.collectors import CollectorRegistry  # 触发所有采集器注册
    from takemyset.core.packer import BundlePacker

    output_dir = Path(args.output) if args.output else Path.cwd()
    print("[export] Collecting AI config items...")
    items = CollectorRegistry.collect_all()
    print(f"[export] Collected {len(items)} items.")

    json_path, zip_path = BundlePacker.pack(items, output_dir)
    print(f"[export] Bundle saved: {json_path}")
    if zip_path:
        print(f"[export] Attachments: {zip_path}")
    print("[export] Done. Run `takemyset inspect` to verify the bundle.")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    from takemyset.core.models import BundleSerializer
    from takemyset.core.inspector import Inspector

    bundle_path = Path(args.file)
    if not bundle_path.exists():
        print(f"[error] File not found: {bundle_path}", file=sys.stderr)
        return 1

    bundle = BundleSerializer.from_json(bundle_path.read_text(encoding="utf-8"))
    inspector = Inspector(bundle)

    if args.id:
        print(inspector.preview(args.id))
        return 0

    if args.type:
        items = inspector.list_by_type(args.type)
        if not items:
            print(f"No items found for type: {args.type}")
            return 0
        print(f"\n{'ID':<40} {'Source':<12} {'Target Path':<50} {'Size':>8}")
        print("-" * 116)
        for item in items:
            size = f"{len(item.content_b64 or '') * 3 // 4 // 1024}KB" if item.content_b64 else "zip"
            print(f"{item.id:<40} {item.source:<12} {item.target_path:<50} {size:>8}")
        return 0

    # 默认：汇总摘要
    inspector.print_summary()

    if args.report:
        out = bundle_path.parent / "ai-setup-inspect.md"
        inspector.export_report(out)

    return 0


def cmd_import(args: argparse.Namespace) -> int:
    from takemyset.core.models import BundleSerializer
    from takemyset.core.installer import Installer

    bundle_path = Path(args.file)
    if not bundle_path.exists():
        print(f"[error] File not found: {bundle_path}", file=sys.stderr)
        return 1

    try:
        bundle = BundleSerializer.from_json(bundle_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[error] Failed to parse bundle: {e}", file=sys.stderr)
        return 1

    installer = Installer(bundle)
    merge = getattr(args, "merge", False)

    # 先 dry-run 预览
    preview = installer.dry_run(force=args.force, merge=merge)
    counts = preview.counts
    mode_label = "merge" if merge else ("force" if args.force else "default")
    print(f"\n[import] Preview ({bundle_path.name}, mode={mode_label}):")
    for status, cnt in sorted(counts.items()):
        print(f"  {status}: {cnt}")

    if args.dry_run:
        print("\n[import] Dry-run complete. No files written.")
        return 0

    # 确认
    if not args.yes:
        answer = input("\nProceed with import? [y/N] ").strip().lower()
        if answer != "y":
            print("[import] Aborted.")
            return 0

    report = installer.apply(force=args.force, merge=merge)
    counts = report.counts
    print(f"\n[import] Complete:")
    for status, cnt in sorted(counts.items()):
        print(f"  {status}: {cnt}")

    # 写报告
    report_path = bundle_path.parent / "ai-setup-report.md"
    report_path.write_text(report.to_markdown(), encoding="utf-8")
    print(f"[import] Report: {report_path}")
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    import shutil
    from takemyset.core.installer import BACKUP_ROOT

    if not BACKUP_ROOT.exists():
        print("[rollback] No backups found.")
        return 0

    backups = sorted(BACKUP_ROOT.iterdir(), reverse=True)
    if not backups:
        print("[rollback] No backups found.")
        return 0

    latest = backups[0]
    print(f"[rollback] Restoring from: {latest}")
    restored = 0
    for src in latest.rglob("*"):
        if not src.is_file():
            continue
        # 还原：backup_dir/<relative> → /<relative>
        rel = src.relative_to(latest)
        # 还原到系统根
        dst = Path(src.anchor) / rel
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored += 1
        except Exception as e:
            print(f"[warn] Could not restore {dst}: {e}")

    print(f"[rollback] Restored {restored} file(s).")
    return 0


def cmd_snapshot(args: argparse.Namespace) -> int:
    """F1: 配置快照导出 — 生成结构化快照目录。"""
    import json
    import base64
    import os
    import socket
    import platform
    from datetime import datetime, timezone
    from takemyset.collectors import CollectorRegistry

    # 设置工作区环境变量
    if args.workspace:
        os.environ["TAKEMYSET_WORKSPACE"] = str(Path(args.workspace).resolve())

    output_dir = Path(args.output) if args.output else Path.cwd()
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshot_dir = output_dir / f"snapshot-{timestamp}"
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    print("[snapshot] Collecting all AI config items...")
    items = CollectorRegistry.collect_all()
    print(f"[snapshot] Collected {len(items)} items.")

    # 分类存放
    ide_dir = snapshot_dir / "ide"
    snippets_dir = snapshot_dir / "snippets"
    openspec_dir = snapshot_dir / "openspec"
    workspace_dir = snapshot_dir / "workspace"

    manifest_items = []
    secret_skipped = 0

    for item in items:
        # 检查 secret 类型
        if item.target_path.startswith("secret://"):
            secret_skipped += 1
            continue

        # 确定存储子目录
        tp = item.target_path
        if "snippets/" in tp:
            dest_base = snippets_dir
            rel = tp.split("snippets/", 1)[1] if "snippets/" in tp else item.id + ".json"
        elif "openspec/" in tp or item.source == "workspace" and "openspec" in tp:
            dest_base = openspec_dir
            rel = tp.split("openspec/", 1)[1] if "openspec/" in tp else item.id
        elif item.source == "workspace":
            dest_base = workspace_dir
            if ".claude/" in tp:
                rel = ".claude/" + tp.split(".claude/", 1)[1]
            else:
                rel = tp.split("://", 1)[1] if "://" in tp else item.id
        elif item.type in ("mcp", "chat_state", "binary"):
            dest_base = ide_dir
            # 用 target_path 的相对部分
            rel = tp.split("://", 1)[1] if "://" in tp else item.id
        else:
            dest_base = ide_dir
            rel = tp.split("://", 1)[1] if "://" in tp else item.id

        # 写入文件
        dest = dest_base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)

        if item.content_b64:
            raw = base64.b64decode(item.content_b64)
            dest.write_bytes(raw)
        else:
            # 大文件：从源路径复制
            src = Path(item.source_absolute_path)
            if src.exists():
                import shutil
                shutil.copy2(src, dest)

        manifest_items.append({
            "id": item.id,
            "type": item.type,
            "source": item.source,
            "target_path": item.target_path,
            "sha256": item.sha256,
            "snapshot_file": str(dest.relative_to(snapshot_dir)),
        })

    # 写 manifest.json
    manifest = {
        "schema_version": "1.0",
        "snapshot_time": datetime.now(timezone.utc).isoformat(),
        "machine": socket.gethostname(),
        "os": platform.system(),
        "total_items": len(manifest_items),
        "secret_skipped": secret_skipped,
        "items": manifest_items,
    }
    manifest_path = snapshot_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[snapshot] Snapshot saved to: {snapshot_dir}")
    print(f"[snapshot] Items: {len(manifest_items)}, Secrets skipped: {secret_skipped}")
    if secret_skipped > 0:
        print("[snapshot] Note: secret keys were skipped. You'll need to re-login on the target machine.")
    print(f"[snapshot] Manifest: {manifest_path}")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    """F3: 配置差异对比。"""
    import json
    from takemyset.collectors import CollectorRegistry
    from takemyset.core.models import SetupBundle, BundleSerializer
    from takemyset.core.differ import Differ

    file_path = Path(args.file)
    if not file_path.exists():
        print(f"[error] File not found: {file_path}", file=sys.stderr)
        return 1

    # 加载快照 bundle
    if file_path.name == "manifest.json":
        # 从 snapshot manifest 重建 bundle
        manifest = json.loads(file_path.read_text(encoding="utf-8"))
        # 快照 manifest 中没有 content_b64，需要从快照目录重读
        # 为简单起见，用现有 ai-setup.json 方式
        print("[diff] Note: snapshot manifest diff requires re-collecting snapshot items.")
        print("[diff] For best results, use `takemyset diff --file ai-setup.json`")
        return 1
    else:
        # ai-setup.json 格式
        try:
            snapshot_bundle = BundleSerializer.from_json(
                file_path.read_text(encoding="utf-8")
            )
        except Exception as e:
            print(f"[error] Failed to parse bundle: {e}", file=sys.stderr)
            return 1

    # 采集当前环境
    print("[diff] Collecting current environment...")
    current_items = CollectorRegistry.collect_all()
    current_bundle = SetupBundle(items=current_items)
    print(f"[diff] Current: {len(current_items)} items, Snapshot: {len(snapshot_bundle.items)} items")

    # 执行对比
    differ = Differ(current_bundle, snapshot_bundle)
    report = differ.diff()

    # 输出
    if args.report:
        report_path = file_path.parent / "diff-report.md"
        report_path.write_text(report.to_markdown(), encoding="utf-8")
        print(f"[diff] Report saved to: {report_path}")
    else:
        print()
        print(report.detail_text())

    return 0


def cmd_cloud_sessions(args: argparse.Namespace) -> int:
    """F4: 云端会话列表导出（仅元数据）。"""
    import json

    token = args.token
    if not token:
        print("[error] --token is required. Get it from CodeBuddy IDE login.", file=sys.stderr)
        print("[hint] You can find the token in state.vscdb (secret:// keys) or from browser DevTools.", file=sys.stderr)
        return 1

    print("[cloud-sessions] Fetching conversation list...")
    print("[cloud-sessions] Note: Only metadata (id, title, time) is available.")
    print("[cloud-sessions]       Message content is NOT recoverable (SSE-only).")

    try:
        import urllib.request
        import urllib.error

        url = "https://codebuddy.ai/console/as/conversations/"
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        })

        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        # 提取元数据
        conversations = data if isinstance(data, list) else data.get("conversations", data.get("results", []))

        if not conversations:
            print("[cloud-sessions] No conversations found.")
            return 0

        # 简化输出
        sessions = []
        for conv in conversations:
            sessions.append({
                "id": conv.get("id", ""),
                "title": conv.get("title", conv.get("name", "")),
                "status": conv.get("status", ""),
                "created_at": conv.get("created_at", conv.get("createdAt", "")),
                "updated_at": conv.get("updated_at", conv.get("updatedAt", "")),
            })

        output_path = Path(args.output) if args.output else Path.cwd() / "cloud-sessions.json"
        output_path.write_text(
            json.dumps(sessions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[cloud-sessions] Exported {len(sessions)} session(s) to: {output_path}")
        return 0

    except urllib.error.HTTPError as e:
        print(f"[error] API request failed: HTTP {e.code} — {e.reason}", file=sys.stderr)
        if e.code == 401:
            print("[hint] Token may be expired. Get a fresh one from CodeBuddy IDE.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[error] Failed to fetch sessions: {e}", file=sys.stderr)
        return 1


def _dispatch_cloud(args: argparse.Namespace) -> int:
    from takemyset.cli.cloud_commands import (
        cmd_cloud_login, cmd_cloud_logout,
        cmd_cloud_push, cmd_cloud_pull, cmd_cloud_status,
        cmd_cloud_restore_guide, cmd_cloud_connect,
    )
    dispatch = {
        "login": cmd_cloud_login,
        "logout": cmd_cloud_logout,
        "connect": cmd_cloud_connect,
        "push": cmd_cloud_push,
        "pull": cmd_cloud_pull,
        "status": cmd_cloud_status,
        "restore-guide": cmd_cloud_restore_guide,
    }
    handler = dispatch.get(args.cloud_command)
    if handler:
        return handler(args)
    print("Usage: takemyset cloud <login|logout|connect|push|pull|status|restore-guide>")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="takemyset",
        description="Export and restore your AI development environment across machines.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    # export
    p_export = sub.add_parser("export", help="Collect AI config and generate ai-setup.json")
    p_export.add_argument("--output", "-o", metavar="DIR", help="Output directory (default: cwd)")

    # inspect
    p_inspect = sub.add_parser("inspect", help="Inspect ai-setup.json bundle")
    p_inspect.add_argument("--file", "-f", required=True, metavar="FILE", help="Path to ai-setup.json")
    p_inspect.add_argument("--type", "-t", metavar="TYPE", help="Filter by item type (mcp/plugin/rule/memory/skill/agent)")
    p_inspect.add_argument("--id", metavar="ID", help="Preview content of a specific item")
    p_inspect.add_argument("--report", "-r", action="store_true", help="Save inspect report to ai-setup-inspect.md")

    # import
    p_import = sub.add_parser("import", help="Restore config from ai-setup.json on new machine")
    p_import.add_argument("--file", "-f", required=True, metavar="FILE", help="Path to ai-setup.json")
    p_import.add_argument("--dry-run", "-n", action="store_true", help="Preview without writing files")
    p_import.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")
    p_import.add_argument("--force", action="store_true", help="Overwrite existing files (auto-backup)")
    p_import.add_argument("--merge", "-m", action="store_true", help="Smart merge: merge settings.json keys, write chat_state via SQLite")

    # rollback
    sub.add_parser("rollback", help="Rollback last import using auto-backup")

    # snapshot (F1)
    p_snapshot = sub.add_parser("snapshot", help="Export structured config snapshot")
    p_snapshot.add_argument("--output", "-o", metavar="DIR", help="Output directory (default: cwd)")
    p_snapshot.add_argument("--workspace", "-w", metavar="DIR", help="Workspace directory (default: cwd)")

    # diff (F3)
    p_diff = sub.add_parser("diff", help="Compare current config with a snapshot/bundle")
    p_diff.add_argument("--file", "-f", required=True, metavar="FILE", help="Path to ai-setup.json")
    p_diff.add_argument("--report", "-r", action="store_true", help="Save diff report to diff-report.md")

    # cloud-sessions (F4)
    p_cloud_sessions = sub.add_parser("cloud-sessions", help="Export cloud conversation metadata (no message content)")
    p_cloud_sessions.add_argument("--token", "-t", required=True, metavar="TOKEN", help="Bearer token for CodeBuddy API")
    p_cloud_sessions.add_argument("--output", "-o", metavar="FILE", help="Output file (default: cloud-sessions.json)")

    # cloud (sync)
    p_cloud = sub.add_parser("cloud", help="Cloud sync commands (login/logout/push/pull/status)")
    cloud_sub = p_cloud.add_subparsers(dest="cloud_command", metavar="<action>")

    cloud_sub.add_parser("login", help="Authenticate with GitHub PAT").add_argument(
        "--token", "-t", required=True, metavar="TOKEN", help="GitHub Personal Access Token")
    cloud_sub.add_parser("logout", help="Remove stored credentials")

    p_connect = cloud_sub.add_parser("connect", help="Connect to an existing cloud Gist by ID")
    p_connect.add_argument("gist_id", nargs="?", metavar="GIST_ID",
        help="Gist ID from `cloud status` on another machine (omit when using --passphrase)")
    p_connect.add_argument("--passphrase", "-p", metavar="PASSPHRASE",
        help="Resolve the Gist by passphrase instead of raw ID (mutually exclusive with GIST_ID)")
    p_connect.add_argument("--yes", "-y", action="store_true", help="Skip confirmation when replacing existing link")

    p_push = cloud_sub.add_parser("push", help="Push local config to cloud")
    p_push.add_argument("--dry-run", "-n", action="store_true", help="Preview without uploading")
    p_push.add_argument("--passphrase", "-p", metavar="PASSPHRASE",
        help="Tag the Gist with a memorable passphrase (>=6 chars, letters+digits)")

    p_pull = cloud_sub.add_parser("pull", help="Pull config from cloud to local")
    p_pull.add_argument("passphrase", nargs="?", metavar="PASSPHRASE",
        help="Resolve the Gist by passphrase (positional). Equivalent to --passphrase.")
    p_pull.add_argument("--passphrase", "-p", dest="passphrase_flag", metavar="PASSPHRASE",
        help="Resolve the Gist by passphrase (alternative to positional)")
    p_pull.add_argument("--dry-run", "-n", action="store_true", help="Preview without writing files")
    p_pull.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")

    cloud_sub.add_parser("status", help="Show sync status between local and cloud")

    p_restore = cloud_sub.add_parser("restore-guide",
        help="Show restore steps for skipped skill dependencies")
    p_restore.add_argument("--json", dest="json_output", action="store_true",
        help="Output as JSON (for agent consumption)")

    args = parser.parse_args()

    if args.command == "export":
        sys.exit(cmd_export(args))
    elif args.command == "inspect":
        sys.exit(cmd_inspect(args))
    elif args.command == "import":
        sys.exit(cmd_import(args))
    elif args.command == "rollback":
        sys.exit(cmd_rollback(args))
    elif args.command == "snapshot":
        sys.exit(cmd_snapshot(args))
    elif args.command == "diff":
        sys.exit(cmd_diff(args))
    elif args.command == "cloud-sessions":
        sys.exit(cmd_cloud_sessions(args))
    elif args.command == "cloud":
        sys.exit(_dispatch_cloud(args))
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
