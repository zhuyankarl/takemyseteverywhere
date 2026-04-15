## ADDED Requirements

### Requirement: Safe pull with automatic backup
The system SHALL automatically backup local files before overwriting them during `cloud pull`. This SHALL be the default behavior (`--safe` mode).

#### Scenario: Pull backs up modified file
- **WHEN** `cloud pull` would overwrite `codebuddy://rules/foo.md` (action=update)
- **THEN** the original file is copied to `~/.takemyset/backups/cloud-pull-<timestamp>/` before writing the cloud version

#### Scenario: Pull creates new file without backup
- **WHEN** `cloud pull` writes a new file (action=add) that has no local counterpart
- **THEN** no backup is created (nothing to backup)

### Requirement: Conflict detection without base snapshot
The system SHALL mark files as `conflict` when both local and cloud have different SHA256 and no base snapshot exists for comparison.

#### Scenario: First pull after connect detects conflicts
- **WHEN** device B runs `cloud pull` after `cloud connect` (no base_manifest)
- **AND** local file sha256 differs from cloud sha256
- **THEN** the item is marked as `conflict` action and skipped by default

#### Scenario: Conflict resolved with force flag
- **WHEN** `cloud pull --force` encounters a conflict item
- **THEN** the cloud version overwrites the local file (current behavior)

### Requirement: Pull merge mode for settings files
The system SHALL support `cloud pull --merge` that performs key-value merging for `settings_ai.json` files while using safe mode for other files.

#### Scenario: Merge mode merges settings keys
- **WHEN** `cloud pull --merge` encounters a settings_ai.json update
- **THEN** cloud AI settings keys are merged into local settings, preserving local path configurations

### Requirement: Pull operation report
The system SHALL generate a `cloud-pull-report.md` after each pull, documenting actions taken for each file.

#### Scenario: Report lists all pull actions
- **WHEN** pull completes
- **THEN** a report file is generated showing item_id, action (created/updated/conflict/skipped), target path, and backup path

### Requirement: Cloud pull rollback
The system SHALL support `takemyset cloud rollback` to restore files from the most recent pull backup.

#### Scenario: Rollback restores backed-up files
- **WHEN** user runs `takemyset cloud rollback`
- **THEN** files from the most recent `cloud-pull-*` backup are restored to their original locations
