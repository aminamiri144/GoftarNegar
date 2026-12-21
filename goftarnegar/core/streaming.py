"""Phase 3: generic live-streaming session with safe fallback.

The exact wire protocol of the provider was not available, so this is a
best-effort generic adapter:

  * on open it sends a JSON start frame: {type, model, language, sample_rate,
    encoding="pcm16"}
  * then sends 16 kHz mono PCM16 audio chunks as binary frames
  * on stop it sends {"type": "end"}
  * incoming JSON may expose text via text/transcript/delta/partial/content and
    signal a final segment via final/is_final or type=final/done/end.

Any connection or protocol error sets ``failed``; the caller keeps buffering
audio and falls back to the normal after_stop upload automatically.
"""
from __future__ import annotations

import json
import queue
import threading
from typing import Callable, List, Optional

_STOP = object()


class StreamingSession:
    def __init__(
        self,
        url: str,
        api_key: Optional[str],
        model: str,
        language: str,
        on_partial: Optional[Callable[[str], None]] = None,
        on_final: Optional[Callable[[str], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        sample_rate: int = 16000,
    ):
        self.url = url
        self.api_key = api_key
        self.model = model
        self.language = language
        self.sample_rate = sample_rate
        self._on_partial = on_partial
        self._on_final = on_final
        self._on_error = on_error

        self.failed = False
        self._closing = False
        self._partial = ""
        self._finals: List[str] = []
        self._send_q: "queue.Queue" = queue.Queue(maxsize=300)
        self._ws = None
        self._thread: Optional[threading.Thread] = None
        self._finished = threading.Event()
        self._lock = threading.Lock()

    # --------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="ws-stream", daemon=True)
        self._thread.start()

    def send_pcm(self, chunk: bytes) -> None:
        if self.failed or self._closing or not chunk:
            return
        try:
            self._send_q.put_nowait(chunk)
        except queue.Full:
            pass

    def stop(self) -> str:
        self._closing = True
        try:
            self._send_q.put_nowait(json.dumps({"type": "end"}).encode("utf-8"))
        except queue.Full:
            pass
        try:
            self._send_q.put_nowait(_STOP)
        except queue.Full:
            pass
        self._finished.wait(timeout=1.5)
        ws = self._ws
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        return self.text()

    def text(self) -> str:
        with self._lock:
            if self._finals:
                return "".join(self._finals).strip()
            return self._partial.strip()

    def finals_text(self) -> str:
        with self._lock:
            return "".join(self._finals).strip()

    # -------------------------------------------------------------- internals
    def _headers(self) -> List[str]:
        if self.api_key:
            return ["Authorization: Bearer " + self.api_key]
        return []

    def _run(self) -> None:
        try:
            import websocket

            self._ws = websocket.create_connection(self.url, header=self._headers(), timeout=10)
            if self._closing:
                try:
                    self._ws.close()
                except Exception:
                    pass
                return
            self._send_json(
                {
                    "type": "start",
                    "model": self.model,
                    "language": self.language,
                    "sample_rate": self.sample_rate,
                    "encoding": "pcm16",
                }
            )
            sender = threading.Thread(target=self._sender, name="ws-send", daemon=True)
            sender.start()

            while True:
                try:
                    msg = self._ws.recv()
                except Exception as exc:
                    if not self._closing:
                        self._fail(str(exc))
                    break
                if msg is None or msg == "" or msg == b"":
                    break
                self._handle(msg)
        except Exception as exc:
            self._fail(str(exc))
        finally:
            self._finished.set()

    def _sender(self) -> None:
        while True:
            item = self._send_q.get()
            if item is _STOP:
                return
            if self.failed:
                continue
            try:
                self._ws.send(item)
            except Exception as exc:
                self._fail(str(exc))
                return

    def _send_json(self, payload: dict) -> None:
        self._ws.send(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def _fail(self, message: str) -> None:
        if self.failed:
            return
        self.failed = True
        if self._on_error is not None:
            try:
                self._on_error(message)
            except Exception:
                pass

    def _handle(self, raw) -> None:
        try:
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "ignore")
            payload = json.loads(raw)
        except (ValueError, TypeError):
            self._emit(raw if isinstance(raw, str) else "", False)
            return
        if not isinstance(payload, dict):
            return

        text = None
        for key in ("text", "transcript", "delta", "partial", "content"):
            value = payload.get(key)
            if isinstance(value, str):
                text = value
                break
        if text is None:
            return

        type_name = str(payload.get("type", "")).lower()
        is_final = bool(
            payload.get("final")
            or payload.get("is_final")
            or type_name in ("final", "done", "end", "segment.final")
        )
        self._emit(text, is_final)

    def _emit(self, text: str, is_final: bool) -> None:
        if not text:
            return
        if is_final:
            with self._lock:
                self._finals.append(text)
                self._partial = ""
            if self._on_final is not None:
                try:
                    self._on_final(text)
                except Exception:
                    pass
        else:
            with self._lock:
                self._partial = text
            if self._on_partial is not None:
                try:
                    self._on_partial(text)
                except Exception:
                    pass
