# Changelog — MailProcessor

All notable changes to this project will be documented in this file.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)

---

## [Unreleased]

### Added

- **Policy P-022 Dual-Use Headless CLI, Product Skill & Entry Points (`mailprocessor_cli.py`, `main.py`, `pyproject.toml`, `SKILL.md`, `llm.txt`, `llms.txt`) (2026-11-26)**:
  - **Headless CLI ohne PySide6-Pflicht**: Neues Modul `mailprocessor_cli.py` und `[project.scripts]`-Einstiegspunkt `mailprocessor` sowie direkte Dispatch-Weiche in `main.py` (`--version`, `status`, `scan [--apply]`, `snapshot [--out]`, `register`, `unregister --yes|--dry-run`, `launch [--dry-run]`, `store-readiness`) mit maschinenlesbarer `--json`-Ausgabe und redigierten Pfadhinweisen.
  - **Mitgelieferte LLM-Dokumentation (P-022)**: `SKILL.md` und `llm.txt` angelegt sowie `llms.txt`, `README.md` und `README-DE.md` aktualisiert.
  - **Vertragstests**: `tests/test_cli_and_p022.py` und `tests/test_metadata.py` um CLI-, P-022- und Entrypoint-Verträge erweitert (`127/127` Pytest-Tests).

- **Multi-Resolution App-Icon Suite, PWA/Store-Assets & Runtime-Window-Icon-Integration (2026-09-22)**:
  - **1024x1024 Master-PNGs**: Hochauflösendes Master-Icon (`MailProcessor.png`, `DesktopIcon.png`, `icon.png`) mit originalgetreuer Roboter-Briefumschlag-Markenidentität und Schärfung generiert.
  - **7-Layer Windows-ICOs**: Standardisierte Multi-Resolution-ICOs (16, 24, 32, 48, 64, 128, 256 px @ 32 bpp RGBA) für Desktop-Shortcuts, Taskleiste und Windows Explorer in Root, `resources/icon.ico` und `assets/` bereitgestellt; SHA-256-Synchronität zwischen Build- und Runtime-Icon gesichert.
  - **Favicon-Suite**: 4-Layer-Favicon (`favicon.ico` mit 16, 24, 32, 48 px) sowie PNG-Favicons (16x16, 32x32) in Root, `assets/` und `mobile_icons/` integriert.
  - **Mobile & PWA-Suite**: W3C `manifest.json`, Standard- und maskierbare Icons (192x192, 512x512) mit Schutzzone sowie Apple-Touch-Icons (180x180) in `mobile_icons/` und `assets/` angelegt.
  - **Microsoft Store & Windows App Tiles**: Vollständiges Kachel-Set (`icon_44x44.png`, `icon_50x50.png`, `icon_150x150.png`, `icon_310x310.png`, `icon_310x150.png` / `Wide310x150Logo.png`) und Dokumentation in `store_assets/` bereitgestellt.
  - **Laufzeit-Einbindung**: `get_app_icon()` in `tray.py` bereitgestellt und in `main.py`, `settings_dialog.py` (`SettingsDialog`) und `installer.py` (`InstallerWizard`) via `setWindowIcon()` angebunden.
  - **Vertragstests**: `tests/test_assets_and_icons.py` mit 6 umfassenden Tests zur Validierung aller Layer, Dimensionen, Paritäten, PWA-Struktur und Laufzeit-Icon-Funktion implementiert (96 Tests bestanden, 100% grün).

### Fixed

- **Review-Befunde zur Headless-CLI und zum Tool-Download (`mailprocessor_cli.py`, `tool_manager.py`) (2026-12-06)**:
  - **`--json` vor dem Subcommand**: `mailprocessor --json status` liefert jetzt JSON wie `mailprocessor status --json`. Der Parser-Default hatte den bereits gesetzten Wert zurückgesetzt.
  - **Tippfehler im Subcommand**: Ein unbekanntes erstes Wort (z. B. `statsu`) endet mit Exit-Code 2 statt die Tray-GUI zu starten. Argumente mit führendem `-` bleiben bei der GUI, weil Qt eigene Optionen auswertet.
  - **`snapshot --out ""`**: endet mit Exit-Code 2 statt nach stdout zu schreiben.
  - **Release-Archive nur über HTTPS**: `download_tool()` lehnt `http://` ab und verwendet die bereinigte URL.
  - **Tests**: Der Schema-Test nutzt `ftp://example.com/release.zip` statt einer lokalen `file:///`-Adresse. Fünf neue Regressionstests (132 Pytest-Tests).

