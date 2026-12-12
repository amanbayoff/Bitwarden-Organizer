# QA Report – Bitwarden Organizer

| | |
|---|---|
| Version | 1.2.0 |
| Report date | 2026-12-12 |
| Data used | Synthetic fixtures only (`tests/fixtures/`, `app/resources/sample_vault.json`) |

This report separates what was **actually executed** from what is **delegated to
CI**. Nothing below claims manual testing that did not happen.

## 1. Environments

| Environment | What ran there |
|---|---|
| Linux x86-64 dev container, Python 3.13.18, PySide6 6.12.1, Qt offscreen platform | Full pytest suite, coverage, Ruff, Gitleaks, pip-audit, actionlint, structure validation, PyInstaller one-file build of the Linux binary + its `--self-test` and `--version` |
| GitHub Actions `windows-latest`, Python 3.13 | Lint, full test suite, one-folder + one-file Windows x64 builds, EXE validation and smoke tests (see §6) |

## 0. Changes in 1.2.0

* **New:** update check on start (can be switched off in *Settings → Updates*) and a
  *Check for Updates* button; delta updates (bsdiff) with fallback to the full
  download; SHA-256 verification before the EXE is replaced; restart and a
  *What's new* window after the update.
* **Changed privacy statement:** the app is no longer fully offline. The update
  check is the only network access (GitHub release assets, https, host
  allow-list); no vault data is sent. Network code is confined to
  `app/services/updater.py` (enforced by `test_security.py`).
* Release workflow publishes `desktop.json` and the delta patch to the
  `update-channel` release.

## 0a. Changes in 1.1.0

