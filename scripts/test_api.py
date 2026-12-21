"""Phase 0 - standalone API test script (Persian + English audio).

Sends a 16 kHz mono 16-bit WAV to the configured transcription endpoint and
prints the returned text. Audio is produced in one of three ways:

  1. --file path.wav   use one or more WAV files (best for known Persian audio)
  2. edge-tts + ffmpeg synthesize fa-IR and en-US speech automatically (if installed)
  3. otherwise         record two short clips from the default microphone

Usage examples:
  python test_api.py
  python test_api.py --file fa_sample.wav en_sample.wav
  python test_api.py --provider my-provider --model whisper-1
  python test_api.py --endpoint https://.../v1/audio/transcriptions --key sk-... --record fa
"""
from __future__ import annotations

import argparse
import asyncio
import io
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from goftarnegar import config
from goftarnegar.providers.base import ProviderError
from goftarnegar.providers.openai_compat import OpenAICompatProvider
from goftarnegar.providers.registry import get_active, get_api_key

Clip = Tuple[str, bytes, str]  # (label, wav_bytes, language)


def _fix_console() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass


def _read_wav(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def _wav_info(wav: bytes) -> str:
    try:
        with wave.open(io.BytesIO(wav), "rb") as wf:
            seconds = wf.getnframes() / float(wf.getframerate() or 1)
            return "{} Hz, {} ch, {:.2f}s".format(wf.getframerate(), wf.getnchannels(), seconds)
    except Exception:
        return "unknown"


# ---------------------------------------------------------------- synthesis
def _find_ffmpeg() -> Optional[str]:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _to_wav16(mp3_path: str, wav_path: str, ffmpeg: str) -> None:
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", mp3_path, "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", wav_path],
        check=True,
    )


async def _edge_save(text: str, voice: str, out_path: str) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice).save(out_path)


def _synthesize() -> Optional[List[Clip]]:
    """Return fa+en clips via edge-tts, or None if unavailable."""
    try:
        import edge_tts  # noqa: F401
    except Exception:
        return None
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        print("edge-tts found but ffmpeg missing; skipping synthesis.")
        return None

    spec = [
        ("Persian", "fa-IR-FaridNeural", "سلام، این یک آزمایش تبدیل گفتار به متن است.", "fa"),
        ("English", "en-US-AriaNeural", "Hello, this is a speech to text test.", "en"),
    ]
    clips: List[Clip] = []
    tmpdir = tempfile.mkdtemp(prefix="goftar_tts_")
    for label, voice, text, lang in spec:
        mp3 = os.path.join(tmpdir, label + ".mp3")
        wav = os.path.join(tmpdir, label + ".wav")
        try:
            asyncio.run(_edge_save(text, voice, mp3))
            _to_wav16(mp3, wav, ffmpeg)
            clips.append((label, _read_wav(wav), lang))
            print("synthesized {} clip ({})".format(label, _wav_info(_read_wav(wav))))
        except Exception as exc:
            print("synthesis failed for {}: {}".format(label, exc))
    return clips or None


# ------------------------------------------------------------------ recording
def _record_clip(label: str, language: str) -> Clip:
    from goftarnegar.core import recorder

    print("\n[{}] Press Enter to start, speak, then press Enter to stop.".format(label))
    input()
    levels: List[float] = []

    def on_level(level: float) -> None:
        levels.append(level)

    rec = recorder.Recorder(on_level=on_level)
    rec.start(max_seconds=30)
    try:
        input()
    finally:
        wav, _pcm, duration = rec.stop()
    print("recorded {:.2f}s ({})".format(duration, _wav_info(wav)))
    return label, wav, language


# --------------------------------------------------------------------- send
def _send(provider, model: str, label: str, wav: bytes, language: str) -> bool:
    print("\n--- {} ---".format(label), flush=True)
    print("model={} language={} audio={}".format(model, language or "-", _wav_info(wav)))
    try:
        text = provider.transcribe(wav, model, language, timeout=30)
        print("TEXT: {!r}".format(text))
        return True
    except ProviderError as err:
        print("ERROR: kind={} status={} msg={}".format(err.kind, err.status, err.message))
    except Exception as exc:
        print("ERROR: {}".format(exc))
    return False


def main() -> int:
    _fix_console()
    parser = argparse.ArgumentParser(description="Phase 0 API test (Persian + English)")
    parser.add_argument("--file", nargs="*", default=[], help="WAV file(s) to send")
    parser.add_argument("--provider", help="provider id from providers.json")
    parser.add_argument("--model", help="model id override")
    parser.add_argument("--endpoint", help="ad-hoc OpenAI-compatible endpoint URL")
    parser.add_argument("--key", help="API key override (else Credential Manager)")
    parser.add_argument("--language", default=None, help="language for --file clips (default from settings)")
    parser.add_argument("--record", choices=["fa", "en", "both"], help="record clips from the microphone")
    args = parser.parse_args()

    settings = config.load_settings()
    providers_doc = config.load_providers()

    language_default = args.language or settings.get("language", "fa")

    # Resolve provider adapter
    if args.endpoint:
        cfg = {"id": "adhoc", "name": "Ad-hoc", "type": "openai_compat", "base_url": "", "url": args.endpoint}
        key = args.key or get_api_key("adhoc") or ""
        if args.endpoint.rstrip("/").endswith("/audio/transcriptions"):
            # Allow passing the full endpoint; adapter appends the path, so strip it.
            cfg["base_url"] = args.endpoint.rstrip("/")[: -len("/audio/transcriptions")]
        else:
            cfg["base_url"] = args.endpoint.rstrip("/")
        provider = OpenAICompatProvider(cfg, key)
        model = args.model or settings.get("active_model", "")
        print("Using ad-hoc endpoint: {}".format(args.endpoint))
    else:
        if args.provider:
            settings = dict(settings)
            settings["active_provider"] = args.provider
        provider, model_cfg = get_active(settings, providers_doc)
        if provider is None or model_cfg is None:
            print("No provider/model configured. Edit providers.json or use --endpoint.", file=sys.stderr)
            return 2
        model = args.model or str(model_cfg.get("id", ""))
        print("Using provider={} model={}".format(provider.name, model))

    if not provider.api_key and not args.endpoint:
        print("WARNING: no API key found. Set it in Settings or pass --key.", file=sys.stderr)

    # Collect clips
    clips: List[Clip] = []
    if args.file:
        for path in args.file:
            clips.append((os.path.basename(path), _read_wav(path), language_default))
    elif args.record:
        if args.record in ("fa", "both"):
            clips.append(_record_clip("Persian", "fa"))
        if args.record in ("en", "both"):
            clips.append(_record_clip("English", "en"))
    else:
        clips = _synthesize() or []
        if not clips:
            print("\nNo TTS available. Falling back to microphone recording.")
            clips.append(_record_clip("Persian", "fa"))
            clips.append(_record_clip("English", "en"))

    if not clips:
        print("No audio to send.", file=sys.stderr)
        return 2

    ok = 0
    for label, wav, lang in clips:
        if _send(provider, model, label, wav, lang):
            ok += 1

    print("\n{} / {} clips transcribed successfully.".format(ok, len(clips)))
    return 0 if ok == len(clips) else 1


if __name__ == "__main__":
    raise SystemExit(main())