- **Top-Level-Config-Normalisierung & ToolManager Download-/Script-Härtung (`config.py`, `tool_manager.py`) (2026-11-26)**:
  - `config.load()` normalisiert nun auch ungültige Typen/Werte der Top-Level-Felder `language`, `first_run` und `start_with_windows` sicher auf Defaults statt fehlerhafte Strings (z. B. `"false"`, `"yes"`) als `True` zu übernehmen.
  - `ToolManager._find_tool()` und `find_script_in_folder()` prüfen `is_file()` statt `exists()`, damit Verzeichnisse mit Skriptnamen nicht als Startskript erkannt werden.
  - `ToolManager.download_tool()` validiert `zipball_url` auf `http://`/`https://`-Schema, weist Symlink-Einträge im ZIP-Archiv ab und bereinigt unvollständige `.zip`-Dateien bei Stream-Fehlern.
  - 5 neue Regressionstests in `tests/test_config.py` und `tests/test_tool_manager.py`.

- **Symmetrische Quote-Härtung im Autostart-Parser, Bereinigung doppelten Config-Saves & CodeQL-URL-Check (settings_dialog.py, tray.py, tests/test_installer.py) (2026-11-24)**:
  - **Symmetrische Anführungszeichen-Prüfung**: `settings_dialog._command_tokens()` lehnt nun symmetrisch sowohl verwaiste öffnende als auch verwaiste schließende oder einzelne Anführungszeichen (`startswith(q) != endswith(q)` bzw. `stripped == q`) ab.
  - **Kein doppeltes Speichern bei Einstellungs-Übernahme**: Redundantes `cfg_module.save(self._cfg)` in `MailProcessorTray._open_settings()` nach bereits erfolgter Persistierung in `SettingsDialog._on_save()` entfernt.
  - **CodeQL Alert `#4` (`py/incomplete-url-substring-sanitization`)**: Substring-Prüfung in `tests/test_installer.py` auf exaktes Präfix `.startswith("https://github.com/")` umgestellt; 2 neue Regressionstests in `tests/test_settings_dialog.py`.

- **Einstellungs-/Autostart-Resilienz, atomarer Snapshot-Export & Fail-Closed Store-Readiness-Audit (tray.py, settings_dialog.py, snapshot_export.py, store_readiness.py, update_files.py) (2026-11-23)**:
  - **Kein ungewolltes Speichern bei „Abbrechen" & exakte Autostart-Prüfung**: `MailProcessorTray._open_settings()` stellt bei `Cancel` nun neben `tools` auch `language`, `start_with_windows` und die globale UI-Sprache wieder her, ohne `config.json` auf die Festplatte zu schreiben. `settings_dialog._is_current_autostart_command()` verlangt exakte Argumentanzahl sowie balancierte Anführungszeichen, sodass veraltete Zusatz-Flags (z. B. `--self-test`) repariert werden; `_refresh_table()` formatiert Skriptpfade plattformneutral über `pathlib.Path`.
  - **Snapshot-Redaktion & atomares Schreiben**: `_redact_path_hint()` bewahrt das `HOME`-Label auch bei fehlendem/leerem `LOCALAPPDATA`-Fallback, ignoriert reine Whitespace-Pfade, verhindert `CWD`-Auflösung relativer Pfade und normalisiert `..`-Segmente vor der Tail-Redaktion. `_read_app_version()` liest `pyproject.toml` gezielt aus `[project]`, und `write_snapshot()` schreibt atomar über `os.replace` inklusive Temp-File-Cleanup bei Fehlern.
  - **Store-Readiness-Prüfgates**: `store_readiness.py` prüft Release-Artefakte auf exakte Versionsgrenzen und verwirft Symlinks sowie laufwerksrelative Pfade, verlangt den `restrictedcapabilities`-Namespace (`rescap:Capability`) für `runFullTrust`, parst PEP-508/503-Abhängigkeiten mit Wortgrenzenabgleich gegen `THIRD_PARTY_LICENSES.txt`, unterscheidet echte WACK-XML-/Protokoll-`PASS`-Nachweise von Prosa-Platzhaltern, schließt Archiv-/Venv-Bäume aus und fängt `UnicodeDecodeError` fail-closed als Blocker ab.
  - **Wartungsskript-Cleanup**: `update_files.py` räumt temporäre Dateien bei fehlgeschlagenem `os.replace()` zuverlässig auf und behandelt ungültiges UTF-8 kontrolliert als `MaintenanceError` (Exitcode `2`).
  - **Regressionstests**: 8 neue Tests in `tests/test_bugsweep_snapshot_readiness_and_settings_20261123.py` ergänzt.

