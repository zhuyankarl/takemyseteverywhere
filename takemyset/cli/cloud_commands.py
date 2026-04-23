"""Cloud sync CLI commands: login, logout, push, pull, status."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from takemyset.cloud import MVP_SOURCES
from takemyset.cloud.local_state import (
    save_credentials, load_credentials, remove_credentials,
    load_cloud_state, update_cloud_state, get_device_id,
    get_passphrase,
)
from takemyset.cloud.passphrase import (
    build_description_marker,
    validate_passphrase,
)


def _require_credentials() -> dict:
    creds = load_credentials()
    if not creds or not creds.get("github_token"):
        print("[error] Not logged in. Run `takemyset cloud login --token <PAT>` first.",
              file=sys.stderr)
        sys.exit(1)
    return creds


def _validate_cli_passphrase(raw: Optional[str], cmd: str) -> Optional[str]:
    """Validate a passphrase supplied at the CLI boundary.

    Returns the normalized passphrase, or ``None`` when ``raw`` is falsy.
    On invalid input, prints an error and raises ``SystemExit(1)``.
    """
    if not raw:
        return None
    try:
        return validate_passphrase(raw)
    except ValueError as exc:
        print(f"[cloud {cmd}] {exc}", file=sys.stderr)
        raise SystemExit(1)


def _resolve_gist_by_passphrase(backend, passphrase: str, cmd: str) -> Optional[str]:
    """Resolve a passphrase to a single Gist ID.

    Prints an error and returns ``None`` on zero or multiple matches.
    """
    matches = backend.find_gist_by_passphrase(passphrase)
    if len(matches) == 0:
        print(
            f"[cloud {cmd}] No Gist found for passphrase '{passphrase}'. "
            f"Run `takemyset cloud push --passphrase {passphrase}` on the source machine first.",
            file=sys.stderr,
        )
        return None
    if len(matches) > 1:
        print(
            f"[cloud {cmd}] Multiple Gists match passphrase '{passphrase}': "
            f"{', '.join(matches)}. Resolve the duplicate on github.com.",
            file=sys.stderr,
        )
        return None
    return matches[0]


def cmd_cloud_login(args: argparse.Namespace) -> int:
    from takemyset.cloud.gist_backend import GistBackend, GistError

    token = args.token
    backend = GistBackend(token)
    try:
        username = backend.validate_token()
    except GistError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    path = save_credentials(token, username)
    print(f"[cloud] Logged in as: {username}")
    print(f"[cloud] Credentials saved to: {path}")
    return 0


def cmd_cloud_logout(args: argparse.Namespace) -> int:
    removed = remove_credentials()
    if removed:
        print("[cloud] Logged out. Credentials removed.")
    else:
        print("[cloud] No credentials found.")
    return 0


def cmd_cloud_push(args: argparse.Namespace) -> int:
    from takemyset.collectors import CollectorRegistry
    from takemyset.cloud.gist_backend import GistBackend, GistError
    from takemyset.cloud.manifest import CloudManifest
    from takemyset.cloud.sync_engine import compute_push_plan, execute_push

    creds = _require_credentials()
    backend = GistBackend(creds["github_token"])

    # Resolve effective passphrase: CLI flag overrides stored state; stored
    # state re-applies on every push so the Gist description stays in sync.
    cli_passphrase = _validate_cli_passphrase(getattr(args, "passphrase", None), "push")
    effective_passphrase = cli_passphrase or get_passphrase()

    print("[cloud push] Collecting local config...")
    all_items = CollectorRegistry.collect_all()
    filtered = [i for i in all_items if i.source in MVP_SOURCES and i.type != "binary"]
    print(f"[cloud push] {len(filtered)} CodeBuddy items (from {len(all_items)} total)")

    # 加载远端 manifest
    state = load_cloud_state()
    gist_id = state.get("gist_id")
    if gist_id:
        try:
            content = backend.get_file_content(gist_id, "manifest.json")
            remote_manifest = CloudManifest.from_json(content) if content else CloudManifest.empty()
        except Exception:
            remote_manifest = CloudManifest.empty()
    else:
        remote_manifest = CloudManifest.empty()

    base_data = state.get("base_manifest")
    base_manifest = CloudManifest.from_json(json.dumps(base_data)) if base_data else CloudManifest.empty()

    plan = compute_push_plan(all_items, remote_manifest, base_manifest)

    print(f"\n[cloud push] Plan: {len(plan.adds)} add, {len(plan.updates)} update, {len(plan.skips)} skip")
    if plan.effective:
        for action in plan.effective:
            print(f"  {'+'if action.action == 'add' else '~'} {action.item_id} ({action.reason})")

    if not plan.effective:
        print("[cloud push] Nothing to push — already in sync.")
        return 0

    if args.dry_run:
        print("\n[cloud push] Dry-run complete. No changes made.")
        return 0

    # Passphrase collision check BEFORE any mutation.
    if effective_passphrase:
        try:
            matches = backend.find_gist_by_passphrase(effective_passphrase)
        except GistError as exc:
            print(f"[cloud push] Failed to list Gists for passphrase check: {exc}",
                  file=sys.stderr)
            return 1
        if len(matches) > 1:
            print(
                f"[cloud push] Multiple Gists already advertise passphrase "
                f"'{effective_passphrase}': {', '.join(matches)}. "
                f"Resolve the duplicate on github.com before pushing.",
                file=sys.stderr,
            )
            return 1
        if len(matches) == 1 and gist_id and matches[0] != gist_id:
            print(
                f"[cloud push] Passphrase '{effective_passphrase}' is already used by another "
                f"Gist ({matches[0]}). Use a different passphrase or run "
                f"`takemyset cloud connect --passphrase {effective_passphrase}` to switch to that Gist.",
                file=sys.stderr,
            )
            return 1
        if len(matches) == 1 and not gist_id:
            # No local Gist yet but a remote Gist already owns the passphrase — refuse
            # to create a duplicate. User should connect instead.
            print(
                f"[cloud push] Passphrase '{effective_passphrase}' is already used by Gist "
                f"{matches[0]}. Run `takemyset cloud connect --passphrase {effective_passphrase}` "
                f"to link this device, then push.",
                file=sys.stderr,
            )
            return 1

    print("\n[cloud push] Uploading...")
    execute_push(plan, all_items, backend)
    state = load_cloud_state()
    gist_id = state.get("gist_id")
    print(f"[cloud push] Done. Gist ID: {gist_id}")

    # Tag the Gist description and persist the passphrase.
    if effective_passphrase and gist_id:
        try:
            backend.update_gist_description(
                gist_id, build_description_marker(effective_passphrase)
            )
            update_cloud_state(passphrase=effective_passphrase)
            print(f"[cloud push] Passphrase: {effective_passphrase}")
        except GistError as exc:
            print(f"[cloud push] Warning: failed to set Gist description: {exc}",
                  file=sys.stderr)

    from takemyset.cloud.restore_guide import detect_needed_restores, format_restore_guide
    restore_entries: list = []
    for src in MVP_SOURCES:
        restore_entries.extend(detect_needed_restores(src))
    if restore_entries:
        skipped_names = ", ".join(e.skill_name for e in restore_entries)
        print(f"\n[cloud push] Note: {len(restore_entries)} skill(s) have non-syncable dependencies "
              f"({skipped_names}). After `cloud pull` on the target machine, "
              f"run `takemyset cloud restore-guide` to see restoration steps.")

    return 0


def cmd_cloud_pull(args: argparse.Namespace) -> int:
    from takemyset.collectors import CollectorRegistry
    from takemyset.cloud.gist_backend import GistBackend
    from takemyset.cloud.manifest import CloudManifest
    from takemyset.cloud.sync_engine import compute_pull_plan, execute_pull

    creds = _require_credentials()
    backend = GistBackend(creds["github_token"])

    # Accept passphrase from either positional `passphrase` or flag `--passphrase`.
    raw_passphrase = getattr(args, "passphrase", None) or getattr(args, "passphrase_flag", None)
    passphrase = _validate_cli_passphrase(raw_passphrase, "pull")

    state = load_cloud_state()
    gist_id = state.get("gist_id")

    # If a passphrase is supplied, resolve it to a Gist ID and persist.
    if passphrase:
        print(f"[cloud pull] Resolving passphrase '{passphrase}'...")
        resolved = _resolve_gist_by_passphrase(backend, passphrase, "pull")
        if resolved is None:
            return 1
        if gist_id and gist_id != resolved:
            print(f"[cloud pull] Switching from Gist {gist_id} to {resolved}")
        gist_id = resolved
        update_cloud_state(gist_id=gist_id, passphrase=passphrase)

    if not gist_id:
        print("[error] No cloud data found. Run `takemyset cloud push` first.", file=sys.stderr)
        return 1

    print("[cloud pull] Downloading manifest...")
    try:
        content = backend.get_file_content(gist_id, "manifest.json")
        if not content:
            print("[error] Empty manifest on cloud.", file=sys.stderr)
            return 1
        remote_manifest = CloudManifest.from_json(content)
    except Exception as exc:
        print(f"[error] Failed to download manifest: {exc}", file=sys.stderr)
        return 1

    print("[cloud pull] Collecting local config for comparison...")
    all_items = CollectorRegistry.collect_all()

    base_data = state.get("base_manifest")
    base_manifest = CloudManifest.from_json(json.dumps(base_data)) if base_data else CloudManifest.empty()

    plan = compute_pull_plan(remote_manifest, all_items, base_manifest)

    print(f"\n[cloud pull] Plan: {len(plan.adds)} add, {len(plan.updates)} update, {len(plan.skips)} skip")
    if plan.effective:
        for action in plan.effective:
            entry = remote_manifest.get(action.item_id)
            target = entry.target_path if entry else "?"
            print(f"  {'+'if action.action == 'add' else '~'} {action.item_id} → {target}")

    if not plan.effective:
        print("[cloud pull] Nothing to pull — already in sync.")
        return 0

    if args.dry_run:
        print("\n[cloud pull] Dry-run complete. No files written.")
        return 0

    if not args.yes:
        answer = input("\nProceed with pull? [y/N] ").strip().lower()
        if answer != "y":
            print("[cloud pull] Aborted.")
            return 0

    print("\n[cloud pull] Writing files...")
    written = execute_pull(plan, backend, remote_manifest)
    print(f"[cloud pull] Done. {len(written)} file(s) written.")
    for item_id, path in written.items():
        print(f"  ✓ {item_id} → {path}")

    _print_missing_plugins(remote_manifest, all_items)

    from takemyset.cloud.restore_guide import detect_needed_restores, format_restore_guide
    restore_entries: list = []
    for src in MVP_SOURCES:
        restore_entries.extend(detect_needed_restores(src))
    if restore_entries:
        print(format_restore_guide(restore_entries))

    return 0


def _print_missing_plugins(remote_manifest: CloudManifest, local_items: list) -> None:
    """检查云端 plugin items 对比本地，输出缺失插件安装指引。"""
    local_plugin_ids = {i.id for i in local_items if i.type == "plugin" and i.source in MVP_SOURCES}

    for item_id, entry in remote_manifest.entries.items():
        if entry.type != "plugin" or entry.source not in MVP_SOURCES or entry.skipped:
            continue
        if item_id not in local_plugin_ids:
            print(f"\n[cloud pull] Missing plugin: {item_id}")
            print(f"  Target: {entry.target_path}")
            print(f"  Note: Plugin files were synced. Extensions may need manual installation in CodeBuddy.")


def cmd_cloud_restore_guide(args: argparse.Namespace) -> int:
    """Show restore guide for skipped skill dependencies."""
    from takemyset.cloud.restore_guide import (
        detect_needed_restores, format_restore_guide, restore_guide_to_json,
    )

    restore_entries: list = []
    for src in MVP_SOURCES:
        restore_entries.extend(detect_needed_restores(src))

    if not restore_entries:
        print("[cloud restore-guide] All skill dependencies are present. Nothing to restore.")
        return 0

    if getattr(args, "json_output", False):
        print(restore_guide_to_json(restore_entries))
    else:
        print(format_restore_guide(restore_entries))

    return 0


def cmd_cloud_connect(args: argparse.Namespace) -> int:
    """Connect this device to an existing cloud Gist by ID or passphrase.

    Use this on a new machine to link to the Gist created by another device,
    so that `cloud pull` can download its data.
    """
    from takemyset.cloud.gist_backend import GistBackend, GistError
    from takemyset.cloud.manifest import CloudManifest

    creds = _require_credentials()
    backend = GistBackend(creds["github_token"])

    raw_gist_id = (args.gist_id or "").strip() if args.gist_id else ""
    raw_passphrase = getattr(args, "passphrase", None)

    if raw_gist_id and raw_passphrase:
        print(
            "[cloud connect] GIST_ID and --passphrase are mutually exclusive.",
            file=sys.stderr,
        )
        return 1
    if not raw_gist_id and not raw_passphrase:
        print(
            "[cloud connect] Provide either a GIST_ID or --passphrase.",
            file=sys.stderr,
        )
        return 1

    resolved_passphrase: Optional[str] = None
    if raw_passphrase:
        resolved_passphrase = _validate_cli_passphrase(raw_passphrase, "connect")
        print(f"[cloud connect] Resolving passphrase '{resolved_passphrase}'...")
        resolved = _resolve_gist_by_passphrase(backend, resolved_passphrase, "connect")
        if resolved is None:
            return 1
        gist_id = resolved
    else:
        gist_id = raw_gist_id

    # 验证 Gist 是否可访问且包含 manifest.json
    print(f"[cloud connect] Verifying Gist: {gist_id} ...")
    try:
        content = backend.get_file_content(gist_id, "manifest.json")
        if not content:
            print("[error] Gist exists but has no manifest.json — is this a takemyset Gist?",
                  file=sys.stderr)
            return 1
        manifest = CloudManifest.from_json(content)
        item_count = len([e for e in manifest.entries.values() if not e.skipped])
    except GistError as exc:
        print(f"[error] Cannot access Gist: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[error] Invalid manifest in Gist: {exc}", file=sys.stderr)
        return 1

    # 检查是否已有不同的 Gist ID
    state = load_cloud_state()
    old_gist = state.get("gist_id")
    if old_gist and old_gist != gist_id:
        if not args.yes:
            print(f"[warn] This device is currently linked to a different Gist: {old_gist}")
            answer = input("Replace with new Gist ID? [y/N] ").strip().lower()
            if answer != "y":
                print("[cloud connect] Aborted.")
                return 0

    # 写入 cloud_state
    if resolved_passphrase:
        update_cloud_state(gist_id=gist_id, passphrase=resolved_passphrase)
    else:
        update_cloud_state(gist_id=gist_id)
    device_id = get_device_id()

    print(f"[cloud connect] Connected to Gist: {gist_id}")
    print(f"[cloud connect]   Device: {device_id}")
    if resolved_passphrase:
        print(f"[cloud connect]   Passphrase: {resolved_passphrase}")
    print(f"[cloud connect]   Cloud items: {item_count}")
    print(f"\n[cloud connect] Next step: run `takemyset cloud pull` to download config.")
    return 0


def cmd_cloud_status(args: argparse.Namespace) -> int:
    from takemyset.collectors import CollectorRegistry
    from takemyset.cloud.gist_backend import GistBackend
    from takemyset.cloud.manifest import CloudManifest

    creds = _require_credentials()
    backend = GistBackend(creds["github_token"])

    state = load_cloud_state()
    gist_id = state.get("gist_id")

    print(f"[cloud] Device: {get_device_id()}")
    print(f"[cloud] Gist ID: {gist_id or '(none)'}")
    passphrase = state.get("passphrase")
    if passphrase:
        print(f"[cloud] Passphrase: {passphrase}")
    print(f"[cloud] Last push: {state.get('last_push_at', '(never)')}")
    print(f"[cloud] Last pull: {state.get('last_pull_at', '(never)')}")

    if not gist_id:
        print("\n[cloud] No cloud data. Run `takemyset cloud push` to initialize.")
        return 0

    print("\n[cloud status] Downloading manifest...")
    try:
        content = backend.get_file_content(gist_id, "manifest.json")
        if not content:
            print("[cloud status] Empty manifest.")
            return 0
        remote_manifest = CloudManifest.from_json(content)
    except Exception as exc:
        print(f"[error] Failed to download manifest: {exc}", file=sys.stderr)
        return 1

    print("[cloud status] Collecting local config...")
    all_items = CollectorRegistry.collect_all()
    local_by_id = {i.id: i for i in all_items if i.source in MVP_SOURCES}

    remote_ids = {
        item_id for item_id, e in remote_manifest.entries.items()
        if not e.skipped and e.source in MVP_SOURCES
    }
    local_ids = set(local_by_id.keys())

    local_only = local_ids - remote_ids
    cloud_only = remote_ids - local_ids
    common = local_ids & remote_ids

    in_sync = 0
    conflict = 0
    for item_id in common:
        entry = remote_manifest.get(item_id)
        local_item = local_by_id[item_id]
        if entry and entry.sha256 == local_item.sha256:
            in_sync += 1
        else:
            conflict += 1

    print(f"\n{'Status':<16} {'Count':>6}")
    print("-" * 24)
    print(f"{'Local-only':<16} {len(local_only):>6}")
    print(f"{'Cloud-only':<16} {len(cloud_only):>6}")
    print(f"{'In-sync':<16} {in_sync:>6}")
    print(f"{'Conflict':<16} {conflict:>6}")
    print(f"{'Total local':<16} {len(local_ids):>6}")
    print(f"{'Total cloud':<16} {len(remote_ids):>6}")

    if local_only:
        print(f"\n[hint] {len(local_only)} local-only items → run `takemyset cloud push`")
    if cloud_only:
        print(f"[hint] {len(cloud_only)} cloud-only items → run `takemyset cloud pull`")

    return 0
