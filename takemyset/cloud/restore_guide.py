"""Post-pull restore guide for skipped dependencies.

Generates actionable restore instructions for files that were excluded
from cloud sync (binaries, node_modules, etc.) but are required for
skill functionality. Instructions are designed to be executed by an AI
agent or followed by a user.
"""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


@dataclass
class RestoreStep:
    """A single executable restore step."""
    description: str
    command: Optional[str] = None
    working_directory: Optional[str] = None
    manual_action: Optional[str] = None
    platform_filter: Optional[str] = None  # "Windows" / "Darwin" / "Linux" / None=all


@dataclass
class SkillRestoreEntry:
    """Restore guide for one skill's skipped dependencies."""
    skill_name: str
    source: str
    reason: str
    impact: str
    steps: list[RestoreStep] = field(default_factory=list)
    doc_reference: Optional[str] = None


_CURRENT_OS = platform.system()


def _skills_dir(source: str) -> Path:
    if source == "codebuddy":
        return Path.home() / ".codebuddy" / "skills"
    elif source == "codebuddy-cn":
        return Path.home() / ".codebuddycn" / "skills"
    elif source == "claude":
        return Path.home() / ".claude" / "skills"
    return Path.home() / f".{source}" / "skills"


def _fetch_anydev_version(version_file: Path) -> str:
    """Extract anydev CLI version from version.md or remote version endpoint."""
    if version_file.exists():
        text = version_file.read_text(encoding="utf-8", errors="ignore")
        import re
        match = re.search(r"any-cli-(\d+\.\d+\.\d+)", text)
        if match:
            return match.group(1)

    version_url = "https://mirrors.tencent.com/repository/generic/codev/any/dev/version"
    try:
        import requests
        resp = requests.get(version_url, timeout=5)
        if resp.ok:
            return resp.text.strip()
    except Exception:
        pass

    return "3.2.0"


def _build_anydev_guide(source: str) -> SkillRestoreEntry:
    skills = _skills_dir(source)
    bin_dir = skills / "anydev" / "bin"
    version_file = skills / "anydev" / "version.md"
    version = _fetch_anydev_version(version_file)

    os_map = {
        "Windows": ("windows", "any-windows.exe"),
        "Darwin": ("darwin", "any-macos"),
        "Linux": ("linux", "any-linux"),
    }
    os_key, bin_name = os_map.get(_CURRENT_OS, ("linux", "any-linux"))

    download_url = (
        f"http://mirrors.tencent.com/repository/generic/codev/any/dev/{os_key}/any-cli-{version}"
    )

    steps = [
        RestoreStep(
            description="Create bin directory if not exists",
            command=f'mkdir -p "{bin_dir}"' if _CURRENT_OS != "Windows"
            else f'if not exist "{bin_dir}" mkdir "{bin_dir}"',
        ),
        RestoreStep(
            description=f"Download anydev CLI binary (v{version}) for {_CURRENT_OS}",
            command=f'curl -o "{bin_dir / bin_name}" "{download_url}"'
            if _CURRENT_OS != "Windows"
            else f'curl.exe -o "{bin_dir / bin_name}" "{download_url}"',
        ),
    ]

    if _CURRENT_OS != "Windows":
        steps.append(RestoreStep(
            description="Make binary executable",
            command=f'chmod +x "{bin_dir / bin_name}"',
        ))

    steps.append(RestoreStep(
        description="Verify installation",
        command=f'"{bin_dir / bin_name}" --version',
    ))

    return SkillRestoreEntry(
        skill_name="anydev",
        source=source,
        reason="Binary CLI executables excluded from cloud sync (platform-specific, ~120 MB total)",
        impact="anydev skill cannot execute cloud dev environment commands without its CLI binary",
        steps=steps,
        doc_reference=f"See {version_file} for download URL construction rules. "
                      f"Latest version: https://mirrors.tencent.com/repository/generic/codev/any/dev/version",
    )


