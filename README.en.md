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

### **Don't type. Just speak.**

**GoftarNegar** is a lightweight Windows 10/11 app that turns your speech into text in any window. Press a global hotkey, speak, and the transcript appears exactly where your mouse pointer is — and is copied to the clipboard at the same time. The interface is fully Persian and right-to-left with a bundled Vazirmatn font, and one rule applies everywhere: **a recording must never be lost.**

GoftarNegar is built for people who would rather speak naturally than type long Persian text: writing emails and messages, taking notes, filling forms, replying in chats, or anything where the keyboard slows them down.

> Persian documentation: [README.md](README.md)

## Why GoftarNegar?

- **Freedom to choose your AI:** GoftarNegar is not locked to any provider or model. You choose your own speech-to-text provider and model, and audio is sent only to that service.
- **No recording is ever lost:** if an upload fails or the connection drops, your audio is saved on disk and can be transcribed again — manually or automatically — without re-recording.
- **A truly native Persian experience:** right-to-left UI, bundled Vazirmatn font, friendly messages, and step-by-step help in every section.
- **Lightweight and unobtrusive:** lives in the system tray, shows a minimal floating pill, and stays ad-free.

## Before you start: connect your own AI provider

> **Most important note:** GoftarNegar does not include a speech-to-text model by itself. **You must connect your own AI provider and attach and activate a speech-to-text model before transcription can work.** Until that step is done, no transcription happens.

No endpoint or API key is bundled with the app. This is a deliberate choice: cost, quality, and privacy of your data stay fully under your control.

### Recommended: Microsoft MAI Transcribe 2.5

For Persian, we recommend **Microsoft MAI Transcribe 2.5** (model id `microsoft/mai-transcribe-2.5`) — the model active in our own setup. In our experience it offers the best balance of **cost, speed, accuracy, and Persian transcription quality**, and it is our first recommendation.

### Which provider should I use?

| Role | Recommendation |
| --- | --- |
| Speech-to-text model | **Microsoft MAI Transcribe 2.5** (`microsoft/mai-transcribe-2.5`) |
| Suggested providers for users in Iran | Iranian providers such as **Aval AI (اول AI)** and **Hormouz (هرمز)** |
| Other options | Any OpenAI-compatible provider or any custom HTTP endpoint |

- **Iranian providers:** if you are in Iran and want an accessible, simple option, providers such as **Aval AI** and **Hormouz** are our suggestions.
- **Any other provider:** if you already have access to OpenAI or another service, connect that instead. GoftarNegar supports both OpenAI-compatible providers and custom HTTP endpoints (with advanced settings for headers, file field name, JSON text path, and extra fields).

### How to connect a provider and model

1. Open the app and go to **Provider & model** (the first-run wizard also walks you through this).
2. Add a provider: choose its type (OpenAI-compatible or custom HTTP), enter its name and URL.
3. Enter your API key; it is stored in **Windows Credential Manager** and never written to JSON files.
4. Add a speech-to-text model — for example `microsoft/mai-transcribe-2.5` — and select it as the active model.
5. Use **Test connection** to verify the provider, key, and model.

## Screenshots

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

- **Global-hotkey recording:** start or stop from any app; toggle mode or push-to-talk.
- **Paste anywhere:** the transcript is typed at the mouse pointer and copied to the clipboard (or choose clipboard-only / the recording-start window).
- **Any provider and model:** OpenAI-compatible or custom HTTP; manage multiple providers and models and pick the active one.
- **Upload-failure protection:** failed audio is saved to a durable queue on disk and can be retried manually or automatically without re-recording.
- **Persian, right-to-left, help-rich UI:** four simple sections — Recording, Provider & model, History, Help & about — each with an always-visible help summary, an expandable step-by-step guide, and field hints.
- **4-step setup wizard:** provider → recording hotkey → microphone test → done, with help on every step and a skip option.
- **Minimal floating pill:** shows audio as **one simple ECG-style line** (state only, never the transcript text).
- **History:** recent transcripts, full-text view, copy full text or copy each preview again.
- **In-app updates:** checks GitHub Releases, downloads the installer with progress, installs it silently and relaunches the app.
- **Everyday details:** start with Windows, microphone picker, notification sounds, English UI, bundled Vazirmatn font (no font installation needed).
- **Lightweight and ad-free:** small installer and a portable build.

## Install

**Option 1 — Installer (recommended):**

1. Download `GoftarNegar-Setup.exe` from [Releases](../../releases/latest).
2. Run it and follow the steps (per-user install, no admin required).
3. The app starts in the system tray and the setup wizard opens.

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

1. **Provider:** enter the Base URL of your provider (for example Aval AI or Hormouz), the model id (for example `microsoft/mai-transcribe-2.5`), and your API key.
2. **Recording hotkey:** press the desired combination with “Record shortcut” or pick a preset.
3. **Microphone test:** record a 3-second test and check the input level.
4. **Done:** review the summary and click “Finish and start”.

> Reminder: transcription will not work until a provider and an active model are selected. You can change this anytime in Provider & model.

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
- Audio is sent only to the provider you configure; there is no proxy server or analytics.
- Data is stored under `%APPDATA%\GoftarNegar`.
- Failed recordings are kept at most 72 hours, then pruned automatically.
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

- **No transcription or provider error:** make sure a provider and active model are selected in Provider & model and confirm the URL and key with “Test connection”.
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
