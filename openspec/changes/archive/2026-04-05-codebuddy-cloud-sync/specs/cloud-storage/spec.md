## ADDED Requirements

### Requirement: Cloud authentication via GitHub PAT
The system SHALL support authenticating with GitHub using a Personal Access Token (PAT). The token SHALL be persisted locally at `~/.takemyset/credentials.json` and SHALL NOT be included in any exported bundle.

#### Scenario: Successful login
- **WHEN** user runs `takemyset cloud login --token ghp_xxxx`
- **THEN** the system validates the token against GitHub API, stores it in `~/.takemyset/credentials.json`, and prints the authenticated GitHub username

#### Scenario: Invalid token
- **WHEN** user runs `takemyset cloud login --token invalid_token`
- **THEN** the system prints an authentication error and does not create credentials file

#### Scenario: Logout
- **WHEN** user runs `takemyset cloud logout`
- **THEN** the system removes `~/.takemyset/credentials.json` and prints confirmation

### Requirement: Gist lifecycle management
The system SHALL create a secret GitHub Gist on first push if no Gist ID exists. Subsequent pushes SHALL update the same Gist.

#### Scenario: First push creates Gist
- **WHEN** user runs `takemyset cloud push` with no Gist ID in cloud_state.json
- **THEN** the system creates a new secret Gist, stores its ID in cloud_state.json, uploads manifest and item files

#### Scenario: Subsequent push updates Gist
- **WHEN** user runs `takemyset cloud push` with an existing Gist ID
- **THEN** the system updates the existing Gist without creating a new one

### Requirement: Source filtering for MVP
The system SHALL only sync items whose `source` field is `codebuddy` or `codebuddy-cn`. Items from other sources SHALL be silently skipped during push and pull.

#### Scenario: Non-CodeBuddy items skipped on push
- **WHEN** collected items include source "cursor" and "claude" items alongside "codebuddy" items
- **THEN** push SHALL only upload "codebuddy" and "codebuddy-cn" items; other sources are ignored

#### Scenario: Future source expansion
- **WHEN** a developer adds "cursor" to the source whitelist constant
- **THEN** push and pull SHALL begin syncing cursor items without other code changes to the sync engine

### Requirement: Binary items excluded
The system SHALL exclude items of type `binary` from cloud sync. The manifest SHALL record excluded items with `skipped: true`.

#### Scenario: state.vscdb not uploaded
- **WHEN** collected items include a binary item (e.g., `codebuddy_global_state_vscdb`)
- **THEN** push skips it and records `{"id": "...", "skipped": true, "reason": "binary"}` in manifest

### Requirement: Push with dry-run
The system SHALL support `--dry-run` on push to preview uploads without API calls.

#### Scenario: Dry-run shows pending uploads
- **WHEN** user runs `takemyset cloud push --dry-run`
- **THEN** the system prints items that would be added/updated and does NOT call GitHub API

### Requirement: Pull with dry-run and confirmation
The system SHALL support `--dry-run` on pull to preview writes, and `--yes` to skip confirmation.

#### Scenario: Dry-run shows pending downloads
- **WHEN** user runs `takemyset cloud pull --dry-run`
- **THEN** the system prints items that would be written locally and does NOT modify any files

#### Scenario: Pull requires confirmation
- **WHEN** user runs `takemyset cloud pull` without `--yes`
- **THEN** the system shows a preview and prompts for confirmation before writing

### Requirement: Cloud status display
The system SHALL provide `takemyset cloud status` showing sync state between local CodeBuddy config and cloud.

#### Scenario: Status shows diff summary
- **WHEN** user runs `takemyset cloud status`
- **THEN** the system prints counts for: local-only, cloud-only, in-sync, and conflicting items (scoped to CodeBuddy sources)