- **Defensive Tool-Konfiguration beim Laden (config.py) (2026-10-27)**:
  - Gespeicherte Toolfelder werden beim Laden nun typgeprüft normalisiert.
    Ungültige Werte für `enabled`, `path`, `main_script` oder `installed_by`
    fallen auf sichere Standardwerte zurück, statt spätere Pfadprüfungen mit
    `TypeError` abbrechen zu lassen.
  - Neuer Regressionstest deckt eine beschädigte JSON-Konfiguration mit
    Objekt-/Listenwerten ab und durchläuft den echten Tool-Pfadcheck.

- **Installer-Synchronisation, Provenance-Erhalt & Skript-Validierung (installer.py & tool_manager.py) (2026-09-18)**:
  - **Synchronisation abgewählter Tools**: In `InstallerWizard._on_finish()` werden abgewählte Tools nun explizit deregistriert (`self._tm.unregister(tid)`), anstatt sie unverändert aktiviert zu lassen, wenn sie zuvor (z. B. durch Download oder Vorbelegung) aktiviert wurden.
  - **Provenance-Erhalt bei GitHub-Downloads**: Tools mit `installed_by="github"` behalten ihre Herkunfts-Metadaten bei Abschluss des Assistenten, anstatt pauschal mit `"installer"` überschrieben zu werden.
  - **Validierung von Skript- und Ordnerpfaden**: `tool_manager.register()`, `is_path_valid()` und `launch()` prüfen nun strikt `is_file()`, um das Registrieren und Ausführen von Verzeichnissen als Python-Skripte zu unterbinden. `register_from_script_path()` und `PathsPage.isComplete()` unterstützen nun sowohl direkte Skriptdateien als auch Tool-Verzeichnisse über `find_script_in_folder()`.
  - **Regressionstests**: Test-Suite um 5 neue Unittests in `test_installer.py` und `test_tool_manager.py` erweitert (90 Tests bestanden, 100% grün).

- **Snapshot-Export, Pfad-Redigierung und Version-Discovery (snapshot_export.py & tool_manager.py) (2026-09-11)**:
  - **Pfad-Redigierung ohne Trailing-Dot**: `_path_hint_relative_to()` lieferte bei Identität mit dem Basispfad (`LOCALAPPDATA` oder `HOME`) fälschlicherweise `"LOCALAPPDATA/."` bzw. `"HOME/."`, da `Path.relative_to()` den Wert `Path(".")` mit `.as_posix() == "."` zurückgibt und der Leer-String-Check nicht griff; korrigiert zu `if not relative_text or relative_text == ".": return label`. In `_redact_path_hint()` werden `.`-Bestandteile bei relativen Pfaden nun explizit gefiltert.
  - **Robuste Version-Discovery**: `_read_app_version()` und `tool_version()` unterstützen nun auch Changelog-Versionsüberschriften mit optionalem `v`-Präfix (`## [vX.Y.Z]` oder `## vX.Y.Z`). Bei fehlendem oder ausgelassenem `CHANGELOG.md` fällt `_read_app_version()` automatisch auf `pyproject.toml` bzw. `importlib.metadata` zurück.
  - **Sicheres Snapshot-Schreiben**: `write_snapshot()` prüft `destination.parent` vor `mkdir(parents=True, exist_ok=True)`, um unnötige oder fehlerhafte Aufrufe bei reinen Dateinamen im aktuellen Verzeichnis zu vermeiden.
  - **Regressionstests**: Test-Suite um 4 neue Unittests für Redaktions-Dot-Handling, Version-Discovery-Fallbacks, relatives Snapshot-Schreiben und v-Präfix-Parsing erweitert (85 Tests bestanden, 100% grün).

### Marketing, Discoverability & Architecture

