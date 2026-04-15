## ADDED Requirements

### Requirement: CodeBuddy rules collection
The system SHALL collect rule files from `~/.codebuddy/rules/` directory, scanning for `**/*.md` and `**/*.mdc` patterns. Each file SHALL produce a SetupItem with type `rule`, source `codebuddy`, and target_path `codebuddy://rules/{relative_path}`.

#### Scenario: Rules directory with .mdc files
- **WHEN** `~/.codebuddy/rules/` contains files `agent-teams.mdc`, `anydev.mdc`, `experience-mining.mdc`
- **THEN** the collector produces 3 SetupItems, each with type="rule", source="codebuddy", and unique IDs like `codebuddy_rule_agent-teams_mdc`

#### Scenario: Rules directory does not exist
- **WHEN** `~/.codebuddy/rules/` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: CodeBuddy skills collection
The system SHALL recursively collect all files from `~/.codebuddy/skills/` directory. Each file SHALL produce a SetupItem with type `skill`, source `codebuddy`, and target_path `codebuddy://skills/{relative_path}`.

#### Scenario: Skills directory with multiple skill subdirectories
- **WHEN** `~/.codebuddy/skills/` contains directories like `tapd/`, `xlsx/`, `brainstorming/` each with `skill.md` and other files
- **THEN** the collector produces one SetupItem per file, e.g. `codebuddy_skill_tapd_skill_md`

#### Scenario: Skills directory does not exist
- **WHEN** `~/.codebuddy/skills/` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: CodeBuddy settings collection
The system SHALL collect `~/.codebuddy/settings.json` as a single SetupItem with type `mcp`, source `codebuddy`, and target_path `codebuddy://settings.json`. The content SHALL be collected in full (including model, enabledPlugins, sandbox, trustedDirectories, agentTeam settings).

#### Scenario: settings.json exists with model and plugin config
- **WHEN** `~/.codebuddy/settings.json` contains `{"model": "claude-opus-4.6", "enabledPlugins": {...}, "sandbox": {...}}`
- **THEN** the collector produces one SetupItem with the full JSON content

#### Scenario: settings.json does not exist
- **WHEN** `~/.codebuddy/settings.json` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: CodeBuddy MCP disabled tools collection
The system SHALL collect `~/.codebuddy/mcp-disabled-tools.json` as a single SetupItem with type `mcp`, source `codebuddy`, and target_path `codebuddy://mcp-disabled-tools.json`.

#### Scenario: mcp-disabled-tools.json exists
- **WHEN** `~/.codebuddy/mcp-disabled-tools.json` contains `{"disabledTools": {"some-tool": true}}`
- **THEN** the collector produces one SetupItem with the JSON content

#### Scenario: mcp-disabled-tools.json does not exist
- **WHEN** `~/.codebuddy/mcp-disabled-tools.json` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: CodeBuddy hooks collection
The system SHALL collect files from `~/.codebuddy/hooks/` directory recursively. Each file SHALL produce a SetupItem with type `rule`, source `codebuddy`, and target_path `codebuddy://hooks/{relative_path}`.

#### Scenario: Hooks directory with automation scripts
- **WHEN** `~/.codebuddy/hooks/` contains `run-hook.cmd` and `session-start/` subdirectory with scripts
- **THEN** the collector produces one SetupItem per file

#### Scenario: Hooks directory does not exist
- **WHEN** `~/.codebuddy/hooks/` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: CodeBuddy sessions collection
The system SHALL collect session records from `~/.codebuddy/sessions/` directory. Only `.json` and `.md` files SHALL be collected. Each file SHALL produce a SetupItem with type `memory`, source `codebuddy`, and target_path `codebuddy://sessions/{relative_path}`.

#### Scenario: Sessions directory with project sessions
- **WHEN** `~/.codebuddy/sessions/codework/20260405-104228/` contains `session.meta.json`, `summary.md`, `turn-001.md`, `turn-002.md`
- **THEN** the collector produces 4 SetupItems with type="memory"

#### Scenario: Sessions directory does not exist
- **WHEN** `~/.codebuddy/sessions/` does not exist
- **THEN** the collector returns an empty list without error

### Requirement: Parity between international and CN collectors
After this change, the CodeBuddy international version (`codebuddy.py`) SHALL have at least the same collector categories as the CN version (`codebuddy_cn.py`): MCP, plugins, chat state, vscdb, rules, and skills.

#### Scenario: Both versions collect rules and skills
- **WHEN** both `~/.codebuddy/rules/` and `~/.codebuddycn/rules/` contain rule files
- **THEN** running `collect_all()` produces rule items from both sources with distinct IDs and target_paths

### Requirement: CodeBuddy memory/memories comprehensive collection (v0.2.0 — research needed)
The system SHALL collect all memory-related data from CodeBuddy, including but not limited to: session memories, experience memories, user preference memories, and context memories, regardless of their storage format or naming convention.

#### Known Issues (to be resolved)
- The international version has `CodeBuddySessionsCollector` (targets `~/.codebuddy/sessions/`), but actual testing failed to collect any data — the real memory storage path and format need investigation
- The CN version completely lacks a corresponding sessions/memory collector
- CodeBuddy may store memory/memories data in locations other than `sessions/` (e.g., dedicated memory storage, knowledge base files, or database entries)

#### Scenario: Memory data discovery and collection
- **WHEN** CodeBuddy stores memory/memories data in any location under `~/.codebuddy/` or `%APPDATA%/CodeBuddy/User/`
- **THEN** the collector SHALL discover and collect all such data with type="memory"

#### Scenario: CN version memory collection parity
- **WHEN** CodeBuddy CN stores memory/memories data under `~/.codebuddycn/` or `%APPDATA%/CodeBuddy CN/User/`
- **THEN** a corresponding CN collector SHALL collect all such data with source="codebuddy-cn"

#### Scenario: Memory import conflict avoidance
- **WHEN** importing memory data to a target machine that already has existing memories
- **THEN** the system SHALL avoid overwriting or corrupting existing memories, using merge or append strategy as appropriate
