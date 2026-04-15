## ADDED Requirements

### Requirement: Incremental push with three-way merge
The system SHALL compare Local items vs Remote manifest vs Base snapshot when pushing. New local items SHALL be added to cloud. Changed items SHALL use latest-wins by timestamp.

#### Scenario: New local item pushed
- **WHEN** a CodeBuddy item "codebuddy_cn_rule_foo" exists locally but not in cloud manifest
- **THEN** push uploads it and adds a manifest entry with `synced_at` = current UTC time

#### Scenario: Modified local item updates cloud
- **WHEN** local "codebuddy_mcp_json" has different SHA256 from cloud and is newer
- **THEN** push updates the cloud item and manifest entry

#### Scenario: Newer cloud item preserved on push
- **WHEN** cloud item has `synced_at` newer than local base for the same item
- **THEN** push does NOT overwrite the cloud item

### Requirement: Incremental pull with three-way merge
The system SHALL compare Remote manifest vs Local items vs Base snapshot when pulling. Cloud-only items SHALL be written locally. Changed items SHALL use latest-wins.

#### Scenario: New cloud item pulled
- **WHEN** cloud item "codebuddy_cn_skill_debug" has no local counterpart
- **THEN** pull writes the item to the resolved local path

#### Scenario: Modified cloud item updates local
- **WHEN** cloud item has different SHA256 from local and cloud `synced_at` is newer
- **THEN** pull overwrites the local file

#### Scenario: Newer local item preserved on pull
- **WHEN** local item was modified after last sync and is newer than cloud `synced_at`
- **THEN** pull does NOT overwrite the local file

### Requirement: Union aggregation across devices
Cloud manifest SHALL be the union of all devices. Deletions SHALL NOT propagate.

#### Scenario: Two devices with different CodeBuddy configs
- **WHEN** Device A pushes CodeBuddy items {X, Y} and Device B pushes {Y, Z}
- **THEN** cloud contains {X, Y, Z}
- **AND** Device A pulling receives Z, Device B pulling receives X

#### Scenario: Local deletion does not affect cloud
- **WHEN** user deletes a local CodeBuddy rule that was synced
- **THEN** cloud still contains that item and next pull re-downloads it

### Requirement: Base snapshot tracking
The system SHALL maintain a base snapshot in `~/.takemyset/cloud_state.json` updated after each successful push or pull.

#### Scenario: Base updated after push
- **WHEN** push completes successfully
- **THEN** cloud_state.json updates `base_manifest` and `last_push_at`

#### Scenario: Base updated after pull
- **WHEN** pull completes successfully
- **THEN** cloud_state.json updates `base_manifest` and `last_pull_at`

### Requirement: Plugin install guidance
After pull, the system SHALL list CodeBuddy plugins present on cloud but not installed locally.

#### Scenario: Missing plugins listed
- **WHEN** cloud has plugin extensions ["ext-a", "ext-b"] and local only has ["ext-a"]
- **THEN** system prints "Missing CodeBuddy plugins: ext-b" with install hint

### Requirement: Device identification
Each device SHALL have a stable ID (hostname + OS) recorded in cloud_state.json and manifest push entries.

#### Scenario: Device ID in manifest
- **WHEN** pushing from device "DESKTOP-ABC/Windows"
- **THEN** manifest entries include `pushed_by: "DESKTOP-ABC/Windows"`
