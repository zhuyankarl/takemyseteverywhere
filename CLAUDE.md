# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository shape

This repository currently contains OpenSpec workflow scaffolding, not application source code.

- `openspec/` holds the project specification system.
- `.claude/commands/opsx/` defines the user-facing OPSX slash-command behavior.
- `.claude/skills/openspec-*/` contains the skill instructions that back those workflows.
- `.claude/settings.local.json` enables project MCP servers locally; `unrealMCP` is enabled in this workspace.

There is no `README.md`, no existing `CLAUDE.md`, and no app/build/test configuration in the repository at the moment.

If a user asks for implementation, first confirm whether they want new application code added here or only OpenSpec/workflow changes.

## Common commands

This repo is OpenSpec-centric. Common commands:

- List active changes:
  - `openspec list --json`
- Inspect a change's status:
  - `openspec status --change "<change-name>" --json`
  - `openspec status --change "<change-name>"`
- Create a new change scaffold:
  - `openspec new change "<change-name>"`
- Get artifact instructions for a change:
  - `openspec instructions <artifact-id> --change "<change-name>" --json`

There are currently no repository-defined build, lint, or test commands to document.

## High-level architecture

### 1. OpenSpec is the source of truth

`openspec/config.yaml:1` sets the project to the `spec-driven` schema. The config currently contains only commented examples, so there are no extra project-specific artifact rules or context beyond the default schema behavior.

### 2. Specs vs changes

The repository follows the standard OpenSpec split:

- `openspec/specs/` contains the canonical long-lived specs for capabilities.
- `openspec/changes/` contains proposed or in-progress changes.
- `openspec/changes/archive/` stores completed changes after archival.

When analyzing work, treat `openspec/specs/` as the durable product definition and `openspec/changes/<name>/` as the temporary working area for a particular proposal.

### 3. End-to-end workflow

The repo is organized around a four-step OpenSpec lifecycle:

1. **Explore**: investigate ideas or problems without implementing app code.
2. **Propose**: create a change and generate proposal/design/tasks artifacts until the change is ready to apply.
3. **Apply**: implement tasks from the selected change, using CLI-provided `contextFiles` as the execution context.
4. **Archive**: validate completion, optionally sync delta specs, then move the change into `openspec/changes/archive/YYYY-MM-DD-<name>/`.

If you need to understand what the user likely intends, map their request onto one of those four stages first.

### 4. OPSX command layer

The main repository logic lives in `.claude/commands/opsx/`:

- `explore.md` defines a discovery-only mode: investigate, compare options, and update OpenSpec artifacts if asked, but do not implement application code.
- `propose.md` defines the change-creation workflow: create a change, inspect artifact dependency order, and generate proposal/design/tasks artifacts until the change is apply-ready.
- `apply.md` defines implementation flow: select a change, query `openspec instructions apply --change "<name>" --json`, read the returned context files, then work tasks to completion while updating task checkboxes.
- `archive.md` defines closeout flow: inspect artifact/task completion, assess delta spec sync, and archive the change directory with a date-prefixed name.

These files are the quickest way to understand the intended user workflow in this repo.

### 5. Skills mirror the command behavior

The matching files under `.claude/skills/openspec-*/SKILL.md` mirror the same lifecycle. If you need the behavioral contract behind an OPSX command, read both the command markdown and its paired skill file.

## Working guidance for future Claude instances

- Start by checking whether the user is asking to explore, propose, apply, or archive a change; this repo is organized around that lifecycle.
- If you need current project state, inspect `openspec/changes/` and `openspec/specs/` before making suggestions.
- For implementation work, prefer `openspec instructions apply --change "<name>" --json` over assuming fixed artifact names; the CLI returns the authoritative `contextFiles` and task progress.
- For archival work, do not assume a change can be archived just because implementation is done; the command contract expects artifact completion, task completion checks, and optional delta-spec sync review.
- When orienting yourself in a new session, the fastest read order is: `openspec/config.yaml`, then `.claude/commands/opsx/*.md`, then any active change under `openspec/changes/`.
