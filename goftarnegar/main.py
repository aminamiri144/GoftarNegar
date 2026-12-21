"""GoftarNegar — entry point and orchestrator.

Threads:
  * tkinter main loop (this thread) processes UI + app events via a Queue
  * pynput hotkey listener
  * pystray tray icon
  * audio callback (sounddevice)
  * one worker thread per transcription (includes live-stream finalisation)
  * a tiny localhost socket server for single-instance "open settings"

Reliability: a failed upload is written to a durable pending queue so the same
audio can be retried (manually or automatically) without re-recording.
"""
from __future__ import annotations

import ctypes
import os
import queue
import socket
import threading
import time
import tkinter as tk
from datetime import datetime
from typing import Any, Dict, Optional

from goftarnegar import config
from goftarnegar import i18n
from goftarnegar.core import output
from goftarnegar.core import pending
from goftarnegar.core.recorder import Recorder
from goftarnegar.core.hotkey import HotkeyListener
from goftarnegar.core.transcriber import TranscribeError, Transcriber
from goftarnegar.ui.floating_bar import FloatingBar
from goftarnegar.ui.settings_ui import SettingsWindow
from goftarnegar.ui.wizard import WizardWindow

MUTEX_NAME = "Local\\GoftarNegar_SingleInstance_v1"
ERROR_ALREADY_EXISTS = 183
_AUTO_RETRY_KINDS = ("timeout", "connection", "server", "rate")


def _beep(freq: int, ms: int = 60) -> None:
    try:
        import winsound

        winsound.Beep(freq, ms)
    except Exception:
        pass


