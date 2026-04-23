## Why

Currently, sharing a Gist between two machines requires copying a long random Gist ID (e.g. `a4f2c8e1b3d9f7...`) and running `takemyset cloud connect <gist-id>` on the second machine. The ID is hard to remember, painful to re-type, and usually ends up pasted through a chat app — defeating the point of a "pull from anywhere" workflow.

Users want a short, memorable identifier they can mentally retain for the duration of a setup session (e.g. `dev42x9`), so the full sync loop on a new machine becomes `cloud login` → `cloud pull <passphrase>` without copy-paste.

## What Changes

- Add a `--passphrase <value>` option to `takemyset cloud push`. When provided, the Gist is tagged with the passphrase (stored in its description) so it can be located by passphrase later.
- Add a positional `<passphrase>` argument (or `--passphrase`) to `takemyset cloud pull`. When provided, the passphrase is resolved to a Gist ID by listing the authenticated user's Gists and matching the passphrase marker; the resolved Gist ID is then stored in `cloud_state.json` exactly as `cloud connect` would.
- Add `takemyset cloud connect --passphrase <value>` as an alternative to the existing `connect <gist-id>`, so users can explicitly associate a passphrase without pulling.
- Enforce passphrase format: at least 6 characters, must contain **both** letters and digits, case-insensitive match, ASCII alphanumeric only (no whitespace / symbols).
- On `push --passphrase`, if the local `cloud_state.json` already has a Gist ID, reuse it and update its description to contain the passphrase marker (no duplicate Gist creation).
- On `push --passphrase`, if another Gist owned by the same account already advertises the same passphrase and is NOT the local Gist, abort with a clear error (passphrase collision) instead of overwriting.
- Extend `GistBackend` with: (a) `update_gist_description(gist_id, description)`, (b) `list_user_gists()` that pages through `/gists` and returns `[{id, description, updated_at}]`.
- Update `cloud_state.json` schema to optionally record the `passphrase` used for the current Gist (convenience only; the Gist description remains the source of truth).
- Update `USAGE_GUIDE.md` and `README.md` examples to show the new passphrase flow.

## Capabilities

### New Capabilities
<!-- None: this builds on existing cloud-storage capability. -->

### Modified Capabilities
- `cloud-storage`: adds passphrase-based Gist identification as an alternative to raw Gist ID. Requirements for Gist lifecycle, push, pull, and connect gain new scenarios covering passphrase input, collision, and format validation. No existing scenarios are removed; the raw-Gist-ID flow continues to work unchanged.

## Impact

- **Code**:
  - [takemyset/cloud/gist_backend.py](takemyset/cloud/gist_backend.py) — add `list_user_gists`, `update_gist_description`; existing `create_gist` signature unchanged (description is already supported).
  - [takemyset/cli/cloud_commands.py](takemyset/cli/cloud_commands.py) — add `--passphrase` to `push`, positional passphrase to `pull`, `--passphrase` alternative on `connect`; add passphrase validation + resolution helpers.
  - [takemyset/cloud/local_state.py](takemyset/cloud/local_state.py) — extend `cloud_state.json` helpers to persist/read `passphrase`.
  - [takemyset/cli/main.py](takemyset/cli/main.py) — register the new CLI flags/args.
- **Docs**: [README.md](README.md), [USAGE_GUIDE.md](USAGE_GUIDE.md) gain a "Passphrase sync" section.
- **Tests**: [tests/test_gist_backend.py](tests/test_gist_backend.py) (list/update description), new `tests/test_cloud_passphrase.py` covering format validation, push collision, pull resolution, idempotent re-push.
- **Specs**: `openspec/specs/cloud-storage/spec.md` gains new requirements and scenarios (delta applied via this change).
- **APIs / dependencies**: no new runtime dependencies. GitHub `/gists` listing API already covered by the stored PAT's `gist` scope. No breaking changes to existing commands or on-disk formats.
- **Privacy**: passphrases are stored in Gist descriptions, which are visible to anyone who knows the Gist ID; since Gists are `secret` (unlisted), this matches the existing security posture and does not meaningfully weaken it. Passphrases are NOT credentials — they are discovery identifiers scoped to a single authenticated GitHub account.
