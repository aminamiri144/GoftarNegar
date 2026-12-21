<div align="center">
  <img src="assets/branding/banner.svg" alt="GoftarNegar" width="860">
</div>

<p align="center" dir="ltr">
  <a href="https://github.com/aminamiri144/GoftarNegar/actions/workflows/ci.yml"><img src="https://github.com/aminamiri144/GoftarNegar/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/aminamiri144/GoftarNegar/releases"><img src="https://img.shields.io/github/v/release/aminamiri144/GoftarNegar?include_prereleases&label=release&color=3F5BD9" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3F5BD9.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-3F5BD9.svg" alt="Platform: Windows 10/11">
  <img src="https://img.shields.io/badge/python-3.9%2B-3F5BD9.svg" alt="Python 3.9+">
</p>

<p align="center">
  <a href="README.md">فارسی</a> · <b>English</b>
</p>

# GoftarNegar (گفتارنگار)

**Lightweight, simple speech-to-text for Windows 10/11 — built for Persian.**

GoftarNegar is a small tray app. Press a global hotkey, speak, and the transcript is pasted at your mouse pointer and copied to the clipboard. The interface is fully Persian and right-to-left with a bundled Vazirmatn font, and one hard rule applies everywhere: **a recording must never be lost.**

> Persian documentation: [README.md](README.md)

![Recording settings](docs/screenshots/settings-record.png)

<p align="center">
  <img src="docs/screenshots/settings-provider.png" alt="Provider & model settings" width="340">
  &nbsp;
  <img src="docs/screenshots/settings-help.png" alt="Help & about settings" width="340">
</p>

<p align="center">
  <img src="docs/screenshots/wizard.png" alt="Setup wizard" width="360">
  &nbsp;
  <img src="docs/screenshots/floating-bar.png" alt="Floating recording bar" width="260">
</p>

## Features

- **Simple, help-rich UI:** four sections — Recording, Provider & model, History, Help & about — each with an always-visible help summary, an expandable step-by-step guide, and field hints.
- **4-step setup wizard:** provider → recording hotkey → microphone test → done, with help on every step and a skip option.
- Global-hotkey recording in two modes: toggle or push-to-talk.
- Any OpenAI-compatible transcription provider or custom HTTP endpoint.
- Automatic paste at the mouse pointer plus clipboard copy (configurable target).
- **Upload-failure protection:** failed audio is saved to a durable on-disk queue and can be retried — manually or automatically — without re-recording.
- Fully Persian, right-to-left UI with a bundled Vazirmatn font (no font installation needed); English UI available too.
- Minimal floating pill showing audio as **one simple ECG-style line** (state only, never the transcript text).
- **In-app updates:** checks GitHub Releases, downloads the installer with progress, installs it silently and relaunches the app.
- Start with Windows, transcription history with copy-again actions, microphone picker, notification sounds.
- Lightweight and ad-free; small installer and a portable build.

## Install

**Option 1 — Installer (recommended):**

1. Download `GoftarNegar-Setup.exe` from [Releases](../../releases/latest).
2. Run it and follow the steps (per-user install, no admin required).
3. The app starts in the system tray.

**Option 2 — Portable build:**

Download `GoftarNegar-Portable.zip` from Releases, extract it, and run `GoftarNegar.exe`.

**Option 3 — Run from source:**

```powershell
git clone https://github.com/aminamiri144/GoftarNegar.git
cd GoftarNegar
python -m pip install -r requirements.txt
python main.py
```

Requires Windows 10/11 and Python 3.9+. You can also run `python -m goftarnegar`.

> Every release includes `SHA256SUMS.txt` so you can verify the downloaded files.

## Quick start

On first launch the **setup wizard** opens:

1. **Provider:** enter the Base URL of an OpenAI-compatible provider, the model id, and an optional API key.
2. **Recording hotkey:** press the desired combination with “Record shortcut” or pick a preset.
3. **Microphone test:** record a 3-second test and check the input level.
4. **Done:** review the summary and click “Finish and start”.

> No provider or endpoint is bundled by default; you choose your own service and audio is sent only to that service.

## Hotkeys

| Action | Default |
| --- | --- |
| Start/stop recording | `Ctrl + Alt + Space` |
| Open settings | `Ctrl + Alt + S` |

Hotkeys can be changed in the Recording section.

## Settings (4 simple sections)

