# Changelog

All notable changes to GoftarNegar are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/).

## [1.2.0] - 2026-12-21

### Added
- In-app updater: “Check for updates” card in Help & about and a tray menu
  item. Checks GitHub Releases (`config.UPDATE_REPO` or the
  `GOFTARNEGAR_UPDATE_REPO` environment variable), downloads
  `GoftarNegar-Setup.exe` with progress, installs it silently after the app
  exits and relaunches the installed app. Source runs open the releases page.
- History: copy the preview text (button or right-click context menu) in
  addition to copying the full transcript.
- GitHub Actions workflow now builds the installer and portable ZIP and
  publishes both to the GitHub Release for `v*` tags.

### Changed
- Floating recording pill waveform is now a single simple ECG-style line
  (flat baseline with upward spikes) instead of a filled symmetric band.
- Version bumped to 1.2.0.
- Project restructured into the `goftarnegar` package (`core/`, `ui/`,
  `providers/`) with `packaging/`, `scripts/`, CI tests and GitHub community
  files; in-app updater now points to `aminamiri144/GoftarNegar` by default.

## [1.1.0] - 2026-12-21

### Changed
- Complete UI/UX redesign: settings window now has four simple sections
  (Recording, Provider & model, History, Help & about) with a cleaner calm
  light theme, refreshed controls and RTL layout.
- Help & training in every section: always-visible help summary, expandable
  step-by-step guide, field hints, and a full help hub in Help & about.
- Provider, model and active-selection management merged into one page;
  provider save + key save combined; advanced HTTP fields folded into an
  expander; connection test result shown inline.
- Setup wizard rebuilt as a 4-step guided flow with progress, help on every
  step, back/next/skip, and a summary; it now upserts the provider instead of
  replacing existing providers.
- Floating bar rebuilt with rounded pill styling, clearer state feedback and
  safe fallback when transparency is unavailable; legacy helper methods removed.
- Tray menu adds “Help & guide…” opening the help page.
- History page now lists entries with a detail view and one-click copy.

### Removed / Renamed
- All legacy product naming removed from code, config paths, credential
  service, environment variable prefix, mutex, port file, autostart value,
  build spec (`GoftarNegar.spec`), installer, CI and docs.
- Old `ui.py` replaced by `floating_bar.py`, `settings_ui.py` and `provider_panel.py`.

## [1.0.0] - 2026-12-10

### Added
- Persian, right-to-left, minimal UI with a bundled Vazirmatn font.
- Third-party (SIL OFL) font registration at runtime; no system install required.
- First-run onboarding wizard (provider, model, API key, hotkey, mic check).
- Click-to-record hotkey picker plus presets.
- Settings window with sidebar navigation, Persian labels, and vertical scroll.
- Paste target setting: mouse pointer (default), recording-start window, or clipboard only.
- Durable pending queue for failed uploads (`%APPDATA%` pending folder).
- Manual and automatic retry with backoff; retry button on the floating pill and tray.
- Split connect/read timeouts; retries on connection errors as well.
- Tray menu in Persian with pending-audio actions.

### Changed
- The floating pill no longer shows the transcript; it shows only state, then a
  brief success/error hint.
- Successful transcription pastes at the mouse pointer by default and also copies
  to the clipboard.
- No default provider/endpoint is shipped; the wizard collects it.
- Packaging/branding renamed to GoftarNegar (`dist\GoftarNegar`).

### Fixed
- A failed recording could be silently overwritten by the next (successful) one,
  or lost on restart. Failed audio is now persisted and preserved.
- Short read timeout could fail long uploads; timeouts are now configurable.

### Docs / Release
- Persian README, English README, MIT license, CONTRIBUTING, SECURITY, docs.
- GitHub Actions workflow to build a Windows artifact.