- **Pfad B Marketing, Bilingual Navigation & Governance Invariants (2026-09-10)**:
  - **Dual Mermaid Diagrams**: Upgraded `README.md` and `README-DE.md` with dual diagrams compliant with `HOOK-BANNER-ASSET-01` (all node/edge labels strictly quoted):
    1. System architecture and component flow (`flowchart TD`) connecting user interaction, PySide6 desktop core, isolated `%LOCALAPPDATA%` storage, setup wizard, Zip-Slip-protected GitHub installer, and detached subprocess tool runners.
    2. End-to-end execution lifecycle sequence diagram (`sequenceDiagram` with `autonumber`) illustrating app launch, automatic sibling scanning, GitHub release downloads, unprivileged subprocess invocation (`RunAsInvoker`), and redacted snapshot export.
  - **Bilingual Parity & Quick Navigation**: Added table-of-contents quick navigation and language switcher to both English and German READMEs. Added expanded Shields.io badges for Windows System Tray platform, PySide6 Qt GUI, 100% Local-First privacy, 48h security SLA, and ruff code style.
  - **Governance & Runtime Invariants**: Formalized operational guarantees in both READMEs across eight explicit invariants (`INV-LOCAL-01` Zero Egress, `INV-NOELEV-02` Non-Elevation, `INV-ZIPSLIP-03` Zip-Slip Defense, `INV-CFGISO-04` Local AppData Isolation, `INV-PROCLIF-05` Subprocess Lifecycle, `INV-REDACT-06` Deterministic Snapshot Redaction, `INV-OSPAR-07` Cross-Platform Smoke Matrix, `INV-SLA-08` Security Response & Triage SLA).
  - **Doc-Bricks Ecosystem Matrix**: Expanded related tools table covering all sibling doc-bricks tools (UniversalMailCleaner, UniversalDocsGrabber, UniversalInvoiceMail, FormularErstellen, PDFtoPDFocr, DokuZen) and open-bricks umbrella governance.
  - **Contract Test Suite**: Expanded `tests/test_metadata.py` with automated assertions verifying sequence diagram syntax, invariant presence in both languages, and quick navigation structure.
  - **LLM Context & Metadata**: Updated `llms.txt` timestamp to 2026-09-10 and documented invariants and dual diagrams.

### Maintenance

- **Technical Hygiene, PEP 639 License Standardization & Git Tracking Protection (2026-10-31)**:
  - **Git Tracking Protection & .gitignore Hardening**: Untracked `MARKETING-LOG.txt` from git repository index and updated `.gitignore` to strictly exclude `MARKETING-LOG.txt`, `*.receipt.json`, `dist/`, and `build/`, enforcing GITHUB-POLICY zero-pollution requirements.
  - **PEP 639 License Compliance**: Modernized `pyproject.toml` with `license = "MIT"` and `license-files = ["LICENSE"]`, removing redundant `"License :: OSI Approved :: MIT License"` classifier to prevent `InvalidConfigError` in modern setuptools, and declared Python 3.13 support.
  - **CI Workflow Hardening**: Expanded multi-OS `source-smoke` and Windows test matrices in `.github/workflows/tests.yml` to include Python 3.13.
  - **Contract Test Suite Expansion**: Updated `tests/test_metadata.py` with automated assertions for PEP 639 license structure, absence of conflicting OSI classifiers, `.gitignore` log protection, and untracked status of `MARKETING-LOG.txt` (106/106 tests passing, 100% green).


- **Technical Hygiene, CI Workflow Hardening & Metadata Contract Suite (2026-09-06)**:
  - **CI Workflow Hardening**: Upgraded `.github/workflows/tests.yml` to official stable actions (`actions/checkout@v4`, `actions/setup-python@v5` with pip cache), added concurrency control with `cancel-in-progress: true`, added a dedicated `ruff check .` linting gate on Windows, and added a multi-OS `source-smoke` matrix job across Ubuntu and macOS for Python 3.10-3.12 executing `source_platform_smoke.py` and `test_source_platform_smoke_contract.py`.
  - **PEP 621 Metadata**: Enhanced `pyproject.toml` with standard classifiers (`Environment :: Win32 (MS Windows)`, `Environment :: X11 Applications :: Qt`, `Topic :: Communications :: Email`, `Topic :: Desktop Environment`, `Topic :: Utilities`), complete ecosystem URLs (Homepage, Repository, Bug Tracker, Changelog, Documentation, Security, Parent Organization, Umbrella Ecosystem), and `[tool.ruff]` configuration.
  - **Code & Lint Hygiene**: Resolved 18 lint issues reported by `ruff check .`, cleaning unused imports and variables across `config.py`, `installer.py`, `settings_dialog.py`, `tests/test_i18n.py`, `tests/test_installer.py`, `tests/test_settings_dialog.py`, and `tests/test_tray_icon.py`.
  - **Bilingual Security Policy**: Hardened `SECURITY.md` with supported versions table (`0.1.x`), 48-hour response SLA, official security contacts (`security@ellmos.ai`, `support@lukasgeiger.com`, `lukas@open-bricks.org`), GitHub Security Advisories link, and explicit core invariants (Local-First & Zero-Egress, Non-Elevation, Zip-Slip path traversal protection, local config isolation).
  - **Gitignore Hardening**: Added `.ruff_cache/`, `.coverage`, `htmlcov/`, `*.sync-conflict-*`, and patch patterns to `.gitignore`.
  - **Contract Test Suite**: Added `tests/test_metadata.py` with 6 automated contract tests covering CI workflow integrity, PEP 621 metadata, security policy invariants, gitignore rules, README bilingual parity, and `llms.txt` integrity. Test suite expanded from 73 to 79 tests (100% pass).
  - **Documentation Parity**: Updated `README.md` and `README-DE.md` with test pass badges (79 passed), security policy badges, umbrella ecosystem badges, and synchronized test counts. Updated `llms.txt` timestamp to 2026-09-06 and verified test status.

