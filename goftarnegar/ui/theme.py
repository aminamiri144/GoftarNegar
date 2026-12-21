"""Calm light theme, RTL helpers and reusable Tk/ttk widgets.

Design tokens live in ``C``.  Persian (fa) is RTL; every helper that places a
logical "start"/"end" element reads the active direction instead of hard-coding
left/right.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from goftarnegar.ui import fonts
from goftarnegar import i18n


class C:
    """Central palette: neutral surfaces + one calm indigo accent."""

    BG = "#F4F6FB"
    SURFACE = "#FFFFFF"
    SURFACE_ALT = "#F1F3F9"
    BORDER = "#E3E7F1"
    BORDER_STRONG = "#CBD2E1"
    TEXT = "#182033"
    MUTED = "#69738A"
    ACCENT = "#3F5BD9"
    ACCENT_HOVER = "#3349B5"
    ACCENT_SOFT = "#EEF2FF"
    ACCENT_BORDER = "#D9E1FF"
    DANGER = "#C93B3B"
    DANGER_SOFT = "#FDEEEE"
    DANGER_BORDER = "#F3D2D2"
    OK = "#1D7A4C"
    OK_SOFT = "#E9F6EF"

    # Inputs: quiet fill with a visible border, white on focus.
    FIELD_BG = "#F8F9FD"
    FIELD_BG_FOCUS = "#FFFFFF"
    FIELD_BORDER = "#CBD2E1"
    FIELD_BORDER_STRONG = "#9EA9BE"

    # Floating pill: dark so it reads over any app.
    BAR_BG = "#10141F"
    BAR_SURFACE = "#1A2132"
    BAR_TEXT = "#F3F5FA"
    BAR_MUTED = "#99A3B7"
    BAR_ACCENT = "#8FA8FF"
    BAR_WARN = "#FF8B8B"
    BAR_OK = "#7EE0A8"


# --------------------------------------------------------------- direction
def is_rtl() -> bool:
    return i18n.is_rtl()


def text_anchor() -> str:
    return "e" if is_rtl() else "w"


def text_justify() -> str:
    return "right" if is_rtl() else "left"


def lead_side() -> str:
    """Side where the first logical element of a row goes."""
    return "right" if is_rtl() else "left"


def trail_side() -> str:
    """Side where the last logical element of a row goes (also scrollbars)."""
    return "left" if is_rtl() else "right"


def after_pad(px: int = 8) -> Tuple[int, int]:
    """padx for an element placed after another in logical order."""
    return (0, px) if is_rtl() else (px, 0)


def before_pad(px: int = 8) -> Tuple[int, int]:
    return (px, 0) if is_rtl() else (0, px)


_style_ready = False


def f(size: int = 10, weight: str = "normal") -> tuple:
    fam = fonts.resolve_family()
    return (fam, size) if weight == "normal" else (fam, size, weight)


def apply(root: tk.Misc) -> None:
    """Register fonts and configure ttk styles once (safe to call again)."""
    global _style_ready
    fonts.register()
    try:
        root.option_add("*Font", f(10))
        root.option_add("*TCombobox*Listbox.font", f(10))
        root.option_add("*TCombobox*Listbox.background", C.SURFACE)
        root.option_add("*TCombobox*Listbox.foreground", C.TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", C.ACCENT_SOFT)
        root.option_add("*TCombobox*Listbox.selectForeground", C.TEXT)
        root.option_add("*TCombobox*Listbox.justify", text_justify())
    except Exception:
        pass
    if _style_ready:
        return
    _style_ready = True
    try:
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=C.FIELD_BG,
            background=C.FIELD_BG,
            foreground=C.TEXT,
            arrowcolor=C.MUTED,
            bordercolor=C.FIELD_BORDER,
            lightcolor=C.FIELD_BORDER,
            darkcolor=C.FIELD_BORDER,
            borderwidth=1,
            relief="solid",
            padding=7,
            arrowsize=14,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", C.FIELD_BG), ("disabled", C.SURFACE_ALT)],
            foreground=[("disabled", C.MUTED)],
            selectbackground=[("readonly", C.ACCENT_SOFT)],
            selectforeground=[("readonly", C.TEXT)],
            bordercolor=[("focus", C.ACCENT), ("active", C.FIELD_BORDER_STRONG)],
            lightcolor=[("focus", C.ACCENT)],
            darkcolor=[("focus", C.ACCENT)],
        )
        style.configure(
            "TEntry",
            fieldbackground=C.FIELD_BG,
            foreground=C.TEXT,
            insertcolor=C.TEXT,
            selectbackground=C.ACCENT,
            selectforeground="#FFFFFF",
            bordercolor=C.FIELD_BORDER,
            lightcolor=C.FIELD_BORDER,
            darkcolor=C.FIELD_BORDER,
            borderwidth=1,
            relief="solid",
            padding=8,
        )
        style.map(
            "TEntry",
            fieldbackground=[("focus", C.FIELD_BG_FOCUS), ("disabled", C.SURFACE_ALT)],
            foreground=[("disabled", C.MUTED)],
            bordercolor=[("focus", C.ACCENT), ("active", C.FIELD_BORDER_STRONG)],
            lightcolor=[("focus", C.ACCENT)],
            darkcolor=[("focus", C.ACCENT)],
        )
        style.configure(
            "TCheckbutton",
            background=C.SURFACE,
            foreground=C.TEXT,
            font=f(10),
            focuscolor=C.SURFACE,
            padding=(2, 4),
        )
        style.map(
            "TCheckbutton",
            background=[("active", C.SURFACE)],
            foreground=[("disabled", C.MUTED)],
        )
        style.configure(
            "Treeview",
            background=C.SURFACE,
            fieldbackground=C.SURFACE,
            foreground=C.TEXT,
            rowheight=32,
            bordercolor=C.BORDER,
            lightcolor=C.BORDER,
            darkcolor=C.BORDER,
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", C.ACCENT_SOFT)],
            foreground=[("selected", C.TEXT)],
        )
        style.configure(
            "Treeview.Heading",
            background=C.SURFACE_ALT,
            foreground=C.MUTED,
            relief="flat",
            font=f(9, "bold"),
            padding=(8, 6),
        )
        style.map("Treeview.Heading", background=[("active", C.SURFACE_ALT)])
        style.configure("Vertical.TScrollbar", background=C.SURFACE_ALT, troughcolor=C.SURFACE, borderwidth=0)
        style.configure("Horizontal.TScrollbar", background=C.SURFACE_ALT, troughcolor=C.SURFACE, borderwidth=0)
    except Exception:
        pass


# ------------------------------------------------------------------ buttons
def _hover(button: tk.Button, normal: str, hover: str) -> None:
    button.bind("<Enter>", lambda _e: button.configure(bg=hover), add="+")
    button.bind("<Leave>", lambda _e: button.configure(bg=normal), add="+")


class Card(tk.Frame):
    def __init__(self, master, **kw):
        super().__init__(
            master,
            bg=C.SURFACE,
            highlightbackground=C.BORDER,
            highlightcolor=C.BORDER,
            highlightthickness=1,
            bd=0,
            **kw,
        )


class RtlLabel(tk.Label):
    def __init__(self, master, text: str = "", muted: bool = False, **kw):
        kw.setdefault("bg", C.SURFACE)
        super().__init__(
            master,
            text=text,
            fg=C.MUTED if muted else C.TEXT,
            anchor=text_anchor(),
            justify=text_justify(),
            font=f(kw.pop("size", 10)),
            **kw,
        )


class PrimaryButton(tk.Button):
    def __init__(self, master, text: str, command: Optional[Callable] = None, **kw):
        super().__init__(
            master,
            text=text,
            command=command,
            bg=C.ACCENT,
            fg="#FFFFFF",
            activebackground=C.ACCENT_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            padx=18,
            pady=9,
            font=f(10, "bold"),
            **kw,
        )
        _hover(self, C.ACCENT, C.ACCENT_HOVER)

    def set_enabled(self, enabled: bool) -> None:
        self.configure(
            state="normal" if enabled else "disabled",
            bg=C.ACCENT if enabled else C.SURFACE_ALT,
            fg="#FFFFFF" if enabled else C.MUTED,
        )


class GhostButton(tk.Button):
    def __init__(self, master, text: str, command: Optional[Callable] = None, **kw):
        bg = kw.pop("bg", C.SURFACE)
        super().__init__(
            master,
            text=text,
            command=command,
            bg=bg,
            fg=C.TEXT,
            activebackground=C.SURFACE_ALT,
            activeforeground=C.TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=C.BORDER,
            highlightcolor=C.BORDER,
            cursor="hand2",
            padx=14,
            pady=8,
            font=f(10),
            **kw,
        )
        _hover(self, bg, C.SURFACE_ALT)


class SoftButton(tk.Button):
    """Low-emphasis accent button (used for help/training toggles)."""

    def __init__(self, master, text: str, command: Optional[Callable] = None, **kw):
        bg = kw.pop("bg", C.ACCENT_SOFT)
        super().__init__(
            master,
            text=text,
            command=command,
            bg=bg,
            fg=C.ACCENT,
            activebackground=C.ACCENT_BORDER,
            activeforeground=C.ACCENT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            padx=12,
            pady=6,
            font=f(9, "bold"),
            **kw,
        )
        _hover(self, bg, C.ACCENT_BORDER)


class DangerButton(tk.Button):
    def __init__(self, master, text: str, command: Optional[Callable] = None, **kw):
        super().__init__(
            master,
            text=text,
            command=command,
            bg=C.DANGER_SOFT,
            fg=C.DANGER,
            activebackground="#F8DDDD",
            activeforeground=C.DANGER,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=C.DANGER_BORDER,
            highlightcolor=C.DANGER_BORDER,
            cursor="hand2",
            padx=14,
            pady=8,
            font=f(10),
            **kw,
        )
        _hover(self, C.DANGER_SOFT, "#F8DDDD")


class SidebarButton(tk.Button):
    def __init__(self, master, text: str, command: Optional[Callable] = None, **kw):
        super().__init__(
            master,
            text=text,
            command=command,
            bg=C.SURFACE,
            fg=C.MUTED,
            activebackground=C.ACCENT_SOFT,
            activeforeground=C.ACCENT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            anchor=text_anchor(),
            justify=text_justify(),
            cursor="hand2",
            padx=14,
            pady=11,
            font=f(10),
            **kw,
        )

    def set_active(self, active: bool) -> None:
        self.configure(
            bg=C.ACCENT_SOFT if active else C.SURFACE,
            fg=C.ACCENT if active else C.MUTED,
            font=f(10, "bold") if active else f(10),
        )

    def bind_hover(self) -> None:
        def enter(_e):
            if self.cget("bg") != C.ACCENT_SOFT:
                self.configure(bg=C.SURFACE_ALT)

        def leave(_e):
            if self.cget("bg") != C.ACCENT_SOFT:
                self.configure(bg=C.SURFACE)

        self.bind("<Enter>", enter, add="+")
        self.bind("<Leave>", leave, add="+")


def hline(master, **kw) -> tk.Frame:
    return tk.Frame(master, bg=C.BORDER, height=1, **kw)


# ------------------------------------------------------------------ layout
class ScrollFrame(tk.Frame):
    """A vertically scrollable container; put children in ``.inner``."""

    _NATIVE_SCROLL = ("Text", "Treeview", "Listbox")

    def __init__(self, master, bg: str = None):
        bg = bg or C.BG
        super().__init__(master, bg=bg)
        canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=1)
        vbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.inner = tk.Frame(canvas, bg=bg)
        window = canvas.create_window((0, 0), window=self.inner, anchor="nw")
        canvas.configure(yscrollcommand=vbar.set)

        vbar.pack(side=trail_side(), fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.canvas = canvas
        self.vbar = vbar
        self._wheel_accum = 0.0
        self._bound_ids = set()

        def _configure(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfigure(window, width=canvas.winfo_width())

        self.inner.bind("<Configure>", _configure)
        canvas.bind("<Configure>", _configure)
        self.after(0, self.bind_scroll_tree)

    def bind_scroll_tree(self) -> None:
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        self._bind_widget(self)
        self._bind_widget(self.canvas)
        self._bind_widget(self.vbar)
        self._bind_descendants(self.inner)

    def _bind_descendants(self, widget) -> None:
        try:
            children = widget.winfo_children()
        except Exception:
            return
        for child in children:
            self._bind_widget(child)
            self._bind_descendants(child)

    def _bind_widget(self, widget) -> None:
        try:
            key = str(widget)
        except Exception:
            return
        if key in self._bound_ids:
            return
        self._bound_ids.add(key)
        if widget.winfo_class() in self._NATIVE_SCROLL:
            return
        try:
            widget.bind("<MouseWheel>", self._on_wheel, add="+")
            widget.bind("<Button-4>", self._on_wheel, add="+")
            widget.bind("<Button-5>", self._on_wheel, add="+")
        except Exception:
            pass

    def _on_wheel(self, event):
        try:
            delta = getattr(event, "delta", 0) or 0
            if getattr(event, "num", None) == 4:
                delta = 120
            elif getattr(event, "num", None) == 5:
                delta = -120
        except Exception:
            delta = 0
        if not delta:
            return "break"
        self._wheel_accum += -float(delta) * 0.6
        pixels = int(self._wheel_accum)
        if pixels:
            self._wheel_accum -= pixels
            try:
                self.canvas.yview_scroll(pixels, "units")
            except Exception:
                pass
        return "break"


def field(master, label: str, hint: str = "", wraplength: int = 560) -> tk.Frame:
    """Create a labelled form field block and return the frame for the input.

    Usage::

        host = field(card, "نام", "راهنمای کوتاه")
        entry = ttk.Entry(host, textvariable=var)
        entry.pack(fill="x")
    """
    try:
        bg = master.cget("bg")
    except Exception:
        bg = C.SURFACE
    wrap = tk.Frame(master, bg=bg)
    wrap.pack(fill="x", pady=(0, 13))
    tk.Label(
        wrap,
        text=label,
        bg=bg,
        fg=C.TEXT,
        font=f(10),
        anchor=text_anchor(),
        justify=text_justify(),
    ).pack(fill="x")
    host = tk.Frame(wrap, bg=bg)
    host.pack(fill="x", pady=(5, 0))
    if hint:
        tk.Label(
            wrap,
            text=hint,
            bg=bg,
            fg=C.MUTED,
            font=f(8),
            anchor=text_anchor(),
            justify=text_justify(),
            wraplength=wraplength,
        ).pack(fill="x", pady=(4, 0))
    return host


def hint_label(master, text: str, wraplength: int = 600, bg: Optional[str] = None) -> tk.Label:
    try:
        bg = bg or master.cget("bg")
    except Exception:
        bg = C.SURFACE
    return tk.Label(
        master,
        text=text,
        bg=bg,
        fg=C.MUTED,
        font=f(8),
        anchor=text_anchor(),
        justify=text_justify(),
        wraplength=wraplength,
    )


# --------------------------------------------------------------- segmented
class Segmented(tk.Frame):
    """A simple 2–3 option selector (single accent on the active choice)."""

    def __init__(
        self,
        master,
        variable: tk.StringVar,
        options: Sequence[Tuple[str, str]],
        command: Optional[Callable[[str], None]] = None,
        bg: Optional[str] = None,
        **kw,
    ):
        try:
            bg = bg or master.cget("bg")
        except Exception:
            bg = C.SURFACE
        super().__init__(master, bg=bg, **kw)
        self.variable = variable
        self.options = list(options)
        self.command = command
        self.buttons: List[tk.Button] = []
        for value, label in self.options:
            btn = tk.Button(
                self,
                text=label,
                command=lambda v=value: self.set(v, notify=True),
                relief="flat",
                bd=0,
                highlightthickness=1,
                cursor="hand2",
                padx=14,
                pady=8,
                font=f(10),
            )
            btn.pack(side=lead_side(), padx=after_pad(6))
            self.buttons.append(btn)
        self._style_all()

    def set(self, value: str, notify: bool = False) -> None:
        self.variable.set(value)
        self._style_all()
        if notify and self.command is not None:
            try:
                self.command(value)
            except Exception:
                pass

    def _style_all(self) -> None:
        current = self.variable.get()
        for (value, _label), btn in zip(self.options, self.buttons):
            active = value == current
            btn.configure(
                bg=C.ACCENT_SOFT if active else C.SURFACE_ALT,
                fg=C.ACCENT if active else C.TEXT,
                activebackground=C.ACCENT_BORDER if active else C.BORDER,
                activeforeground=C.ACCENT if active else C.TEXT,
                highlightbackground=C.ACCENT if active else C.BORDER,
                highlightcolor=C.ACCENT if active else C.BORDER,
                font=f(10, "bold") if active else f(10),
            )


# -------------------------------------------------------------- help panel
class HelpPanel(tk.Frame):
    """Always-visible short help with an expandable step-by-step guide."""

    def __init__(
        self,
        master,
        summary: str,
        steps: Iterable[str],
        tip: str = "",
        title: Optional[str] = None,
        show_label: Optional[str] = None,
        hide_label: Optional[str] = None,
        wraplength: int = 660,
        expanded: bool = False,
    ):
        super().__init__(
            master,
            bg=C.ACCENT_SOFT,
            highlightbackground=C.ACCENT_BORDER,
            highlightcolor=C.ACCENT_BORDER,
            highlightthickness=1,
            bd=0,
        )
        self._steps = [str(s) for s in steps if str(s).strip()]
        self._tip = tip
        self._show_label = show_label or i18n.t("help_show_steps")
        self._hide_label = hide_label or i18n.t("help_hide_steps")
        self._expanded = False
        self._wraplength = wraplength

        inner = tk.Frame(self, bg=C.ACCENT_SOFT, padx=16, pady=13)
        inner.pack(fill="x")

        top = tk.Frame(inner, bg=C.ACCENT_SOFT)
        top.pack(fill="x")
        badge = tk.Label(
            top,
            text=title or i18n.t("help_title"),
            bg=C.ACCENT,
            fg="#FFFFFF",
            font=f(9, "bold"),
            padx=10,
            pady=3,
        )
        badge.pack(side=lead_side())

        if self._steps:
            self._toggle = SoftButton(
                top,
                text=self._show_label,
                command=self._toggle_body,
                bg=C.ACCENT_SOFT,
            )
            self._toggle.pack(side=trail_side())
        else:
            self._toggle = None

        tk.Label(
            inner,
            text=summary,
            bg=C.ACCENT_SOFT,
            fg=C.TEXT,
            font=f(10),
            anchor=text_anchor(),
            justify=text_justify(),
            wraplength=wraplength,
        ).pack(fill="x", pady=(9, 0))

        if not self._steps and self._tip:
            tk.Label(
                inner,
                text=self._tip,
                bg=C.ACCENT_SOFT,
                fg=C.ACCENT,
                font=f(9, "bold"),
                anchor=text_anchor(),
                justify=text_justify(),
                wraplength=wraplength,
            ).pack(fill="x", pady=(8, 0))

        self._body = tk.Frame(inner, bg=C.ACCENT_SOFT)
        if expanded and self._steps:
            self._expand()

    def _toggle_body(self) -> None:
        if self._expanded:
            self._collapse()
        else:
            self._expand()

    def _collapse(self) -> None:
        self._expanded = False
        self._body.pack_forget()
        self._toggle.configure(text=self._show_label)

    def _expand(self) -> None:
        if not self._expanded and self._steps:
            for child in self._body.winfo_children():
                child.destroy()
            hline(self._body, bg=C.ACCENT_BORDER).pack(fill="x", pady=(10, 8))
            for i, step in enumerate(self._steps, 1):
                row = tk.Frame(self._body, bg=C.ACCENT_SOFT)
                row.pack(fill="x", pady=2)
                tk.Label(
                    row,
                    text=i18n.digits("{}. ".format(i)),
                    bg=C.ACCENT_SOFT,
                    fg=C.ACCENT,
                    font=f(9, "bold"),
                    anchor="n",
                ).pack(side=lead_side(), anchor="n", padx=after_pad(2))
                tk.Label(
                    row,
                    text=step,
                    bg=C.ACCENT_SOFT,
                    fg=C.TEXT,
                    font=f(9),
                    anchor=text_anchor(),
                    justify=text_justify(),
                    wraplength=self._wraplength - 40,
                ).pack(side=lead_side(), fill="x", expand=True)
            if self._tip:
                tk.Label(
                    self._body,
                    text=self._tip,
                    bg=C.ACCENT_SOFT,
                    fg=C.ACCENT,
                    font=f(9, "bold"),
                    anchor=text_anchor(),
                    justify=text_justify(),
                    wraplength=self._wraplength,
                ).pack(fill="x", pady=(8, 0))
            self._body.pack(fill="x")
        self._expanded = True
        if self._toggle is not None:
            self._toggle.configure(text=self._hide_label)
