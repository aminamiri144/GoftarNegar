"""Minimal floating recording pill (Tkinter).

Shows *state only* — recording waveform + timer, processing, success or an
error with a retry affordance. It never displays transcript text.
"""
from __future__ import annotations

import ctypes
import time
import tkinter as tk
from collections import deque
from typing import Deque, List, Optional

from goftarnegar import i18n
from goftarnegar.core import pending
from goftarnegar.ui import theme
from goftarnegar.ui.theme import C

BG = C.BAR_BG
KEY_COLOR = "#010203"
BAR_W = 420
HIST_LEN = 120
FRAME_MS = 30

_GWL_EXSTYLE = -20
_WS_EX_NOACTIVATE = 0x08000000
_WS_EX_TOOLWINDOW = 0x00000080
_SW_SHOWNOACTIVATE = 4


def _fa_digits(text: str) -> str:
    return i18n.digits(text)


def _apply_noactivate(win: tk.Toplevel) -> None:
    """Make a Toplevel refuse keyboard focus on Windows."""
    try:
        win.update_idletasks()
        user32 = ctypes.windll.user32
        hwnd = int(win.winfo_id())
        targets = [hwnd]
        parent = int(user32.GetParent(hwnd))
        if parent:
            targets.append(parent)
        for handle in targets:
            style = user32.GetWindowLongW(handle, _GWL_EXSTYLE)
            user32.SetWindowLongW(handle, _GWL_EXSTYLE, style | _WS_EX_NOACTIVATE | _WS_EX_TOOLWINDOW)
        user32.ShowWindow(hwnd, _SW_SHOWNOACTIVATE)
    except Exception:
        pass


def _round_rect_points(x1: float, y1: float, x2: float, y2: float, r: float) -> List[float]:
    return [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]