- **Platform/status contract readback (2026-08-26)**:
  - Confirmed that Windows desktop is the only active product line and that the
    removed web/PWA/Capacitor files are historical, not open implementation gates.
  - Linked the macOS/Linux source smoke and the separate native/device and Store
    evidence required before any broader platform claim.
  - Verified 73/73 Pytest tests, source-platform smoke, Compileall, active
    documentation links, UTF-8/NUL hygiene, and whitespace consistency.
- **Fail-closed Microsoft Store readiness gate (2026-08-16)**:
  - Added `store_readiness.py` with human-readable and JSON output for release
    hashes, Store metadata, AppxManifest capabilities, privacy/support files,
    dependency licenses, MSIX presence, and WACK evidence.
  - Derived the required `runFullTrust` and `internetClient` capabilities from
    the external process/autostart and opt-in GitHub installer behavior.
  - The current v0.1.0 audit is deferred: the source ZIP hash matches, while the
    desktop EXE hash differs from `SHA256SUMS.txt`; Store metadata, manifest,
    privacy/support material, MSIX, and WACK evidence are still absent.
  - Added six regression tests for a complete fixture, tampered release,
    checksum path traversal, missing FullTrust declaration, missing
    privacy/support material, and self-exclusion during capability detection.
- **Platform scope synchronization (2026-08-14)**:
  - Aligned release, README, export-format, and LLM documentation with the intentional removal of the former web/PWA companion.
  - Kept `mailprocessor-suite-v1.json` as a redacted local-reference export; it does not establish a mobile, synchronization, Store, or native macOS/Linux release path.
- **Security & License Audit (2026-08-14)**:
  - **Security**: Added archive member path validation in `tool_manager.py` (`download_tool`) against Zip Slip path traversal (CWE-22) when downloading and extracting release archives.
  - **License & Dependency Inventory**: Synchronized `THIRD_PARTY_LICENSES.txt` and `test_third_party_licenses.py` with the current desktop runtime dependencies (`PySide6`, `PySide6_Addons`, `PySide6_Essentials`, `shiboken6`), removing legacy npm references from the previously deleted web companion. Aligned `pyproject.toml` dependencies (`PySide6>=6.6.0`) with `requirements.txt`.
  - **Git & Repository Hygiene**: Cleaned obsolete `web_companion/icons/` ignore line in `.gitignore` and registered `"license": "MIT"` in `.SOFTWARE/releases.json`.
  - **Test Suite**: Added unit tests `test_download_tool_prevents_zip_slip` and `test_download_tool_extracts_safe_archive` in `tests/test_tool_manager.py`. All 60 Pytest tests passing (100% green).
- **Discoverability, README & SEO Verification (2026-07-29)**:
  - Updated `llms.txt` Last-checked timestamp to `2026-07-29`.
  - Verified repository presentation, bilingual documentation (`README.md` / `README-DE.md`), screenshots (`README/screenshots/main.png`), and Pytest test suite (58/58 passed).
- **Discoverability, SEO & Visual Architecture Maintenance (2026-07-27)**:
  - Added Mermaid System Architecture & Data Flow Diagram to `README.md` and `README-DE.md`.
  - Updated `llms.txt` header date to `2026-07-27` with 58/58 Pytest verification status notes.
  - Formulated non-automated marketing and visibility recommendations in `MARKETING-LOG.txt`.
