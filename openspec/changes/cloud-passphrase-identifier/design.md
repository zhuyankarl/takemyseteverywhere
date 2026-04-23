## Context

`takemyset cloud` currently identifies the cloud-side Gist by its raw GitHub ID. The ID is produced by GitHub at Gist-creation time and stored in `~/.takemyset/cloud_state.json`. To sync a new machine, the user must:

1. Run `cloud push` on machine A.
2. Open `cloud_state.json` (or scroll back through terminal output) and copy the 32-char hex Gist ID.
3. Send it to themselves through some channel (chat, email, sticky note).
4. On machine B, run `cloud connect <gist-id>` then `cloud pull`.

Step 2–3 is the friction. Users frequently set up multiple machines in a short window (new laptop, fresh VM, rebuild) and need something short enough to remember for a minute, not something they have to keep a clipboard open for.

The existing `gist` scope PAT already grants read/write to the user's own Gists, including `GET /gists` (paginated list of the authenticated user's Gists). Gist **descriptions** are free-form text controlled by the owner, so they are a natural place to stamp a lookup key.

## Goals / Non-Goals

**Goals:**
- Let a user push with a short passphrase (e.g. `dev42x9`) and pull from another machine using only the same passphrase + login.
- Preserve the existing raw-Gist-ID flow (`cloud connect <gist-id>`, implicit pull from stored ID) unchanged — passphrase is additive.
- Detect passphrase collisions across a user's own Gists before silently overwriting the wrong one.
- Enforce a format that is memorable yet hard to typo-collide with unrelated Gist descriptions.
- Zero new runtime dependencies.

**Non-Goals:**
- Cross-account sharing. A passphrase only identifies Gists owned by the authenticated PAT user. Two different GitHub accounts using the same passphrase get two independent Gists; we do not attempt a "global passphrase directory".
- Passphrase as a secret. The Gist itself is `secret` (unguessable ID) and still requires a valid PAT to read. The passphrase is a **discovery key within the account**, not an auth credential.
- Rotation / renaming passphrases. v1 supports setting a passphrase at push time and pulling with it. Changing the passphrase on an existing Gist is just another `push --passphrase <new>` (description overwrite).
- Encryption of Gist content.

## Decisions

### Decision 1: Store the passphrase in the Gist description with a stable marker prefix

Format: `takemyset:<passphrase>` (optional trailing ` — <free text>` allowed). Example: `takemyset:dev42x9 — codebuddy sync`.

- **Why**: Gist descriptions are user-visible on github.com/gist, are mutable via `PATCH /gists/:id`, and are returned in the paginated `GET /gists` response — so listing is one API call per page (no per-Gist fetch).
- **Alternatives considered**:
  - *Filename inside the Gist* (e.g. `passphrase-dev42x9.txt`): would force downloading every Gist to discover the passphrase; rejected.
  - *Separate "index Gist" mapping passphrase → Gist ID*: adds a second source of truth that can drift, and still needs discovery. Rejected.
  - *Gist tags*: GitHub Gists do not have tags.

### Decision 2: Passphrase format — ≥6 chars, ASCII alphanumeric, MUST contain both letters and digits

- **Why**:
  - `≥6` balances memorability vs. collision space (36^6 ≈ 2.2B for mixed case-insensitive alphanumeric, which is fine for per-user namespacing).
  - "Letters AND digits" prevents trivially-guessable values (`password`, `123456`) and makes accidental typos less likely to map onto real English words that the user might have used as free-form Gist description text unrelated to takemyset. The `takemyset:` prefix is the actual anti-collision guard; the letters+digits rule is a UX guard.
  - Case-insensitive match (normalized to lowercase before comparison) so `Dev42x9` and `dev42x9` point to the same Gist — avoids surprise when the user types with different shift-key habits. Stored lowercased.
  - ASCII only avoids locale/encoding issues across Windows/macOS/Linux shells.
- **Alternatives considered**:
  - Allow any non-whitespace: too permissive, encourages weak values. Rejected.
  - Require a minimum of 8 chars: marginal security gain, worse UX for a non-credential identifier. Rejected.
  - Auto-generate random passphrase if user omits it on push: adds a mode; defer to a future change.

### Decision 3: Collision handling on push

Before updating the Gist description on push, list the user's Gists and look for any Gist whose description matches `takemyset:<passphrase>` (case-insensitive).