def _build_pptx_guide(source: str) -> SkillRestoreEntry:
    skills = _skills_dir(source)
    scripts_dir = skills / "pptx" / "scripts"

    steps = [
        RestoreStep(
            description="Install Node.js npm dependencies for pptx skill",
            command="npm install",
            working_directory=str(scripts_dir),
        ),
        RestoreStep(
            description="Verify pptxgenjs is available",
            command="node -e \"require('pptxgenjs'); console.log('pptxgenjs OK')\"",
            working_directory=str(scripts_dir),
        ),
        RestoreStep(
            description="Verify sharp image processing library is available",
            command="node -e \"require('sharp'); console.log('sharp OK')\"",
            working_directory=str(scripts_dir),
        ),
    ]

    return SkillRestoreEntry(
        skill_name="pptx",
        source=source,
        reason="node_modules excluded from cloud sync (reinstallable via npm, ~41 MB)",
        impact="pptx skill's html2pptx conversion and image processing will fail without npm dependencies",
        steps=steps,
        doc_reference=f"Dependencies defined in {scripts_dir / 'package.json'}",
    )


_GUIDE_BUILDERS: dict[str, callable] = {
    "anydev": _build_anydev_guide,
    "pptx": _build_pptx_guide,
}


def detect_needed_restores(source: str) -> list[SkillRestoreEntry]:
    """Detect which skills under a source need post-pull dependency restoration."""
    skills = _skills_dir(source)
    if not skills.exists():
        return []

    needed: list[SkillRestoreEntry] = []

    anydev_bin = skills / "anydev" / "bin"
    if (skills / "anydev").exists():
        os_map = {"Windows": "any-windows.exe", "Darwin": "any-macos", "Linux": "any-linux"}
        expected_bin = os_map.get(_CURRENT_OS, "any-linux")
        if not (anydev_bin / expected_bin).exists():
            needed.append(_build_anydev_guide(source))

    pptx_scripts = skills / "pptx" / "scripts"
    if (pptx_scripts / "package.json").exists():
        if not (pptx_scripts / "node_modules").exists():
            needed.append(_build_pptx_guide(source))

    return needed


def format_restore_guide(entries: list[SkillRestoreEntry]) -> str:
    """Format restore entries as human-readable text output."""
    if not entries:
        return ""

    lines = [
        "",
        "=" * 60,
        " POST-RESTORE: Dependencies need to be reinstalled",
        "=" * 60,
        "",
        "The following skills have dependencies that were excluded from",
        "cloud sync (binaries, node_modules, etc). They need to be",
        "restored on this machine for full functionality.",
        "",
        "An AI agent (CodeBuddy/Claude/Cursor) can execute these",
        "steps automatically. Just say: \"help me restore skill dependencies\"",
        "",
    ]

    for i, entry in enumerate(entries, 1):
        lines.append(f"{'─' * 50}")
        lines.append(f" [{i}] Skill: {entry.skill_name} (source: {entry.source})")
        lines.append(f"     Why skipped: {entry.reason}")
        lines.append(f"     Impact: {entry.impact}")
        if entry.doc_reference:
            lines.append(f"     Reference: {entry.doc_reference}")
        lines.append("")
        lines.append(f"     Restore steps:")
        for j, step in enumerate(entry.steps, 1):
            lines.append(f"       {j}. {step.description}")
            if step.command:
                if step.working_directory:
                    lines.append(f"          cd \"{step.working_directory}\"")
                lines.append(f"          $ {step.command}")
            if step.manual_action:
                lines.append(f"          [manual] {step.manual_action}")
        lines.append("")

    lines.append("=" * 60)
    return "\n".join(lines)


def restore_guide_to_json(entries: list[SkillRestoreEntry]) -> str:
    """Serialize restore guide to JSON for agent consumption."""
    return json.dumps(
        [asdict(e) for e in entries],
        ensure_ascii=False,
        indent=2,
    )
