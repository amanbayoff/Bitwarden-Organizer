# QA Report – Bitwarden Organizer for Android

| | |
|---|---|
| Version | 1.0.0 (see `android/VERSION`) |
| Report date | 2026-12-12 |
| Data used | Synthetic fixtures only (`tests/fixtures/`) |

This report separates what was **actually executed** from what was only
**built**. Nothing below claims testing on a physical phone.

## 1. Environments

| Environment | What ran there |
|---|---|
| Linux dev container, JDK 21, Gradle 9.7.1, Kotlin 2.3.0 | `:core` engine tests (JVM). The Android SDK repository (`dl.google.com`) is not reachable there, so `:app` is not built locally. |
| GitHub Actions `ubuntu-latest`, JDK 17, Android SDK 36 (workflow `android.yml`) | `:core:test`, Robolectric UI tests, Android lint, debug and release builds, APK checks (version, permissions); signing and publishing on release |

## 2. Tests

| Suite | Tests | What it covers |
|---|---:|---|
| `core` `GoldenParityTest` | 6 | Domain/URI handling, smart names, analysis of the fixture, a 5 000-item and a mixed vault equal the **Python engine's results** (`tests/fixtures/golden_analysis.json`); export is **byte-identical** to the desktop export |
| `core` `CoreTest` | 14 | Importer (invalid/encrypted/oversized input), categories, duplicates, passkeys, rename, review rules, merge rules, export validation |
| `core` `SessionTest` | 7 | Settings validation, activity log, proposals, deletion safety, export of approved changes only |
| `core` `AndroidI18nTest` | 2 | Every user-visible string of the app has a Russian translation; placeholders survive |
| `core` `UpdatesTest` | 9 | Delta patch from the Python tool applies byte-exactly, corrupt patches refused, version compare, https + GitHub host allow-list, manifest validation, only newer versions reported, delta downloads only the patch, fallback to the full download, damaged download refused, download size limit, changelog selection |
| `app` `AppUiTest` (Robolectric, real clicks) | 16 | Navigation, import button, all-items filters, merge from All Items and Passkeys, duplicate deletion with confirmation, rename, review approve/undo, export request, report, language switch + settings save, **update**: *Check for Updates* button, auto-check switch saved, *Update available* dialog (*Later* / *Update now*), *What's new* only after an update, status messages |
| `app` `MainActivityTest` (Robolectric) | 2 | Screenshot protection on by default; requested permissions are exactly `INTERNET` + `REQUEST_INSTALL_PACKAGES`; backups disabled |

Core results were executed locally and in CI; app results are from CI (see §4).

## 3. Permissions and privacy

* `INTERNET` – used only by the optional update check (Settings → Updates; can be
  switched off). Requests go only to `github.com`,
  `objects.githubusercontent.com` and `release-assets.githubusercontent.com` over
  https; every redirect is checked. No vault data is sent.
* `REQUEST_INSTALL_PACKAGES` – hands a downloaded update to Android's installer.
  Before that the APK must match the manifest's SHA-256, have the same package
  name and the announced version, and (where Android reports it) the same signing
  certificate. Android asks the user to confirm every installation.
* Vault files are read and written only through the system file picker; backups
  are disabled; screenshots are blocked by default.
* The CI checks that the APK requests exactly these two permissions.

## 4. CI results

See the *Actions* tab for the authoritative logs. History on the development branch:

* Run 48944776062: compiled; 1 UI test failed (toolbar scrolled out of the list) → fixed with a sticky toolbar.
* Run 48945328085 (commit `82bd359`): all jobs green after a re-run of a Maven Central rate-limit (HTTP 429) failure.
* Run 48949064710 (commit `3969f90`, update feature): compile error (`this::fetch` inside a coroutine) → fixed in `596de6b`.
* Run 48949351994 (commit `d53e9f0`): all jobs green (core, 16 + 2 Robolectric tests, lint, APK builds and permission checks).
* Release run 48950268569 (`main`, 1.0.0): all gates green; signing stopped as designed because the
  signing-key secrets are not set yet, so **no APK was published**.
* Release run 48960944398 (`main`, commit `2bf7810`): all gates green; APK signed with the pinned
  certificate (`0daed106…34e5`), exact permissions verified; release `android-v1.0.0` and
  `android.json` on the update channel published (SHA-256 of the downloaded APK matches the manifest).

## 5. Not tested / known risks

* No test on a physical device or emulator: the UI was exercised with Robolectric only.
* The real download and installation of an update (PackageInstaller, the
  "install unknown apps" permission screen, the signature check on a real APK)
  is not covered by automated tests; it is first exercised by the next release.
* Version 1.0.0 is the first release, so there is no delta patch yet; the
  manifest for 1.0.0 offers only the full APK.
* The update check needs the repository's release assets to be publicly
  downloadable.

## 6. Release

A release (tag `android-vX.Y.Z`) is published only by a manual run of the
Android workflow after all gates pass, and only with an APK signed by the
permanent key whose certificate SHA-256 is pinned in `android/signing-cert.sha256`.
