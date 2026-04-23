## 1. Passphrase validation & constants

- [x] 1.1 Add module `takemyset/cloud/passphrase.py` with `PASSPHRASE_PREFIX = "takemyset:"`, `MIN_LENGTH = 6`, and a `validate_passphrase(value: str) -> str` function that enforces length ≥ 6, ASCII alphanumeric only, at least one letter AND one digit, and returns the lowercased value (raising `ValueError` with a clear message on failure).
- [x] 1.2 Add helper `build_description_marker(passphrase: str) -> str` returning `f"{PASSPHRASE_PREFIX}{passphrase}"`, and `parse_passphrase_from_description(desc: str) -> Optional[str]` that returns the passphrase if `desc` begins with the marker prefix (case-insensitive), else `None`.
- [x] 1.3 Unit tests in `tests/test_cloud_passphrase.py` covering: accept `Dev42x9` → `dev42x9`; reject `ab12`, `abcdef`, `123456`, `dev-42x9`, `中文dev42`; marker parse accepts `takemyset:dev42x9` and `TAKEMYSET:Dev42x9`, rejects `notakemyset:dev42x9`.

## 2. Gist backend extensions

- [x] 2.1 Add `GistBackend.list_user_gists(self) -> list[dict]` that pages through `GET /gists?per_page=100`, follows the `Link: rel="next"` header until exhausted, and returns a list of `{"id": str, "description": str | None, "updated_at": str}` dicts. Use the existing `_request_with_retry` helper.
- [x] 2.2 Add `GistBackend.update_gist_description(self, gist_id: str, description: str) -> None` that issues `PATCH /gists/:id` with `{"description": description}` and raises `GistError` on non-2xx.
- [x] 2.3 Add `GistBackend.find_gist_by_passphrase(self, passphrase: str) -> list[str]` that calls `list_user_gists`, filters by `parse_passphrase_from_description(desc) == passphrase`, and returns the list of matching Gist IDs (0, 1, or more).
- [x] 2.4 Extend `tests/test_gist_backend.py` with fake-HTTP tests for `list_user_gists` (pagination with two pages), `update_gist_description` (PATCH payload assertion), and `find_gist_by_passphrase` (zero/one/multi match, case-insensitive description).

## 3. Local state schema

- [x] 3.1 Extend `takemyset/cloud/local_state.py` with `get_passphrase() -> Optional[str]` and `update_cloud_state(..., passphrase: Optional[str] = None)` so the passphrase key can be written/cleared. Absent field = absent passphrase; never write empty string.
- [x] 3.2 Update unit tests (`tests/test_sync_engine.py` or new `tests/test_local_state.py` if none exists) to verify the passphrase field round-trips and that old state files lacking the field still load cleanly.

## 4. CLI wiring

- [x] 4.1 In `takemyset/cli/main.py`, add the `--passphrase <value>` option to the `cloud push` subparser, make the `cloud pull` subparser accept an optional positional `passphrase` OR `--passphrase <value>` (prefer positional for ergonomics), and extend `cloud connect` to accept `--passphrase <value>` as an alternative to the positional Gist ID (mutually exclusive).
- [x] 4.2 Validate the passphrase via `validate_passphrase` at the CLI boundary in every command that accepts one; surface the `ValueError` message as a non-zero exit with a `[cloud <cmd>] <msg>` prefix.

## 5. Push flow integration

- [x] 5.1 In `takemyset/cli/cloud_commands.py::cmd_cloud_push`, resolve the effective passphrase with the precedence: `--passphrase` CLI arg → `cloud_state.passphrase` (if set) → `None`.
- [x] 5.2 When an effective passphrase is present, call `backend.find_gist_by_passphrase(passphrase)` before creating/updating the Gist. Implement the collision logic from design Decision 3: zero matches → proceed; one match whose ID equals local `gist_id` → proceed; otherwise abort with a clear error.
- [x] 5.3 After a successful push, call `backend.update_gist_description(gist_id, build_description_marker(passphrase))` and persist `passphrase` to `cloud_state.json` via `update_cloud_state`. If no passphrase is in play, leave both the description and the stored field untouched.
- [x] 5.4 Add `tests/test_cloud_passphrase.py::test_push_*` cases: (a) first push with passphrase creates Gist + stores passphrase; (b) re-push same passphrase is idempotent; (c) push with conflicting remote Gist aborts without modification; (d) push without passphrase on a state with stored passphrase re-applies the description.

## 6. Pull / connect flow integration

- [x] 6.1 In `cmd_cloud_pull`, if a passphrase is supplied, validate it then call `find_gist_by_passphrase`. Map zero matches → error (hint to run push on source machine), multi match → error listing IDs, single match → store the resolved Gist ID + passphrase in `cloud_state.json` before invoking the existing pull logic.
- [x] 6.2 Add `cmd_cloud_connect` handling for `--passphrase`: same resolution logic as pull, but persist state and exit without downloading items. If both positional `<gist-id>` and `--passphrase` are given, emit the mutually-exclusive error defined in the spec.
- [x] 6.3 Tests: (a) pull with passphrase resolves and writes `cloud_state.json`; (b) pull with unknown passphrase exits non-zero with the documented hint; (c) pull with ambiguous passphrase exits non-zero listing IDs; (d) connect with passphrase + gist-id exits with mutual-exclusion error; (e) connect with passphrase resolves and stores without touching item files.

## 7. Status output

- [x] 7.1 In `cmd_cloud_status`, read the stored passphrase and, when non-empty, print a dedicated line (e.g. `passphrase: dev42x9`) adjacent to the Gist ID line. When absent, do not print the line and do not alter other output.
- [x] 7.2 Add a regression test that `status` output (captured via capsys) contains the passphrase line when set and omits it when absent.

## 8. Documentation

- [x] 8.1 Update `README.md` Cloud Sync section to show the new ergonomic flow: `cloud push --passphrase dev42x9` on machine A, `cloud pull dev42x9` on machine B. Keep the raw-Gist-ID example below it as an alternative.
- [x] 8.2 Update `USAGE_GUIDE.md` with a "Passphrase sync" subsection covering format rules, collision errors, and the security note that passphrases are discovery keys, not credentials.
- [x] 8.3 Update `CHANGELOG.md` under the next unreleased version with a "Cloud sync passphrases" entry summarizing the new CLI surface.

## 9. Verification

- [x] 9.1 Run `pytest` and ensure all existing + new tests pass.
- [ ] 9.2 Manual smoke test: on a real GitHub account, push with a passphrase, verify the Gist description on github.com, pull on a second checkout directory using only `cloud login` + `cloud pull <passphrase>`.
- [x] 9.3 Run `openspec validate --strict` on the change and confirm no errors before archival.