- If **zero matches** → safe: tag the local Gist's description with the passphrase.
- If **one match whose ID equals the local Gist ID** → safe: idempotent re-push, overwrite description unchanged.
- If **one match whose ID differs from the local Gist ID** → abort with error `[cloud push] passphrase '<x>' is already used by another Gist (<other-id>). Use a different passphrase or run 'cloud connect --passphrase <x>' to switch to that Gist.`
- If **multiple matches** (should not happen if we always enforce the check, but a user could edit Gist descriptions on github.com) → abort with error listing all matching IDs and asking the user to resolve manually on the web UI.

### Decision 4: Pull resolution

`cloud pull <passphrase>` or `cloud pull --passphrase <x>`:

1. Validate passphrase format (same rules as push).
2. List the user's Gists, find the single Gist whose description matches `takemyset:<passphrase>` (case-insensitive, prefix-anchored).
3. Zero matches → error with hint: "No Gist found for passphrase. Run `cloud push --passphrase <x>` on the source machine first."
4. Multiple matches → error listing IDs.
5. One match → store the Gist ID into `cloud_state.json` (same effect as `cloud connect <gist-id>`) and then continue with the existing pull flow.

Pulling with a passphrase is equivalent to running `cloud connect --passphrase <x>` followed by `cloud pull` — we combine them for UX, with an explicit flag to skip if the user wants to separate the steps.

### Decision 5: `cloud_state.json` schema evolution

Add an optional `"passphrase"` field (lowercased string) alongside the existing `gist_id`. This is convenience metadata only — the Gist description remains authoritative. We never rely on `cloud_state.passphrase` for correctness; on any mismatch with the remote description, the remote description wins and the local field is refreshed on the next sync.

Backward compatibility: existing state files without `passphrase` continue to work; the field is simply absent.

### Decision 6: Listing pagination

`GET /gists` returns 30 per page by default, 100 max. A heavy user of GitHub Gists can easily have thousands. We page with `per_page=100` and follow the `Link: rel="next"` header until exhausted or a match is found. Early-exit as soon as the first match is found for pull; push must scan all pages to detect collisions.

- **Mitigation for very large Gist collections**: cache the `{description_hash → gist_id}` map per PAT for the duration of a single command, reuse between push's collision check and any subsequent description update. No persistent cache in v1.

## Risks / Trade-offs

- **[Risk] User edits the Gist description on github.com and removes the `takemyset:` prefix.** → Mitigation: on next push with a passphrase, we detect the mismatch and re-tag; on pull, we'd fail to find it and the user can fall back to `cloud connect <gist-id>`.
- **[Risk] User shares a passphrase with a teammate, expecting it to Just Work.** → Mitigation: docs make clear that passphrase is scoped to the authenticated PAT user. Cross-account share still requires the raw Gist ID + the target account having read access (not supported for secret Gists anyway).
- **[Risk] Rate limiting on `GET /gists` for users with thousands of Gists.** → Mitigation: existing `_request_with_retry` handles 5xx; 403 rate-limit surfaces as an error with a clear message. Impact is bounded (scanning happens only on push/pull/connect, not on every command).
- **[Trade-off] Passphrase stored in plaintext in a secret Gist description.** → Accepted: Gist descriptions are already considered non-sensitive by users; this is documented. Users who treat passphrases as secrets are misusing the feature — docs explicitly frame passphrase as a discovery key, not a credential.
- **[Trade-off] Case-insensitive match can mask typo-like collisions** (`dev42x9` vs `dev42X9`). → Accepted: same-user scope makes this a minor UX nuisance, not a security issue.

## Migration Plan

Purely additive. No migration needed for existing users.

- First push after upgrading without `--passphrase` → behaves exactly as before, Gist description remains whatever it was (usually empty or "takemyset cloud sync").
- First push with `--passphrase` on a machine that already has a `gist_id` → reuses the existing Gist, updates its description to `takemyset:<passphrase>`, writes `passphrase` into `cloud_state.json`.
- New-machine flow post-upgrade: `cloud login --token …` then `cloud pull <passphrase>` works end to end.

Rollback: if a defect is found post-release, users can continue to use the raw-Gist-ID flow without any action; the passphrase field in `cloud_state.json` is ignored by prior versions.

## Open Questions

- Should `cloud push --passphrase` auto-run on every push once set once (persisted in state), or must it be passed each time? **Proposed:** if `cloud_state.passphrase` is present, push re-applies it (keeps description tag in sync); if absent, push does not invent one. User can always override with `--passphrase` on the command line.
- Should we print the passphrase alongside the Gist ID in `cloud status`? **Proposed:** yes — it's the new primary identifier for humans.
