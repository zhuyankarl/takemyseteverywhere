## ADDED Requirements

### Requirement: Passphrase format validation
The system SHALL accept a passphrase string only if it is at least 6 characters long, contains ONLY ASCII alphanumeric characters (`a–z`, `A–Z`, `0–9`), and contains at least one letter AND at least one digit. Validation SHALL be case-insensitive and the passphrase SHALL be normalized to lowercase before any comparison or storage.

#### Scenario: Accept mixed-case alphanumeric
- **WHEN** the user supplies the passphrase `Dev42x9`
- **THEN** the system normalizes it to `dev42x9` and accepts it

#### Scenario: Reject too short
- **WHEN** the user supplies the passphrase `ab12`
- **THEN** the system rejects it with an error stating the minimum length is 6 characters

#### Scenario: Reject letters-only
- **WHEN** the user supplies the passphrase `abcdef`
- **THEN** the system rejects it with an error stating the passphrase must contain at least one digit

#### Scenario: Reject digits-only
- **WHEN** the user supplies the passphrase `123456`
- **THEN** the system rejects it with an error stating the passphrase must contain at least one letter

#### Scenario: Reject non-ASCII or punctuation
- **WHEN** the user supplies the passphrase `dev-42x9` or `中文dev42`
- **THEN** the system rejects it with an error stating only ASCII letters and digits are allowed

### Requirement: Push with passphrase tags the Gist
The system SHALL accept an optional `--passphrase <value>` argument on `cloud push`. When provided, the system SHALL set the Gist description to exactly `takemyset:<passphrase>` after validating the passphrase format. If a local Gist ID is already known, the system SHALL update that Gist's description; otherwise it SHALL create a new Gist with that description. The system SHALL persist the normalized passphrase in `cloud_state.json` under key `passphrase`.

#### Scenario: First push with passphrase creates tagged Gist
- **WHEN** the user runs `takemyset cloud push --passphrase dev42x9` and no Gist ID is recorded locally
- **THEN** the system creates a new secret Gist with description `takemyset:dev42x9`, stores its ID and the passphrase `dev42x9` in `cloud_state.json`

#### Scenario: Re-push preserves Gist ID
- **WHEN** the user runs `takemyset cloud push --passphrase dev42x9` on a machine whose `cloud_state.json` already holds a Gist ID and the remote description is `takemyset:dev42x9`
- **THEN** the system updates the existing Gist (not create a new one) and leaves the description and passphrase unchanged

#### Scenario: Push without passphrase leaves description untouched
- **WHEN** the user runs `takemyset cloud push` without `--passphrase` on a Gist whose description is `takemyset:dev42x9`
- **THEN** the system preserves the existing description and does NOT remove the passphrase

#### Scenario: Push re-applies persisted passphrase
- **WHEN** `cloud_state.json` contains `passphrase: "dev42x9"` and the user runs `takemyset cloud push` without `--passphrase`
- **THEN** the system ensures the remote Gist description remains `takemyset:dev42x9`, updating it if it has drifted

### Requirement: Push detects passphrase collisions
Before tagging a Gist with a passphrase, the system SHALL query the authenticated user's Gists to check whether any other Gist (distinct ID) already advertises the same passphrase marker. If a conflicting Gist is found, the system SHALL abort without modifying any Gist.

#### Scenario: Another Gist already owns the passphrase
- **WHEN** the user runs `takemyset cloud push --passphrase dev42x9` and another Gist owned by the same account already has description `takemyset:dev42x9` and is NOT the local Gist
- **THEN** the system prints an error identifying the conflicting Gist ID and exits non-zero without creating or modifying any Gist

#### Scenario: Multiple remote Gists advertise the same passphrase
- **WHEN** the user's account has two or more Gists whose descriptions match `takemyset:dev42x9`
- **THEN** the system prints an error listing all conflicting Gist IDs and asks the user to resolve the duplicate on github.com

### Requirement: Pull by passphrase
The system SHALL accept an optional passphrase argument on `cloud pull` (as a positional argument or `--passphrase <value>`). When provided, the system SHALL resolve it to a Gist ID by listing the authenticated user's Gists and matching the description marker, then SHALL persist the resolved Gist ID and passphrase into `cloud_state.json` and continue with the standard pull flow.

#### Scenario: Resolve and pull
- **WHEN** the user runs `takemyset cloud pull dev42x9` and exactly one Gist owned by the account has description `takemyset:dev42x9`
- **THEN** the system records that Gist's ID and the passphrase `dev42x9` in `cloud_state.json`, then downloads the manifest and items as it would for a normal pull

#### Scenario: No matching Gist
- **WHEN** the user runs `takemyset cloud pull dev42x9` and no Gist owned by the account has description `takemyset:dev42x9`
- **THEN** the system prints an error hinting to run `cloud push --passphrase dev42x9` on the source machine first, and exits non-zero without writing any files

#### Scenario: Ambiguous match
- **WHEN** the user runs `takemyset cloud pull dev42x9` and two or more Gists match the passphrase marker
- **THEN** the system prints an error listing all matching Gist IDs and exits non-zero without writing any files

#### Scenario: Pull without passphrase falls back to stored Gist ID
- **WHEN** the user runs `takemyset cloud pull` without a passphrase on a machine whose `cloud_state.json` already has a Gist ID
- **THEN** the system uses the stored Gist ID exactly as before, ignoring any stored passphrase

### Requirement: Connect by passphrase
The system SHALL accept `takemyset cloud connect --passphrase <value>` as an alternative to `takemyset cloud connect <gist-id>`. The behavior SHALL be identical to `pull --passphrase <value> --dry-run` followed by persistence of the resolved Gist ID, except that no items are downloaded.

#### Scenario: Connect resolves and stores
- **WHEN** the user runs `takemyset cloud connect --passphrase dev42x9` and exactly one matching Gist exists
- **THEN** the system stores the resolved Gist ID and passphrase in `cloud_state.json` and prints the resolved Gist ID

#### Scenario: Connect with mutually exclusive arguments
- **WHEN** the user runs `takemyset cloud connect <gist-id> --passphrase dev42x9`
- **THEN** the system exits non-zero with an error stating that `<gist-id>` and `--passphrase` are mutually exclusive

### Requirement: Cloud status displays passphrase
The `takemyset cloud status` output SHALL include the active passphrase when one is recorded in `cloud_state.json`. When no passphrase is recorded, the status output SHALL NOT display a passphrase line.

#### Scenario: Status with passphrase
- **WHEN** the user runs `takemyset cloud status` and `cloud_state.json` contains `passphrase: "dev42x9"`
- **THEN** the output includes a line identifying the passphrase `dev42x9`

#### Scenario: Status without passphrase
- **WHEN** the user runs `takemyset cloud status` and `cloud_state.json` has no `passphrase` field
- **THEN** the output does not include a passphrase line and the rest of the status output is unchanged