class FloatingBar:
    def __init__(self, root: tk.Tk, on_retry=None):
        self.root = root
        self._on_retry = on_retry
        self.win: Optional[tk.Toplevel] = None
        self.timer_label: Optional[tk.Label] = None
        self.status_label: Optional[tk.Label] = None
        self.canvas: Optional[tk.Canvas] = None
        self.actions: Optional[tk.Frame] = None
        self.retry_btn: Optional[tk.Button] = None
        self.pending_label: Optional[tk.Label] = None
        self._shell_canvas: Optional[tk.Canvas] = None
        self._frame: Optional[tk.Frame] = None
        self._state = "idle"
        self._level = 0.0
        self._display = 0.0
        self._hide_job = None
        self._anim_job = None
        self._timer_job = None
        self._start_ts = 0.0
        self._history: Deque[float] = deque([0.0] * HIST_LEN, maxlen=HIST_LEN)
        self._render: List[float] = [0.0] * HIST_LEN
        self._pending_n = 0
        self._height = 64
        self._rounded = False

    # ------------------------------------------------------------- lifecycle
    def _ensure(self) -> None:
        if self.win is not None and self.win.winfo_exists():
            return
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-alpha", 0.98)
        except Exception:
            pass
        win.configure(bg=BG)

        self._rounded = False
        try:
            win.attributes("-transparentcolor", KEY_COLOR)
            self._rounded = True
        except Exception:
            self._rounded = False

        socket_bg = KEY_COLOR if self._rounded else BG
        shell = tk.Canvas(win, bg=socket_bg, highlightthickness=0, bd=0)
        shell.pack(fill="both", expand=True)
        shell.bind("<Configure>", self._draw_shell)
        self._shell_canvas = shell

        frame = tk.Frame(shell, bg=BG, padx=14, pady=9)
        self._frame = frame
        self._place_frame()

        top = tk.Frame(frame, bg=BG)
        top.pack(fill="x")
        self._top = top
        self.timer_label = tk.Label(
            top, text="", bg=BG, fg=C.BAR_ACCENT, font=theme.f(12, "bold"), anchor="e"
        )
        self.status_label = tk.Label(
            top, text="", bg=BG, fg=C.BAR_TEXT, font=theme.f(10), anchor=theme.text_anchor(), justify=theme.text_justify()
        )

        self.canvas = tk.Canvas(frame, width=BAR_W - 48, height=30, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="x", pady=(7, 0))

        self.actions = tk.Frame(frame, bg=BG)
        self.pending_label = tk.Label(
            self.actions, text="", bg=BG, fg=C.BAR_MUTED, font=theme.f(9), anchor=theme.text_anchor()
        )
        self.retry_btn = tk.Button(
            self.actions,
            text=i18n.t("bar_retry"),
            command=self._retry,
            bg=C.BAR_ACCENT,
            fg="#0B1020",
            activebackground="#B4C5FF",
            activeforeground="#0B1020",
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            padx=14,
            pady=5,
            font=theme.f(9, "bold"),
        )

        self.win = win
        self._apply_bar_direction()
        self._resize(64)
        _apply_noactivate(win)

    def _place_frame(self) -> None:
        if not self._frame or not self.win:
            return
        w = BAR_W
        h = self._height
        if self._rounded:
            self._frame.place(x=12, y=8, width=w - 24, height=h - 16)
        else:
            self._frame.place(x=0, y=0, width=w, height=h)

    def _draw_shell(self, _event=None) -> None:
        if self._shell_canvas is None or self.win is None:
            return
        try:
            w = self.win.winfo_width()
            h = self.win.winfo_height()
            if w <= 1:
                w = BAR_W
            if h <= 1:
                h = self._height
            self._shell_canvas.delete("shell")
            if self._rounded:
                pts = _round_rect_points(1, 1, w - 1, h - 1, 22)
                self._shell_canvas.create_polygon(
                    pts, smooth=True, splinesteps=36, fill=BG, outline=C.BAR_SURFACE, width=1, tags="shell"
                )
            else:
                self._shell_canvas.configure(bg=BG)
        except Exception:
            pass

    def _resize(self, height: int) -> None:
        self._height = height
        if self.win is None:
            return
        try:
            self.win.geometry("{}x{}".format(BAR_W, height))
            self._shell_canvas.configure(width=BAR_W, height=height)
            self._place_frame()
            self._draw_shell()
        except Exception:
            pass

    def _apply_bar_direction(self) -> None:
        if self.timer_label is None or self.status_label is None:
            return
        rtl = theme.is_rtl()
        try:
            self.timer_label.pack_forget()
            self.status_label.pack_forget()
            self.status_label.configure(anchor="e" if rtl else "w", justify="right" if rtl else "left")
            if rtl:
                self.timer_label.pack(side="left")
                self.status_label.pack(side="right", fill="x", expand=True)
            else:
                self.timer_label.pack(side="right")
                self.status_label.pack(side="left", fill="x", expand=True)
        except Exception:
            pass
        if self.actions is not None:
            try:
                self.pending_label.pack_forget()
                self.retry_btn.pack_forget()
                self.pending_label.configure(anchor="w" if rtl else "e")
                if rtl:
                    self.retry_btn.pack(side="right")
                    self.pending_label.pack(side="left", fill="x", expand=True)
                else:
                    self.retry_btn.pack(side="left")
                    self.pending_label.pack(side="right", fill="x", expand=True)
            except Exception:
                pass

    def apply_language(self) -> None:
        """Re-label the pill when the UI language changes (no restart)."""
        try:
            if self.retry_btn is not None:
                self.retry_btn.configure(text=i18n.t("bar_retry"))
        except Exception:
            pass
        self._apply_bar_direction()
        if self.status_label is None:
            return
        try:
            if self._state == "recording":
                self.status_label.configure(text=i18n.t("bar_recording"), fg=C.BAR_TEXT)
            elif self._state == "processing":
                self.status_label.configure(text=i18n.t("bar_processing"), fg=C.BAR_TEXT)
        except Exception:
            pass
        self.set_pending_count(getattr(self, "_pending_n", 0))

    def _position(self) -> None:
        if not self.win:
            return
        self.win.update_idletasks()
        w = max(self.win.winfo_width(), 160)
        h = max(self.win.winfo_height(), 40)
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = (sw - w) // 2
        y = sh - h - 90
        self.win.geometry("{}x{}+{}+{}".format(BAR_W, self._height, max(0, x), max(0, y)))

    def _show(self) -> None:
        self._ensure()
        assert self.win is not None
        self._cancel_hide()
        self.win.deiconify()
        self.win.attributes("-topmost", True)
        self.win.lift()
        self._position()
        _apply_noactivate(self.win)

    def _cancel_hide(self) -> None:
        if self._hide_job is not None:
            try:
                self.root.after_cancel(self._hide_job)
            except Exception:
                pass
            self._hide_job = None

    def _schedule_hide(self, ms: int) -> None:
        self._cancel_hide()
        self._hide_job = self.root.after(ms, self.hide)

    def hide(self) -> None:
        self._cancel_hide()
        self._stop_anim()
        self._stop_timer()
        if self.win is not None and self.win.winfo_exists():
            self.win.withdraw()

    # ---------------------------------------------------------------- helpers
    def _stop_anim(self) -> None:
        if self._anim_job is not None:
            try:
                self.root.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

    def _stop_timer(self) -> None:
        if self._timer_job is not None:
            try:
                self.root.after_cancel(self._timer_job)
            except Exception:
                pass
            self._timer_job = None

    def _meters_visible(self, on: bool) -> None:
        if not self.canvas:
            return
        if on:
            if not self.canvas.winfo_ismapped():
                self.canvas.pack(fill="x", pady=(7, 0))
        else:
            self.canvas.pack_forget()

    def _actions_visible(self, on: bool) -> None:
        if not self.actions:
            return
        if on:
            if not self.actions.winfo_ismapped():
                self.actions.pack(fill="x", pady=(8, 0))
        else:
            self.actions.pack_forget()

    def _set_timer(self, elapsed: float) -> None:
        if self.timer_label is None:
            return
        total = int(max(0.0, elapsed))
        mm, ss = divmod(total, 60)
        self.timer_label.configure(text=_fa_digits("{}:{:02d}".format(mm, ss)))

    def _retry(self) -> None:
        if self._on_retry is not None:
            try:
                self._on_retry()
            except Exception:
                pass

    def set_pending_count(self, n: int) -> None:
        self._pending_n = int(n or 0)
        if self.pending_label is None:
            return
        self.pending_label.configure(
            text=i18n.t("bar_pending", _fa_digits(str(n))) if n else ""
        )

    # ---------------------------------------------------------------- states
    def show_recording(self) -> None:
        self._ensure()
        self._state = "recording"
        self._level = 0.0
        self._display = 0.0
        self._history = deque([0.0] * HIST_LEN, maxlen=HIST_LEN)
        self._render = [0.0] * HIST_LEN
        self._start_ts = time.monotonic()
        assert self.status_label is not None
        self.status_label.configure(text=i18n.t("bar_recording"), fg=C.BAR_TEXT)
        self.timer_label.configure(text=_fa_digits("0:00"))
        self._actions_visible(False)
        self._meters_visible(True)
        self._resize(116)
        self._show()
        self._stop_anim()
        self._stop_timer()
        self._draw_meter()
        self._anim_job = self.root.after(FRAME_MS, self._anim_tick)
        self._timer_job = self.root.after(200, self._timer_tick)

    def update_wave(self, levels) -> None:
        """Feed real microphone amplitudes (0..1) into the visual history."""
        if self._state != "recording":
            return
        try:
            values = list(levels)
        except TypeError:
            return
        if not values:
            return
        for raw in values:
            self._history.append(self._exaggerate(raw))
        try:
            self._level = max(0.0, min(1.0, max(values)))
        except (TypeError, ValueError):
            self._level = 0.0

    @staticmethod
    def _exaggerate(raw: float) -> float:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return 0.0
        if value <= 0.012:
            return 0.0
        value = (value - 0.012) / 0.988
        if value <= 0.0:
            return 0.0
        return max(0.0, min(1.0, (value ** 0.42) * 1.7))

    def show_partial(self, _text: str) -> None:
        # Transcript text is intentionally never shown in the pill.
        return

    def show_processing(self) -> None:
        self._ensure()
        self._state = "processing"
        self._actions_visible(False)
        self._meters_visible(False)
        self._stop_anim()
        self._stop_timer()
        self.status_label.configure(text=i18n.t("bar_processing"), fg=C.BAR_TEXT)
        self.timer_label.configure(text="·")
        self._resize(64)
        self._show()
        self._anim_job = self.root.after(420, self._dots_tick)
        self._schedule_hide(180000)

    def _dots_tick(self) -> None:
        self._anim_job = None
        if self._state != "processing":
            return
        dots = getattr(self, "_dot_i", 0) % 3 + 1
        self._dot_i = dots
        try:
            self.timer_label.configure(text="·" * dots)
        except Exception:
            pass
        self._anim_job = self.root.after(420, self._dots_tick)

    def show_success(self, message: Optional[str] = None) -> None:
        self._ensure()
        self._state = "success"
        self.status_label.configure(text="✓ " + (message or i18n.t("bar_copied")), fg=C.BAR_OK)
        self.timer_label.configure(text="")
        self._actions_visible(False)
        self._stop_anim()
        self._stop_timer()
        self._meters_visible(False)
        self._resize(64)
        self._show()
        self._schedule_hide(1800)

    def show_error(self, message: str, show_retry: bool = True) -> None:
        self._ensure()
        self._state = "error"
        msg = (message or i18n.t("bar_error")).strip()
        if len(msg) > 76:
            msg = msg[:73] + "…"
        self.status_label.configure(text="⚠ " + msg, fg=C.BAR_WARN)
        self.timer_label.configure(text="")
        self._stop_anim()
        self._stop_timer()
        self._meters_visible(False)
        if show_retry:
            self._actions_visible(True)
            self.set_pending_count(pending.count())
            self._resize(112)
        else:
            self._actions_visible(False)
            self._resize(64)
        self._show()
        self._schedule_hide(20000)

    # ------------------------------------------------------------- animation
    def _anim_tick(self) -> None:
        self._anim_job = None
        if self._state != "recording":
            return
        hist = list(self._history)
        for i in range(len(self._render)):
            target = hist[i] if i < len(hist) else 0.0
            self._render[i] += (target - self._render[i]) * 0.5
        self._display += (self._level - self._display) * 0.25
        self._draw_meter()
        self._anim_job = self.root.after(FRAME_MS, self._anim_tick)

    def _timer_tick(self) -> None:
        self._timer_job = None
        if self._state != "recording":
            return
        self._set_timer(time.monotonic() - self._start_ts)
        self._timer_job = self.root.after(200, self._timer_tick)

    def _draw_meter(self) -> None:
        if not self.canvas:
            return
        c = self.canvas
        c.delete("all")
        w = int(c.winfo_width())
        if w <= 1:
            w = BAR_W - 48
        h = int(c.winfo_height())
        if h <= 1:
            h = 30
        n = len(self._render)
        if n < 2:
            return
        step = w / float(n - 1)
        baseline = h - 3.0
        max_amp = max(2.0, h - 7.0)

        # One simple ECG-like line: flat baseline and upward spikes.
        points = []
        for i, value in enumerate(self._render):
            amp = max(0.0, min(1.0, value))
            points.append((i * step, baseline - amp * max_amp))
        flat = [coord for point in points for coord in point]
        try:
            c.create_line(
                flat,
                fill=C.BAR_ACCENT,
                width=2,
                smooth=True,
                splinesteps=4,
                capstyle="round",
                joinstyle="round",
            )
        except Exception:
            c.create_line(flat, fill=C.BAR_ACCENT, width=2)
