"""Microphone capture to in-memory 16 kHz mono 16-bit WAV.

The input stream is opened only while recording and closed on stop. The audio
is held in a list of byte chunks and never written to disk.
"""
from __future__ import annotations

import array
import io
import threading
import time
import wave
from typing import Callable, List, Optional, Tuple

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2  # bytes
BLOCK_MS = 100
BLOCKSIZE = SAMPLE_RATE * BLOCK_MS // 1000


class Recorder:
    def __init__(
        self,
        on_level: Optional[Callable[[float], None]] = None,
        on_auto_stop: Optional[Callable[[], None]] = None,
        on_wave: Optional[Callable[[List[float]], None]] = None,
    ):
        self._on_level = on_level
        self._on_wave = on_wave
        self._on_auto_stop = on_auto_stop
        self._stream = None
        self._frames: List[bytes] = []
        self._lock = threading.Lock()
        self._recording = False
        self._t0 = 0.0
        self._max_seconds = 120.0
        self._limit_signalled = False
        self._chunk_sink: Optional[Callable[[bytes], None]] = None

    # ------------------------------------------------------------- lifecycle
    def set_chunk_sink(self, sink: Optional[Callable[[bytes], None]]) -> None:
        self._chunk_sink = sink

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self, device: Optional[int] = None, max_seconds: float = 120.0) -> None:
        import sounddevice as sd

        with self._lock:
            self._frames = []
            self._limit_signalled = False
        self._max_seconds = max(1.0, float(max_seconds))

        def callback(indata, frames, time_info, status):  # audio thread
            if not self._recording:
                return
            data = bytes(indata)
            with self._lock:
                if self._limit_signalled:
                    return
                self._frames.append(data)
                elapsed = time.monotonic() - self._t0
                if elapsed >= self._max_seconds:
                    self._limit_signalled = True
                    auto = True
                else:
                    auto = False

            if self._chunk_sink is not None:
                try:
                    self._chunk_sink(data)
                except Exception:
                    pass

            if self._on_wave is not None:
                try:
                    self._on_wave(_levels(data))
                except Exception:
                    pass

            if self._on_level is not None:
                try:
                    self._on_level(_level(data))
                except Exception:
                    pass

            if auto and self._on_auto_stop is not None:
                try:
                    self._on_auto_stop()
                except Exception:
                    pass

        self._t0 = time.monotonic()
        self._recording = True
        try:
            self._stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=BLOCKSIZE,
                device=device,
                callback=callback,
            )
            self._stream.start()
        except Exception:
            self._recording = False
            self._stream = None
            raise

    def stop(self) -> Tuple[bytes, bytes, float]:
        """Stop and return (wav_bytes, pcm_bytes, duration_seconds)."""
        duration = time.monotonic() - self._t0 if self._t0 else 0.0
        self._recording = False
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        with self._lock:
            pcm = b"".join(self._frames)
            self._frames = []
        return _build_wav(pcm), pcm, duration

    def cancel(self) -> None:
        self._recording = False
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        with self._lock:
            self._frames = []


def _level(data: bytes) -> float:
    """Peak level 0..1 for a PCM16 little-endian chunk."""
    if len(data) < 2:
        return 0.0
    samples = array.array("h")
    samples.frombytes(data[: len(data) - (len(data) % 2)])
    try:
        peak = max(max(samples), -min(samples))
    except ValueError:
        return 0.0
    return min(1.0, peak / 32768.0)


def _levels(data: bytes, count: int = 10) -> List[float]:
    """Split a PCM16 chunk into ``count`` amplitude values (0..1).

    Each value blends RMS (perceived loudness) with peak so both quiet speech
    and plosives move the visual waveform.  The UI applies its own exaggeration
    and smoothing on top.
    """
    count = max(1, int(count))
    empty = [0.0] * count
    if len(data) < 2:
        return empty
    samples = array.array("h")
    samples.frombytes(data[: len(data) - (len(data) % 2)])
    n = len(samples)
    if n <= 0:
        return empty
    seg = max(1, n // count)
    result: List[float] = []
    for i in range(count):
        start = i * seg
        if i == count - 1:
            chunk = samples[start:]
        else:
            chunk = samples[start : start + seg]
        m = len(chunk)
        if m <= 0:
            result.append(0.0)
            continue
        total = 0
        peak = 0
        for value in chunk:
            total += value * value
            if value > peak:
                peak = value
            elif -value > peak:
                peak = -value
        rms = (total / m) ** 0.5 / 32768.0
        peak /= 32768.0
        result.append(min(1.0, rms * 0.65 + peak * 0.35))
    return result


def _build_wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)
    return buf.getvalue()
