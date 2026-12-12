# Bitwarden Organizer

**Organize. Clean. Stay Secure.**

Bitwarden Organizer is a local-first Windows desktop application that organizes
**unencrypted Bitwarden JSON exports**: smart categories, duplicate detection,
passkey detection, smart renaming and a full review-and-approve workflow before
anything is written to a new, Bitwarden-compatible JSON file.

Everything runs on your computer. No cloud, no API calls, no telemetry. Vault
data never leaves the device; the only network request is the optional update
check (see [Updates](#updates)).

![Dashboard](docs/screenshots/dashboard.png)

> Screenshots are rendered from the bundled **synthetic** sample vault
> (`python tools/screenshots.py`). No real vault data is ever used.

---

## Features

| Feature | What it does |
|---|---|
| **Dashboard** | Real statistics from the imported file: totals per item type, passkeys, duplicates, uncategorized items, type distribution chart, recent activity, quick actions and local security status. |
| **JSON Import** | Validates the Bitwarden export structure (individual & organization exports), rejects encrypted/empty/invalid files with clear messages, preserves unknown fields, runs in a background thread. |
| **All Items** | Searchable, sortable table (Name, Username, Website, Type, Folder, Category, Status) with type / folder / category / status filters and a details panel. Passwords, TOTP, notes and keys are never shown. |
| **Smart Categories** | 13 default categories (Social Media, Email, Finance, Shopping, Work & Business, Cloud Storage, Software & Services, Entertainment, Education, Communication, Developer Tools, Government, Other) using domains, item names, folder names and username e-mail domains, with confidence scores. Custom categories and rules are editable. Uncertain matches stay suggestions. |
| **Duplicates** | Exact, likely (same username + domain) and similar-name groups with confidence indicators. Passwords are never compared. Deletion is only ever a *proposal* that needs confirmation and approval. |
| **Passkeys** | Lists FIDO2 credentials (`login.fido2Credentials`) separately, shows available metadata, flags incomplete records and unknown credential records. Passkey data is never modified. |
| **Merge (Объединить)** | Finds accounts stored twice — a password item and a separate passkey-only item for the same site and username (e.g. *Yandex* + *yandex.ru*) — and proposes merging them. The passkey is moved byte-for-byte into the password item, missing URIs/username are added, and the empty passkey item is removed from the export. Manual merge: select two items in *All Items* → *Merge…*. Refused (with the reason) when data could be lost: different usernames, no common website, the passkey item also holds a password/TOTP/notes/fields/attachments, or the target already has a passkey. Applied only after approval. |
| **Smart Rename** | `google.com login → Google`, `INSTAGRAM ACCOUNT → Instagram`, `fb personal → Facebook Personal`, `Microsoft acc 2 → Microsoft Account 2`. Suggestions are editable and must be approved. |
| **Review Changes** | Rename / Move to Folder / Change Category / Delete proposals with original value, proposed value, action and status. Approve, Reject, Edit, Select All, Approve Selected, Reject Selected, Undo, Remove. |
| **JSON Export** | Applies **only approved** changes to a deep copy of the original document, validates it, writes atomically to a *new* file and creates a Markdown summary report. |
| **Settings** | Confidence threshold, duplicate similarity, import size limit, category-as-folder behaviour, report generation, category reset, interface language. |
| **Russian interface** | The UI is in **Russian by default** (Русский интерфейс по умолчанию). English can be selected in *Настройки → Язык интерфейса*; the change applies after restarting the app. Category names, statuses, messages and the export report are translated; category folders created on export use the translated category name. |

<details>
<summary>More screenshots</summary>

| | |
|---|---|
| ![All Items](docs/screenshots/all_items.png) | ![Categories](docs/screenshots/categories.png) |
| ![Duplicates](docs/screenshots/duplicates.png) | ![Passkeys](docs/screenshots/passkeys.png) |
| ![Rename](docs/screenshots/rename.png) | ![Review](docs/screenshots/review.png) |
| ![Settings](docs/screenshots/settings.png) | ![Minimum size 1100×700](docs/screenshots/dashboard_1100x700.png) |

</details>

---

## Installation (end users)

1. Open the repository's **Releases** page and download `BitwardenOrganizer.exe`
   (or `BitwardenOrganizer.zip`).
2. Optionally verify the checksum:
   ```powershell
   Get-FileHash .\BitwardenOrganizer.exe -Algorithm SHA256
   ```
   and compare it with `SHA256SUMS.txt`.
3. Double-click `BitwardenOrganizer.exe`. No installation and no Python required.
   The EXE is not code-signed, so Windows SmartScreen may ask for confirmation.

### Typical workflow

1. In Bitwarden: **Tools → Export vault → File format: `.json`** (unencrypted).
   Store the file in a private folder.
2. **Import JSON** in Bitwarden Organizer.
3. Review **Categories**, **Duplicates**, **Passkeys** and **Rename** suggestions
   and queue the ones you want.
4. Approve or reject them in **Review Changes**.
5. **Export Results** → a new `*_organized.json` (+ `*_organized_report.md`).
   The original file is never modified.
6. Import the new file into Bitwarden (ideally into an empty vault or after
   backing up), then **securely delete** both export files.

> **How categories are exported:** Bitwarden has no "category" field. When
> *"Apply approved category changes as Bitwarden folders"* is enabled
> (default), an approved category change moves the item into a folder with the
> category name (optional prefix such as `Categories/` creates nested folders).
> An explicitly approved *Move to Folder* always wins over a category change.

---

## Development setup

Requirements: Python 3.11+ (CI uses 3.13), Windows 11 x64 for the real build.
Development and tests also run on Linux/macOS.

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate        # Windows  (Linux/macOS: source .venv/bin/activate)
```

```bash
pip install -r requirements-dev.txt
```

### Run locally

```bash
python main.py
```

```bash
python main.py path\to\export.json      # open a file directly
```

```bash
python main.py --self-test --report selftest.json   # headless smoke test (synthetic data)
```

```bash
python main.py --version
```

### Project layout

```
main.py                     entry point (GUI, --self-test, --version)
app/version.py              single source of truth for the version
app/main_window.py          sidebar + page stack + background jobs
app/core/                   importer, exporter, categorizer, duplicate_detector,
                            passkey_detector, renamer, review_manager, domains
app/models/vault.py         read-only, secret-free item projection
app/services/               app state, analysis pipeline, settings, QThreadPool workers
app/ui/                     theme, icons, widgets and the 8 pages
app/utils/                  atomic file writing, logging with redaction, resource paths
app/resources/              icon + SYNTHETIC sample vault (self-test)
tests/                      pytest + pytest-qt suites, synthetic fixtures
tools/                      fixtures, icons, screenshots, structure validation
design/reference.png        UI design reference (Graphite Dark)
```

---

## Testing

```bash
set QT_QPA_PLATFORM=offscreen      # Linux/macOS: export QT_QPA_PLATFORM=offscreen
```

```bash
pytest -q --cov=app --cov-report=term
```

```bash
ruff check . && ruff format --check .
```

```bash
python tools/validate_structure.py
```

Test suites: `test_importer`, `test_exporter`, `test_categorizer`,
`test_duplicates`, `test_passkeys`, `test_review` (rename + review workflow),
`test_settings` (settings + dashboard statistics), `test_security`
(no network imports, runtime socket guard, log/report secret leakage,
fixture sanitisation, `.gitignore` rules, file permissions) and `test_gui`
(navigation, every page, primary actions, export integrity, min-size layout,
responsiveness during an 8 000-item import, self-test).

All test data is **synthetic** (`tools/make_fixtures.py`); every secret-like
value starts with `synthetic-` and this is enforced by a test.

---

## Windows build

```bat
build.bat
```

`build.bat` creates a virtual environment, runs lint + tests, then builds

* `dist\onedir\BitwardenOrganizer\` – one-folder validation build (self-tested)
* `dist\BitwardenOrganizer.exe` – one-file GUI executable (no console window), self-tested

Manual build: `set BWO_BUILD_MODE=onefile` then
`pyinstaller --noconfirm --clean BitwardenOrganizer.spec`.

---

## GitHub Actions workflow

`.github/workflows/ci-cd.yml`

| Job | Runner | Runs on | Purpose |
|---|---|---|---|
| `version` | ubuntu | release only | semver check, must equal `app/version.py`, tag/release must not exist |
| `lint` | windows-latest | every run | Ruff lint + format check, project structure validation |
| `test` | windows-latest | every run | pytest (offscreen Qt), coverage ≥ 85 %, JUnit + coverage artifacts |
| `security` | ubuntu | every run | Gitleaks (full history + working tree, checksum-verified binary), vault-export guard, pip-audit |
| `build` | windows-latest | after lint+test+security | one-folder build + self-test, one-file build, PE/x64/version checks, EXE self-test, `--version`, 20 s GUI start test, ZIP + SHA256SUMS, artifact upload |
| `release` | ubuntu | manual dispatch only | depends on **all** jobs above; verifies checksums and self-test report, refuses existing tags, publishes the release |

Permissions are `contents: read` globally; only `release` has `contents: write`
and uses `GITHUB_TOKEN`. Pushes and pull requests never publish releases.

## Release procedure

1. Bump the version in `app/version.py` (semantic versioning:
   MAJOR = breaking, MINOR = features, PATCH = fixes) and update `QA_REPORT.md`.
2. Merge to `main` and wait for CI to be green.
3. GitHub → **Actions → CI/CD → Run workflow** on `main`, enter the version
   (e.g. `1.0.0`). Tick *dry_run* to exercise every gate without publishing.
4. The workflow validates the version, re-runs every gate, builds and tests the
   EXE, and only then creates tag `v1.0.0` and the release with
   `BitwardenOrganizer.exe`, `BitwardenOrganizer.zip`, `SHA256SUMS.txt` and
   `QA_REPORT.md`. If any gate fails, no tag or release is created.

## Android app

`android/` contains **Bitwarden Organizer for Android** (Kotlin, Jetpack Compose,
Android 7.0+). It has the same features and the same Graphite Dark design as the
desktop app; the interface is Russian by default (English in Settings).

| Module | Contents |
|---|---|
| `android/core` | Plain Kotlin/JVM engine: importer, categories, duplicates, passkeys, smart rename, merge, review, exporter. Its results are checked against the Python engine (`tests/fixtures/golden_analysis.json`, generated by `tools/gen_android.py`); the export output is byte-identical. |
| `android/app` | Compose UI: Dashboard, All Items, Categories, Duplicates, Passkeys (with merge), Smart Rename, Review Changes, Settings. |

* Files are opened and saved only through the Android file picker (Storage
  Access Framework). The imported file is only read; an export to the same
  document is refused and every written file is read back and compared.
* The APK requests only `INTERNET` (optional update check) and
  `REQUEST_INSTALL_PACKAGES` (hands a verified update to the system installer,
  which asks you to confirm). It disables backups and blocks screenshots by
  default (can be turned off in Settings).
* Shared data (category rules, brands, Russian dictionary) is generated from the
  desktop sources: `python tools/gen_android.py` (`--check` in tests).

Build and test (JDK 17+, Android SDK for `:app`):

```bash
cd android && ./gradlew :core:test :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

`BWO_CORE_ONLY=1 ./gradlew :core:test` runs the engine tests without the Android SDK.

### Android CI and release

`.github/workflows/android.yml` runs core tests, Robolectric UI tests (real clicks),
lint, debug and release builds and APK checks (version, no permissions). A release
(tag `android-vX.Y.Z`, never marked *latest*) is created only from **Actions →
Android → Run workflow** with a version equal to `android/VERSION`, after every
gate, and only with an APK signed by the **permanent release key**: the signing
certificate is pinned in `android/signing-cert.sha256`. The keystore is never
committed; the workflow reads it from the repository secrets
`BWO_KEYSTORE_BASE64`, `BWO_KEYSTORE_PASSWORD`, `BWO_KEY_ALIAS`,
`BWO_KEY_PASSWORD`. Keep a safe backup of the keystore: without it, updates
can no longer be installed over an existing installation.

---

## Updates

Both apps check for a new version when they start (**Settings → Updates**: the
automatic check can be switched off; *Check for Updates* checks on demand).

* The check downloads one small manifest from this repository's GitHub release
  `update-channel` (`desktop.json` / `android.json`). Only `https` and the hosts
  `github.com`, `objects.githubusercontent.com` and
  `release-assets.githubusercontent.com` are allowed (redirects included). No
  vault data, identifiers or statistics are sent.
* **Delta updates:** when the installed file matches the previous release, only a
  bsdiff patch is downloaded and the new file is rebuilt locally. Otherwise, or if
  anything does not match, the full file is downloaded. The result must match the
  SHA-256 in the manifest before it is installed.
* **Windows:** the new EXE replaces the old one next to it (the old one is kept as
  `.old` until the next start) and the program restarts. A source checkout only
  opens the download page.
* **Android:** the APK must have the same package, the announced version and the
  same signing key; Android's installer then asks for confirmation.
* After an update a **What's new** window lists the changes
  (`app/resources/changelog.json`).
* Releases publish the manifest and patch automatically
  (`tools/make_update.py`, release jobs in both workflows).

## Security architecture

* **Local processing** – vault data never leaves the device. The only network
  code is the update check in `app/services/updater.py` (`test_security.py`
  forbids network modules everywhere else and blocks sockets at runtime during
  import, analysis, export and window start); Qt networking modules are
  excluded from the build. No telemetry or analytics.
* **Read-only source** – the import file is opened read-only; export refuses
  to write to the source path (also via symlinks/relative paths).
* **Secret-free model** – UI/analysis objects never contain passwords, TOTP,
  card numbers, notes content or passkey keys; categorisation and duplicate
  detection never read password values.
* **No secret logging** – the app never logs item content; a redacting log
  filter adds defence in depth. Logs: `%APPDATA%\BitwardenOrganizer\logs`.
* **No clipboard** – the app never copies secrets to the clipboard.
* **Atomic, private writes** – exports are written to a temp file created with
  owner-only permissions in the target folder, fsync'd and renamed.
* **Approval gate** – only *approved* changes are applied; deletions require a
  confirmation when proposed and again when approved.
* **Repository hygiene** – targeted `.gitignore` rules for exports/backups/keys
  (no blanket `*.json` rule), Gitleaks in CI, synthetic fixtures only.

## Known limitations

* Only **unencrypted** Bitwarden JSON exports are supported (encrypted and CSV
  exports are rejected with an explanation).
* Bitwarden has no category field; categories are exported as folders (or kept
  as app metadata only). Organization exports use collections, so folder moves
  are skipped for them and listed in the report.
* Passkeys can only be restored if the export contains their private key
  (`keyValue`); some websites may require re-registration.
* Domain grouping uses a built-in list of multi-part suffixes (offline), not
  the full Public Suffix List.
* Category rules, custom categories and settings are stored in
  `%APPDATA%\BitwardenOrganizer\settings.json`; proposals are session-only.
* The EXE is not code-signed.

Bitwarden is a trademark of Bitwarden Inc. This project is independent and not
affiliated with or endorsed by Bitwarden Inc.