- **Technical Hygiene & Documentation Maintenance (2026-07-25)**:
  - Added PEP 621 `pyproject.toml` with package metadata and Pytest configuration (`pythonpath = "."`).
  - Updated `llms.txt` header date to `2026-07-25` and aligned privacy/local-first architecture descriptions.
  - Enhanced `README.md` and `README-DE.md` with Shields.io status badges and AI/LLM integration callout (`> [!NOTE]`).
  - Verified local verification suite (58/58 Pytest tests passed).

### Fixed

- `installer._DownloadThread.run()`: Unexpected exceptions from a download
  backend are now converted into a completion error and still emit
  `finished_signal`. This prevents the setup wizard from remaining locked in
  an active-download state; a regression test covers the worker failure path.
- `tool_manager.download_tool()` & `apply_scan_results()`:
  - Skript-Erkennung bei Release-Downloads unterstützt nun flache Archive (direkt in `extract_root`) sowie verschachtelte Unterverzeichnisse (z. B. `repo-tag/src/`), wodurch Fehlermeldungen `"Could not find main script in downloaded archive"` behoben werden.
  - Release-Tag-Namen mit Schrägstrichen (z. B. `release/v1.0.0`) oder Sonderzeichen werden für den ZIP-Dateinamen bereinigt (`safe_tag`), um `FileNotFoundError` beim Download zu verhindern.
  - `apply_scan_results()` heilt nun auch aktivierte Tools mit verwaistem/ungültigem Pfad (`is_path_valid == False`) automatisch bei einem erneuten Scan.
  - Vier neue Regressionstests in `tests/test_tool_manager.py` hinzugefügt.
- `tool_manager.download_tool()`: Ein durch eine Datei blockiertes Zielverzeichnis
  wird jetzt als Rückgabefehler behandelt. Zuvor propagierte `mkdir()` den Fehler
  aus dem Download-Thread, sodass der Setup-Assistent kein Abschluss-Signal erhielt
  und gesperrt blieb. Ein Regressionstest deckt den Zielkonflikt ab.
- Streunende Bugsweep-Backup-Ordner (`MailProcessor_BUGSWEEP_*_20260621.bak/`),
  verwaiste Scaffold-Icons ohne Codebezug (`assets/android-icon-*`,
  `assets/splash-icon.png`, doppelte `web_companion/apple-touch-icon*.png` und
  `web_companion/favicon.png` außerhalb von `public/`) sowie vier
  `*_BUGSWEEP_*.bak`-Dateien in `web_companion/` nach `_archive/` verschoben
  (neu gitignored). Keine dieser Dateien wurde von Code, Tests oder Doku
  referenziert.
- README/README-DE: veraltete Testzahl (53) auf die tatsächliche lokale
  Pytest-Anzahl (58) korrigiert.
- `update_files.py`: Der historische harte Benutzerpfad ist durch den aufgelösten
  Skript-Projektordner ersetzt. Der Standardlauf ist ein Dry-Run für genau vier
  dokumentierte Dateien; ein optionaler Zielpfad muss absolut sein und exakt
  zum Projektordner auflösen, bevor `--apply` schreiben darf.
- `installer.PathsPage`: Manuelle Pfadfelder und `Durchsuchen …`-Buttons im
  Einrichtungs-Wizard exponieren jetzt pro Tool sprechende Accessible Names,
  Descriptions und Tooltips statt sich fast nur auf Gruppenüberschrift und
  Position zu verlassen.
- `tool_manager._iter_scan_candidates()`: `iterdir()` auf dem Download-Ordner und auf
  `extracted/`-Unterordnern wird jetzt in `try/except (PermissionError, OSError)` gefangen.
  Bislang konnte ein gesperrter OneDrive-Pfad den gesamten Tool-Scan zum Absturz bringen.
- `tool_manager.ToolManager.launch()`: Sub-Skripte erhalten jetzt explizit
  `PYTHONIOENCODING=utf-8` in ihrer Prozess-Umgebung. Verhindert cp1252-Encoding-Fehler
  bei nicht-ASCII-Ausgaben auf Windows-Systemen ohne englische Systemsprache.
- `tool_manager.download_tool()`: redundantes lokales `import shutil` entfernt
  (bereits auf Modulebene importiert).