- **Recording:** hotkeys, recording mode, microphone, speech/app language, max duration, paste target, start with Windows, and failure protection (advanced retries/timeout folded away).
- **Provider & model:** active selection, provider management (OpenAI-compatible or custom HTTP with advanced options), combined save/key/test, and per-provider models.
- **History:** recent transcripts, full-text view, copy full text, and a button/right-click menu to copy each preview.
- **Help & about:** quick start, recording/provider guides, upload-failure behavior, privacy, troubleshooting, reopen wizard, clear pending audio, and app update.

## What happens if an upload fails?

This is GoftarNegar's most important reliability guarantee:

- The recording is kept in memory and persisted to a durable queue on disk.
- A new recording or restarting the app does not lose it.
- A “Retry” button appears on the floating bar and in the tray menu.
- **Automatic retry** with backoff runs for network errors when enabled.
- The audio file is removed automatically after a successful transcription.

## In-app updates

In **Help & about → App update** (or tray menu → “Check for updates…”):

1. “Check for updates” reads the latest GitHub Release and shows the new version and notes.
2. “Download and install update” downloads `GoftarNegar-Setup.exe` with progress, closes the app, installs silently, and relaunches GoftarNegar.
3. Source runs open the releases page instead of self-installing.

The repository defaults to `aminamiri144/GoftarNegar`. Override it with the `GOFTARNEGAR_UPDATE_REPO` environment variable or `UPDATE_REPO` in `goftarnegar/config.py`. The `build-windows` workflow builds the installer, portable ZIP, and `SHA256SUMS.txt` for `v*` tags and publishes them to the GitHub Release.

## Data & privacy

- API keys live in Windows Credential Manager, never in JSON.
- Data is stored under `%APPDATA%\GoftarNegar`.
- Failed recordings are kept at most 72 hours, then pruned automatically.
- Nothing is sent anywhere except the provider you configure.
- Please report security issues privately via [Security Advisories](../../security/advisories/new); see [SECURITY.md](SECURITY.md).

## Project structure

```text
GoftarNegar/
├── .github/                     workflows (CI + release), issue/PR templates, dependabot
├── assets/                      branding, Vazirmatn fonts + OFL license, app icon
├── docs/                        ARCHITECTURE.md, PRD.md, screenshots
├── goftarnegar/                 application package
│   ├── main.py                  event orchestrator and app lifecycle
│   ├── config.py                settings, history and UPDATE_REPO
│   ├── i18n.py                  Persian / English translations
│   ├── core/                    recorder, transcriber, pending queue, output,
│   │                            streaming, hotkey listener, updater
│   ├── providers/               OpenAI-compatible and custom HTTP adapters
│   └── ui/                      Tkinter UI: floating bar, settings, provider
│                                panel, wizard, theme, fonts, hotkey widget, tray
├── packaging/                   PyInstaller spec + Inno Setup script
├── scripts/                     screenshot generator and manual API test
├── tests/                       unittest suite
├── main.py                      source entry point (python main.py)
├── requirements.txt
├── README.md                    Persian guide
├── README.en.md                 English guide (this file)
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── CODE_OF_CONDUCT.md
└── LICENSE
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (Persian) for the full module and data-flow overview.

## Build from source

```powershell
python -m pip install -r requirements.txt
python -m pip install pyinstaller
pyinstaller packaging\GoftarNegar.spec --noconfirm
```

Output: `dist\GoftarNegar\GoftarNegar.exe`.

Install `packaging\installer.iss` with Inno Setup 6:

```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" packaging\installer.iss
```

Output: `Output\GoftarNegar-Setup.exe`. Zip `dist\GoftarNegar` for the portable build.

## Tests

```powershell
python -m unittest discover -s tests -v
python scripts\test_api.py --file sample-fa.wav
```

The automated suite covers translation parity, naming guards, UI smoke tests and the updater. Regenerate documentation screenshots with `python scripts\capture_screenshots.py`.

## Troubleshooting

- **Text is not pasted:** the target window may be running elevated (Administrator); run both at the same privilege level. The text is on the clipboard for `Ctrl+V`.
- **Microphone does not open:** check the input device in Recording and allow microphone access in Windows.
- **API key error (401):** update the key in Provider & model.
- **Network/server error:** audio is kept; use “Retry” or wait for the connection to return.
- **Persian font looks wrong:** Vazirmatn ships with the app; reinstall if needed.
- **Update fails:** check your connection to GitHub or download the latest release manually.

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first. Use the issue templates for bugs and feature requests, and report security issues privately via [Security Advisories](../../security/advisories/new).

## License

MIT — see [LICENSE](LICENSE). The bundled **Vazirmatn** font is licensed under the SIL Open Font License (see `assets/fonts/OFL.txt`).