* **Fix:** buttons that did nothing (bug #15): delete duplicates, approve deletions, edit proposals, restore categories, reset settings.
* **New:** merge a passkey-only item into the password item of the same account (*Passkeys → Можно объединить*, or *All Items → Объединить…*).
* Review selection kept after actions; progress texts translated.

## 2. Tests executed (local, Linux)

| Suite | Tests | Result |
|---|---:|---|
| `test_importer.py` – import, validation, encrypted/empty/invalid/BOM/non-UTF-8, missing fields, duplicate ids, org export, 5 000-item performance | 26 | pass |
| `test_exporter.py` – identity export, pending/rejected not applied, rename/move/category/delete, secret preservation, atomic write, source protection (path, relative path, symlink), re-import, org export, validation | 15 | pass |
| `test_categorizer.py` – 13 default categories, 14 domain rules, keyword/folder/e-mail signals, password never used, custom rules, domain helpers | 26 | pass |
| `test_duplicates.py` – exact, likely, similar, different users, types, passwords ignored, same id, deleted items | 10 | pass |
| `test_passkeys.py` – detection, incomplete records, unknown records, key material never exposed, no fabrication | 6 | pass |
| `test_review.py` – rename examples, review approve/reject/edit/remove/undo/replace/validation | 23 | pass |
| `test_settings.py` – settings persistence/validation, dashboard statistics | 7 | pass |
| `test_security.py` – network imports only in the updater, network code confined, update hosts allow-list, window start without network, runtime socket guard, no secrets in logs/report, redaction, file permissions, temp cleanup, fixtures synthetic, `.gitignore`, no tracked vault exports | 15 | pass |
| `test_updater.py` (v1.2) – version compare, manifest validation (platform, schema, version, https/host allow-list, sha256, size), redirect refusal, URL refusal before any connection, delta rebuild downloads only the patch, fallback to full on changed base or corrupt patch, damaged full download rejected, EXE replace + `.old` cleanup, restore on failed replace, changelog selection, startup *What's new* + no auto check when disabled, fresh install shows no changelog, manual check → dialog → delta install (real button click), latest/failed messages, setting persisted, source run opens download page, `tools/make_update.py` manifest round trip, useless delta skipped, changelog entries present, Android patch format + fixture | 21 | pass |
| `test_gui.py` – window, all 8 nav buttons, empty states, dashboard numbers, quick actions, search/filters/sort, no secrets rendered, details + manual proposals, rename queue/edit, review workflow, duplicate deletion guard + confirmation, categories + custom rule dialog, passkeys, settings, GUI export integrity, source refusal, import errors, file dialogs, min-size layout (normal and 1.5× font), responsiveness during 8 000-item import, self-test, `--version`; **v1.1: real mouse clicks** on Duplicates delete (+ cancel), Review Select All / Approve (with deletion confirmation) / Undo / Edit / Reject / Remove, Settings restore/reset, merge from Passkeys page → approve → export, manual merge in All Items, refused merge with reason | 32 | pass |
| `test_merge.py` (v1.1) – fixture suggests exactly the Yandex pair (95 %), items with both password and passkey ignored, confidence with empty usernames, ambiguous targets not suggested, 10 refusal rules (different usernames, password/notes/fields in passkey item, no common site, several passkeys, no passkey, target has passkey, different owners, non-login), self-merge, orientation, review rules (target required, not editable, undo), export: pending/rejected not applied, approved merge moves passkey byte-for-byte, password unchanged, URIs/username added, target deleted → skipped, two merges into one target → second skipped, write + re-import + report without secrets, source file unchanged | 20 | pass |
| `test_i18n.py` – every UI string has a Russian translation (AST scan of `tr()` calls, table headers, page titles, enums, categories), placeholders preserved, Russian default + persistence, `tr`/`untr`/plural rules, main window rendered in Russian, Russian import errors / export folders / report, Russian layout fits 1100×700 | 15 | pass |
| `test_android_sync.py` – generated Android files up to date, golden data synthetic | 2 | pass |
| **Total** | **218** | **218 passed, 0 failed, 0 skipped** |

Coverage (branch coverage, `app/`): **91 %** (CI gate: ≥ 85 %).
Uncovered code is mainly modal dialog wrappers (replaced by stubs in tests) and
code executed inside worker threads, which coverage does not trace.

## 3. Static analysis & security checks (local)

| Check | Result |
|---|---|
| `ruff check .` (E, F, W, I, B, UP, N, S/bandit, BLE, C4, SIM, RUF) | pass |
| `ruff format --check .` | pass |
| `tools/validate_structure.py` | pass |
| Gitleaks 8.30.1 `dir` scan with and without allowlist | no leaks |
| Gitleaks canary (planted fake token in a scratch folder) | detected – scanner confirmed working |
| `pip-audit` on `requirements.txt` + `requirements-dev.txt` | no known vulnerabilities |
| actionlint 1.7.12 on `ci-cd.yml` | pass |

## 4. Bugs discovered and fixed

| # | Severity | Bug | Root cause | Fix | Regression test |
|---|---|---|---|---|---|
| 1 | Medium | A card named "Visa" was categorised as *Government* | keyword `visa` (Government) matched the card brand before the card fallback ran | payment cards default to Finance unless a domain rule matches | `test_card_defaults_to_finance` |
| 2 | Medium | All Items: after proposing a change, the selection was lost, so a second proposal on the same item silently did nothing | review change triggered a full model reset | status/category cells are updated in place, selection kept | `test_details_and_manual_proposals` |
| 3 | Medium | Duplicates kind filter showed no groups | enum stored in `QVariant` came back as `str`, identity comparison failed | compare enum values | `test_duplicates_mark_for_deletion` |
| 4 | Medium | Window could not shrink to 1100×700 (Review toolbar 1119 px, Passkeys 852×758 px) | too many controls on one row; oversized stat cards/tables | split toolbar into two rows, compact cards and table minimums | `test_layout_fits_minimum_size` |
| 5 | Low | Dashboard Recent Activity painted stale rows on top of new ones | `deleteLater()` without hiding/unparenting | `clear_layout()` helper hides and detaches widgets | visual check (screenshots) |
| 6 | Low | Activity order showed "Import warning" above "Import completed" | insertion order | newest summary event inserted last | `test_dashboard_stats_match_data` |
| 7 | Low | "Microsoft acc 2" (login.live.com) categorised as Email; Gmail as Software | rule domain specificity | host-specific rules (e.g. `mail.google.com`, `login.live.com`) win over broad ones | `test_domain_rules` |
| 8 | Low | Smart Rename dropped separators ("Slack - Acme" → "Slack Acme") | tokenizer stripped `-` tokens | separators preserved | `test_rename_examples` |
| 9 | Low | Rename checkboxes invisible when unchecked | no QSS indicator style for item views | indicator styles added | visual check |
| 10 | Low | Fixture generator not reproducible | used `hash()` (randomised) | `zlib.crc32` | regenerated fixtures identical |
| 11 | Low | Deprecation warnings from `QSortFilterProxyModel.invalidateFilter()` (Qt 6.12) | API deprecated | use `beginFilterChange()/endFilterChange()` when available | test run shows 0 warnings |
| 12 | High | **Found by Windows CI:** `test_layout_fits_minimum_size` failed on `windows-latest` (window minimum width 1410 px > 1100 px) although it passed on Linux | wider Windows font metrics; page content dictated the window minimum size | every page is wrapped in a scroll area, so content can never force the window above 1100×700 | `test_layout_fits_minimum_size`, `test_layout_fits_with_large_font` |
| 13 | Medium | Russian labels overflowed at 1100×700 (Dashboard 943 px, Review 986 px, Categories 876 px content width vs 850 px available; clipped quick-action and category buttons) | longer Russian strings | word-wrapping stat/activity labels, two-row Review toolbar, shorter labels, wider category list | `test_russian_layout_fits_minimum_window` + screenshots |
| 14 | Low | Security test flagged the word "clipboard" in translated UI text | text search instead of code check | test now inspects the AST for any clipboard API use | `test_no_clipboard_usage` |
| 15 | **High** (reported by the user in v1.0.0) | Duplicates: after checking items, *Mark Checked for Deletion…* did nothing. The same defect silently disabled *Edit…* and approving deletions in Review Changes, *Restore Default Categories* and *Reset to Defaults* | `button()` connected `clicked(bool)` directly; the handlers' first optional parameter (`confirmed` / `new_value`) received `False` and returned immediately. Tests called the handlers directly, so the defect was not caught | `button()` no longer forwards the `checked` argument | 6 new real-click tests; verified that they **fail** with the old code (4 failures) and pass with the fix |
| 16 | Low | Review Changes lost the row selection after *Edit…* / Approve, so Reject/Remove became disabled | model reset on refresh | selection is restored after refresh | `test_click_review_buttons` |
| 17 | Low | Analysis progress texts in the status bar were not translated | missing `tr()` | translated | `test_every_ui_string_has_a_russian_translation` |

## 5. Build verification

| Build | Where | Result |
|---|---|---|
| PyInstaller one-file **Linux** binary (spec validation) | local | built; `--self-test` passed (21/21 checks, frozen=true) on v1.0.0 sources; the self-test now has 24 checks (incl. `ui_language`, `merge_suggested`, `merge_applied`) and is executed on the frozen Windows EXE by CI |
| PyInstaller one-folder **Windows x64** + self-test | GitHub Actions | see §6 |
| PyInstaller one-file **Windows x64** `dist/BitwardenOrganizer.exe` + PE/x64/version checks + self-test + `--version` + 20 s GUI start | GitHub Actions | see §6 |

The Windows EXE cannot be built or executed in the Linux development
container; its build and execution are performed exclusively by the
`build` job on `windows-latest`.

## 6. CI results

CI status is recorded from the GitHub Actions run of the commit that contains
this report. See the *Actions* tab of the repository for the authoritative,
current logs.

History on the development branch:

* Run 48859978820 (commit `3687217`): lint ✅, security ✅, **tests ❌** — 1 failure
  on Windows (`test_layout_fits_minimum_size`, 1410 px > 1100 px; bug #12), build skipped.
* Run 48862367170 (commit `a11ef0a`, Russian UI + layout fix): all jobs green:

| Job | Status |
|---|---|
| Lint & structure (Windows) | ✅ success |
| Tests & coverage (Windows) | ✅ success |
| Secret scanning & dependency audit | ✅ success |
| Windows x64 build & EXE validation (one-folder + one-file, PE/x64 check, FileVersion/ProductVersion 1.0.0, frozen self-test incl. `ui_language`, `--version`, GUI start) | ✅ success |
| Publish GitHub Release | skipped (only runs on manual dispatch on `main`) |

* Run 48942247856 (commit `b18b1be`, **v1.1.0**: button fix + merge): all jobs green —
  lint ✅, tests & coverage (Windows) ✅, secret scanning & dependency audit ✅,
  Windows x64 build & EXE validation (FileVersion 1.1.0, frozen self-test with
  24 checks incl. `merge_suggested` / `merge_applied`) ✅; release skipped (branch run).

* Run 48949352009 (commit `d53e9f0`, **v1.2.0**: updates): all jobs green.
* Release run 48950266757 (`main`, 1.2.0): every gate green, release `v1.2.0`
  published; the update-channel step then failed (CRLF in `SHA256SUMS.txt`
  broke the checksum check of the previous release). Fixed in `ccd9a13`; the
  manifest and the 1.1.0 → 1.2.0 patch (1.1 MB instead of 39 MB) were published
  by the new *Update channel* workflow (run 48950973383, success). The published
  manifest + patch were checked with `app/services/updater.py`: rebuilt EXE is
  byte-identical to the released v1.2.0 EXE.

The release run on `main` repeats every validation job before publishing.

## 7. Manual testing

No interactive, hands-on testing on a physical Windows 11 machine has been
performed. GUI behaviour was verified through automated pytest-qt tests and
rendered screenshots (offscreen Qt platform).

## 8. Remaining known issues / risks

* The EXE is not code-signed (SmartScreen warning on first launch).
* The self-update is tested with fake downloads and a fake EXE path; replacing a
  *running* EXE on Windows and the restart are exercised only by code review
  and the CI smoke tests, not by a real update between two published releases.
  v1.1.0 has no updater, so users of 1.1.0 must download 1.2.0 once by hand.
* The update check needs the repository's release assets to be publicly
  downloadable.
* Windows-specific rendering (Segoe UI font metrics, DPI scaling) is only
  validated by the CI smoke tests, not by visual inspection on Windows.
* Domain grouping uses a built-in suffix list rather than the full Public
  Suffix List.

## 9. Release readiness

Release `v1.2.0` is published only by a `workflow_dispatch` on `main`, which
re-runs lint, tests, security and the Windows build/EXE validation and publishes
only if every job succeeds. v1.0.0 (2026-12-11) and v1.1.0 (2026-12-12) were released the same way.