- 2 neue Regressionstests in `tests/test_tool_manager.py`:
  `test_scan_handles_permission_error_in_download_dir` und
  `test_launch_sets_pythonioencoding_in_subprocess_env`;
  Testsuite gesamt: 50 Pytest-Tests (alle grün).
- Neuer Installer-Regressionscheck deckt den zugänglichen Kontext der manuellen
  Pfadsteuerung im Wizard ab.

### Security

- Raised the MailProcessor companion Vite dev-server dependency from `^6.0.3` to `^6.4.3` to pick up the Windows dev-server path and editor middleware security fixes.

### Documentation

- Added `MACOS_LINUX_SOURCE_SMOKE.md` plus an executable source-platform smoke
  for config fallback, suite scanning and manual tool-path registration.
- Standardized `llms.txt`: `## Last-checked:` header at line 1, `## Search Phrases` as fenced code block.
- Updated README test count to 53 Pytest tests.
- Added `web_companion/icons/` to `.gitignore` (PWA source icon copies; tracked copies live in `web_companion/public/`).

### Added
- PWA installability for `web_companion/`: `manifest.webmanifest` with `id`, `scope`, brand `theme_color` `#1E78C8`, 192 and 512 icon entries; pre-build `sw.js` shell with offline fallback; `offline.html` German offline page; 15 Node.js PWA tests in `tests/pwa.test.mjs`; test script `npm test` added to `package.json`.
- Read-only Desktop-Snapshot export `mailprocessor-suite-v1.json` with redacted path hints for the companion workflow.
- Tray action to export the current MailProcessor workspace snapshot directly as JSON.
- Companion-Importansicht für echte `mailprocessor-suite-v1.json`-Snapshots mit lokaler read-only Referenzansicht, Statuskarten, Tool-Aktionshinweisen und Validierung gegen absolute Privatpfade.
- GitHub Actions test workflow for Python 3.10, 3.11, and 3.12.
- `llms.txt` with machine-readable project context for the doc-bricks mail suite.

### Changed
- `web_companion` ist nicht mehr nur Scaffold: Snapshot-Import per Datei oder Paste, lokale `localStorage`-Referenz und kompakte Statusoberfläche für die drei Universal-Mail-Tools.
- Node-Testlauf für `web_companion` deckt jetzt auch den Snapshot-Importvertrag ab.
- Fallback für `LOCALAPPDATA` gehärtet: Leere oder relative Werte schreiben Konfiguration und GitHub-Tool-Downloads nicht mehr relativ zum Arbeitsordner, sondern sauber unter `Path.home()/MailProcessor`; neue Regressionstests decken beide Fehlkonfigurationen ab.
- MailProcessor nutzt jetzt ein verifiziertes eigenes Tray-/Build-Icon statt still auf das generische Fallback zu rutschen; neue Regressionstests sichern Dateiladung, ICO-Größen und Gleichstand von `resources/icon.ico` und `MailProcessor.ico`.
- Load tray icon from `resources/icon.ico` with a fallback to the existing generated envelope icon.
- Regenerate `resources/icon.ico` in 16x16, 32x32, and 256x256 sizes via Pillow.
- Validate and repair Windows autostart registry entry during startup so it points to the current executable.
- Use a real Python interpreter when launching tools from a frozen MailProcessor build.
- Preserve installer wizard selections across page rebuilds and keep the wizard blocked while GitHub downloads are still running.
- Align companion documentation on the final snapshot name `mailprocessor-suite-v1.json`.
- Document the local 32-test verification command in both READMEs.
- Rescan logic now rediscovers GitHub-installed tools from the extracted installer layout under `%LOCALAPPDATA%\\MailProcessor\\tools\\<tool_id>\\extracted\\...`.

## [0.1.0] - 2026-05-02

### Added
- System tray launcher with right-click context menu to start any registered Mail Tool
- First-run installer wizard with language selection (DE/EN) and automatic tool scan
- Manual path configuration for tools not auto-detected
- Settings dialog with tool management (add, remove, change path) and autostart option
- GitHub installer: download tools directly from GitHub releases (with progress display)
- Version display in tray menu (reads from each tool's CHANGELOG.md)
- Autostart support via Windows Registry (HKCU\...\Run)
- DE/EN localization via `i18n.py`
- Supports: Universal Mail Cleaner, Universal Docs Grabber, Universal Invoice Mail

---

*Alle Versionen | All versions: see this file*