class App:
    def __init__(self) -> None:
        self.settings: Dict[str, Any] = config.load_settings()
        self.providers_doc: Dict[str, Any] = config.load_providers()
        i18n.set_language(self.settings.get("ui_language", "fa"))

        self.events: "queue.Queue" = queue.Queue()
        self.transcriber = Transcriber()

        self.root = tk.Tk()
        self.root.withdraw()
        self.bar = FloatingBar(self.root, on_retry=self.request_retry)

        from goftarnegar.ui.tray import Tray

        self.tray = Tray(self)

        self.recorder = Recorder(
            on_auto_stop=self._on_auto_stop, on_wave=self._on_wave
        )
        self._rec_hotkey: Optional[HotkeyListener] = None
        self._settings_hotkey: Optional[HotkeyListener] = None

        self._target_hwnd = 0
        self._stream = None
        self._stream_buf = []
        self._busy = False
        self._quitting = False
        self._settings_window: Optional[SettingsWindow] = None
        self._wizard_window: Optional[WizardWindow] = None
        self._hotkey_error_shown = False
        self._auto_retry_job = None
        self._auto_retry_attempts = 0

    # ---------------------------------------------------------------- startup
    def run(self) -> None:
        config.ensure_dir()
        if config.is_autostart_enabled() and not self.settings.get("start_with_windows"):
            self.settings["start_with_windows"] = True
            config.save_settings(self.settings)
        config.apply_autostart(bool(self.settings.get("start_with_windows")))
        threading.Thread(target=self._warmup_audio, name="audio-warmup", daemon=True).start()
        self._start_hotkeys()
        self.tray.start()
        self._start_socket_server()
        self.root.after(30, self._poll)
        # Existing users with providers should not be forced through onboarding.
        if not self.settings.get("onboarded") and self.providers_doc.get("providers"):
            self.settings["onboarded"] = True
            config.save_settings(self.settings)
        if not self._is_configured():
            self.root.after(500, self.open_wizard)
        else:
            self.bar.set_pending_count(pending.count())
        self.root.mainloop()

    def _is_configured(self) -> bool:
        if not self.settings.get("onboarded"):
            return False
        return bool(self.providers_doc.get("providers"))

    @staticmethod
    def _warmup_audio() -> None:
        try:
            import sounddevice  # noqa: F401
        except Exception:
            pass

    def _start_socket_server(self) -> None:
        def serve() -> None:
            try:
                srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind(("127.0.0.1", 0))
                srv.listen(5)
                port = srv.getsockname()[1]
                try:
                    config.PORT_FILE.write_text(str(port), encoding="utf-8")
                except OSError:
                    pass
                while True:
                    conn, _addr = srv.accept()
                    try:
                        data = conn.recv(256)
                        if b"open_settings" in data:
                            self.events.put(("open_settings", None))
                    except OSError:
                        pass
                    finally:
                        try:
                            conn.close()
                        except OSError:
                            pass
            except OSError:
                pass

        threading.Thread(target=serve, name="sock-server", daemon=True).start()

    # ---------------------------------------------------------------- hotkeys
    def _start_hotkeys(self) -> None:
        self._stop_hotkeys()

        rec = HotkeyListener(
            str(self.settings.get("hotkey", "ctrl+alt+space")),
            on_press=lambda: self.events.put(("hotkey_press", None)),
            on_release=lambda: self.events.put(("hotkey_release", None)),
            on_error=lambda msg: self.events.put(("hotkey_error", msg)),
        )
        rec.start()
        self._rec_hotkey = rec

        setting_combo = str(self.settings.get("settings_hotkey", "") or "").strip()
        if setting_combo:
            sh = HotkeyListener(
                setting_combo,
                on_press=lambda: self.events.put(("open_settings", None)),
                on_release=lambda: None,
            )
            sh.start()
            self._settings_hotkey = sh

    def _stop_hotkeys(self) -> None:
        for listener in (self._rec_hotkey, self._settings_hotkey):
            if listener is not None:
                listener.stop()
        self._rec_hotkey = None
        self._settings_hotkey = None

    # ------------------------------------------------------------ event loop
    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        if self._quitting:
            return
        try:
            if self.root.winfo_exists():
                self.root.after(30, self._poll)
        except Exception:
            pass

    def _handle(self, kind: str, payload: Any) -> None:
        if kind == "level":
            self.bar.update_level(payload)
        elif kind == "wave":
            self.bar.update_wave(payload)
        elif kind == "auto_stop":
            self.finalize_recording()
        elif kind == "hotkey_press":
            self._on_hotkey_press()
        elif kind == "hotkey_release":
            self._on_hotkey_release()
        elif kind == "hotkey_error":
            if not self._hotkey_error_shown:
                self._hotkey_error_shown = True
                self.bar.show_error(i18n.t("msg_hotkey_invalid", payload), show_retry=False)
        elif kind == "open_settings":
            self.open_settings(payload or "record")
        elif kind == "open_help":
            self.open_settings("help")
        elif kind == "open_update":
            self.open_settings("help")
            self.root.after(400, self._trigger_update_check)
        elif kind == "open_wizard":
            self.open_wizard()
        elif kind == "clear_pending":
            self._clear_pending()
        elif kind == "retry":
            self._do_retry()
        elif kind == "transcribe_done":
            self._on_transcribe_done(*payload)
        elif kind == "transcribe_error":
            self._on_transcribe_error(payload)
        elif kind == "stream_partial":
            if self.recorder.is_recording:
                self.bar.show_partial(payload)
        elif kind == "set_active_provider":
            self._set_active_provider(payload)
        elif kind == "set_active_model":
            self._set_active_model(payload)
        elif kind == "quit":
            self._shutdown()

    # -------------------------------------------------------------- recording
    def _on_level(self, level: float) -> None:
        self.events.put(("level", level))

    def _on_wave(self, levels) -> None:
        self.events.put(("wave", levels))

    def _on_auto_stop(self) -> None:
        self.events.put(("auto_stop", None))

    def _on_hotkey_press(self) -> None:
        if not self._is_configured():
            if self.settings.get("onboarded") and not self.providers_doc.get("providers"):
                self.open_settings("provider")
            else:
                self.open_wizard()
            return
        if self.settings.get("mode") == "toggle":
            if self.recorder.is_recording:
                self.finalize_recording()
            else:
                self.start_recording()
        else:  # push-to-talk
            if not self.recorder.is_recording:
                self.start_recording()

    def _on_hotkey_release(self) -> None:
        if self.settings.get("mode") == "ptt" and self.recorder.is_recording:
            self.finalize_recording()

    def start_recording(self) -> None:
        if self.recorder.is_recording or self._busy:
            return
        self._target_hwnd = output.get_foreground_window()
        device = self.settings.get("input_device")
        max_seconds = float(self.settings.get("max_record_seconds", 120) or 120)

        stream = None
        if str(self.settings.get("send_mode", "after_stop")) == "live":
            try:
                stream = self.transcriber.make_stream(self.settings, self.providers_doc)
            except Exception:
                stream = None
        if stream is not None:
            def on_partial(text: str, _stream=stream) -> None:
                finals = _stream.finals_text()
                combined = (finals + " " + text).strip() if finals else text
                self.events.put(("stream_partial", combined))

            stream._on_partial = on_partial
            stream._on_final = lambda _text: self.events.put(("stream_partial", stream.text()))
            stream._on_error = lambda msg: None  # silent: audio is still buffered
            stream.start()
            buf = []
            self._stream_buf = buf

            def sink(data: bytes, _stream=stream, _buf=buf) -> None:
                _buf.append(data)
                if sum(len(part) for part in _buf) >= 6400:  # ~200 ms
                    _stream.send_pcm(b"".join(_buf))
                    del _buf[:]

            self.recorder.set_chunk_sink(sink)
        else:
            self._stream_buf = []
            self.recorder.set_chunk_sink(None)
        self._stream = stream

        try:
            self.recorder.start(device=device, max_seconds=max_seconds)
        except Exception as exc:
            self.recorder.set_chunk_sink(None)
            if stream is not None:
                try:
                    stream.stop()
                except Exception:
                    pass
            self._stream = None
            self.bar.show_error(i18n.t("msg_mic_open_failed", exc), show_retry=False)
            _beep(220, 90)
            return

        self.bar.show_recording()
        if self.settings.get("sounds"):
            _beep(880, 50)

    def finalize_recording(self) -> None:
        if not self.recorder.is_recording:
            return
        stream = self._stream
        self._stream = None

        wav, _pcm, duration = self.recorder.stop()

        if stream is not None and self._stream_buf:
            try:
                stream.send_pcm(b"".join(self._stream_buf))
            except Exception:
                pass
        self._stream_buf = []
        self.recorder.set_chunk_sink(None)

        if self.settings.get("sounds"):
            _beep(520, 50)

        if duration < 0.5:
            if stream is not None:
                try:
                    stream.stop()
                except Exception:
                    pass
            self.bar.hide()
            return

        settings_snapshot = dict(self.settings)
        providers_snapshot = self.providers_doc
        self.bar.show_processing()
        self._busy = True
        threading.Thread(
            target=self._transcribe_job,
            args=(wav, duration, self._target_hwnd, settings_snapshot, providers_snapshot, stream, None),
            name="transcribe",
            daemon=True,
        ).start()

    def _transcribe_job(self, wav, duration, target_hwnd, settings, providers_doc, stream, pending_id) -> None:
        try:
            streamed = ""
            if stream is not None:
                try:
                    streamed = stream.stop()
                except Exception:
                    streamed = ""
                if getattr(stream, "failed", False):
                    streamed = ""

            if streamed:
                text = streamed
            else:
                text = self.transcriber.transcribe(wav, settings, providers_doc)

            self.events.put(("transcribe_done", (text, duration, target_hwnd, pending_id)))
        except TranscribeError as exc:
            self.events.put(("transcribe_error", {
                "message": exc.message,
                "kind": exc.kind,
                "wav": wav,
                "duration": duration,
                "target_hwnd": target_hwnd,
                "pending_id": pending_id,
                "settings": settings,
                "providers": providers_doc,
            }))
        except Exception as exc:  # defensive
            self.events.put(("transcribe_error", {
                "message": str(exc),
                "kind": "other",
                "wav": wav,
                "duration": duration,
                "target_hwnd": target_hwnd,
                "pending_id": pending_id,
                "settings": settings,
                "providers": providers_doc,
            }))

    def _paste_target(self, record_hwnd: int) -> int:
        mode = str(self.settings.get("paste_target", "cursor"))
        if mode == "clipboard":
            return 0
        if mode == "record_start":
            return int(record_hwnd or 0)
        hwnd = output.get_window_under_cursor()
        if not hwnd or output.window_pid(hwnd) == os.getpid():
            return int(record_hwnd or output.get_foreground_window())
        return hwnd

    def _complete(self, text: str, duration: float, target_hwnd: int, pending_id: Optional[str]) -> None:
        self._busy = False
        if pending_id:
            pending.remove(pending_id)
        self._auto_retry_attempts = 0
        self._cancel_auto_retry()

        try:
            output.set_clipboard(text)
            clipboard_ok = True
        except Exception:
            clipboard_ok = False

        pasted = False
        if self.settings.get("auto_paste") and clipboard_ok:
            hwnd = self._paste_target(target_hwnd)
            if hwnd:
                try:
                    output.paste_into(hwnd)
                    pasted = True
                except Exception:
                    pasted = False

        self.bar.show_success(i18n.t("msg_pasted") if pasted else i18n.t("msg_copied"))
        self.bar.set_pending_count(pending.count())

        provider = self.settings.get("active_provider", "")
        model = self.settings.get("active_model", "")
        try:
            config.append_history(
                {
                    "ts": datetime.now().isoformat(timespec="seconds"),
                    "text": text,
                    "provider": provider,
                    "model": model,
                    "duration": round(float(duration or 0.0), 2),
                }
            )
        except Exception:
            pass

        if self.settings.get("sounds"):
            _beep(1200, 40)
        self.tray.refresh()

    def _on_transcribe_done(self, text: str, duration: float, target_hwnd: int, pending_id: Optional[str]) -> None:
        self._complete(text, duration, target_hwnd, pending_id)

    def _on_transcribe_error(self, info: Dict[str, Any]) -> None:
        self._busy = False
        message = str(info.get("message", i18n.t("msg_error")))
        kind = str(info.get("kind", "other"))
        wav = info.get("wav")
        pending_id = info.get("pending_id")
        keep = bool(self.settings.get("keep_audio_on_failure", True))

        if keep and isinstance(wav, (bytes, bytearray)) and wav:
            if pending_id:
                pending.mark_attempt(str(pending_id), message)
            else:
                pending_id = pending.add(
                    bytes(wav),
                    float(info.get("duration", 0.0) or 0.0),
                    int(info.get("target_hwnd", 0) or 0),
                    str(self.settings.get("active_provider", "")),
                    str(self.settings.get("active_model", "")),
                    message,
                )

        self.bar.set_pending_count(pending.count())
        self.bar.show_error(message, show_retry=bool(pending_id))
        _beep(220, 90)
        self.tray.refresh()

        if kind in _AUTO_RETRY_KINDS:
            self._arm_auto_retry()

    # ---------------------------------------------------------------- retry
    def request_retry(self) -> None:
        self.events.put(("retry", None))

    def request_open_wizard(self) -> None:
        self.events.put(("open_wizard", None))

    def request_clear_pending(self) -> None:
        self.events.put(("clear_pending", None))

    def _clear_pending(self) -> None:
        pending.clear_all()
        self.bar.set_pending_count(0)
        self.tray.refresh()
        self.bar.show_success(i18n.t("msg_pending_cleared"))

    def _do_retry(self) -> None:
        if self._busy or self.recorder.is_recording:
            return
        items = pending.list_items()
        if not items:
            self.bar.show_error(i18n.t("msg_nothing_retry"), show_retry=False)
            return
        item = items[0]
        item_id = str(item.get("id", ""))
        wav = pending.load_wav(item_id)
        if not wav:
            pending.remove(item_id)
            self.bar.show_error(i18n.t("msg_pending_audio_missing"), show_retry=False)
            return
        target = int(item.get("target_hwnd", 0) or output.get_foreground_window())
        duration = float(item.get("duration", 0.0) or 0.0)
        self.bar.show_processing()
        self._busy = True
        threading.Thread(
            target=self._transcribe_job,
            args=(wav, duration, target, dict(self.settings), self.providers_doc, None, item_id),
            name="retry",
            daemon=True,
        ).start()

    def _cancel_auto_retry(self) -> None:
        if self._auto_retry_job is not None:
            try:
                self.root.after_cancel(self._auto_retry_job)
            except Exception:
                pass
            self._auto_retry_job = None

    def _arm_auto_retry(self) -> None:
        if not self.settings.get("auto_retry", True):
            return
        if self._auto_retry_job is not None:
            return
        max_attempts = int(self.settings.get("auto_retry_max", 3) or 0)
        if self._auto_retry_attempts >= max_attempts:
            return
        delay_ms = min(30000, 5000 * (self._auto_retry_attempts + 1))
        self._auto_retry_job = self.root.after(delay_ms, self._auto_retry_tick)

    def _auto_retry_tick(self) -> None:
        self._auto_retry_job = None
        if self._quitting:
            return
        if self._busy or self.recorder.is_recording:
            self._auto_retry_job = self.root.after(5000, self._auto_retry_tick)
            return
        if not pending.list_items():
            return
        self._auto_retry_attempts += 1
        self._do_retry()

    # ------------------------------------------------------------- settings
    def request_open_settings(self) -> None:
        self.events.put(("open_settings", None))

    def request_open_help(self) -> None:
        self.events.put(("open_help", None))

    def request_open_update(self) -> None:
        self.events.put(("open_update", None))

    def _trigger_update_check(self) -> None:
        try:
            if self._settings_window is not None and self._settings_window.win.winfo_exists():
                self._settings_window._check_update()
        except Exception:
            pass

    def open_settings(self, page: str = "record") -> None:
        page = page or "record"
        if self._settings_window is not None:
            try:
                if self._settings_window.win.winfo_exists():
                    self._settings_window._show_page(page)
                    self._settings_window.win.deiconify()
                    self._settings_window.win.lift()
                    self._settings_window.win.focus_force()
                    return
            except Exception:
                pass
        self._settings_window = SettingsWindow(self, self.root, initial_page=page)
        self._settings_window.win.after(200, lambda: self._settings_window.win.lift())

    def open_wizard(self) -> None:
        if self._wizard_window is not None:
            try:
                if self._wizard_window.win.winfo_exists():
                    self._wizard_window.win.lift()
                    self._wizard_window.win.focus_force()
                    return
            except Exception:
                pass
        self._wizard_window = WizardWindow(self, self.root, on_done=self._after_onboarding)

    def _after_onboarding(self) -> None:
        self._wizard_window = None
        self._start_hotkeys()
        self.tray.refresh()
        self.bar.set_pending_count(pending.count())
        if self._is_configured():
            self.bar.show_success(i18n.t("bar_ready"))
        else:
            self.open_settings("provider")
            self.bar.show_success(i18n.t("bar_configure_provider"))

    def apply_settings_and_providers(self, settings: Dict[str, Any], providers_doc: Dict[str, Any]) -> None:
        self.settings = settings
        self.providers_doc = providers_doc
        i18n.set_language(settings.get("ui_language", "fa"))
        config.save_settings(settings)
        config.save_providers(providers_doc)
        config.apply_autostart(bool(settings.get("start_with_windows")))
        self._start_hotkeys()
        self.bar.apply_language()
        self.tray.refresh()

    def set_active_provider(self, provider_id: str) -> None:
        self.events.put(("set_active_provider", provider_id))

    def set_active_model(self, model_id: str) -> None:
        self.events.put(("set_active_model", model_id))

    def _set_active_provider(self, provider_id: str) -> None:
        provider = config.find_provider(self.providers_doc, provider_id)
        if not provider:
            return
        self.settings["active_provider"] = provider_id
        if provider.get("models"):
            self.settings["active_model"] = provider["models"][0]["id"]
        config.save_settings(self.settings)
        self.tray.refresh()

    def _set_active_model(self, model_id: str) -> None:
        self.settings["active_model"] = model_id
        config.save_settings(self.settings)
        self.tray.refresh()

    # --------------------------------------------------------------- quit
    def request_quit(self) -> None:
        self.events.put(("quit", None))

    def _shutdown(self) -> None:
        self._quitting = True
        self._cancel_auto_retry()
        self._stop_hotkeys()
        try:
            if self.recorder.is_recording:
                self.recorder.cancel()
            if self._stream is not None:
                try:
                    self._stream.stop()
                except Exception:
                    pass
        except Exception:
            pass
        self.tray.stop()
        try:
            config.PORT_FILE.unlink()
        except OSError:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------ instance
def _acquire_mutex() -> Optional[int]:
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            return None
        return int(handle) if handle else None
    except Exception:
        return 0  # cannot detect; proceed as primary


def _signal_existing_instance() -> bool:
    deadline = time.time() + 1.5
    while time.time() < deadline:
        try:
            port = int(config.PORT_FILE.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            time.sleep(0.1)
            continue
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5) as sock:
                sock.sendall(b"open_settings")
                return True
        except OSError:
            time.sleep(0.1)
    return False


def main() -> int:
    mutex = _acquire_mutex()
    if mutex is None:
        _signal_existing_instance()
        return 0

    app = App()
    try:
        app.run()
    except KeyboardInterrupt:
        app._shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
