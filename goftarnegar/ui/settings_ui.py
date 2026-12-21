"""GoftarNegar settings window: four simple, help-rich Persian RTL sections."""
from __future__ import annotations

import copy
import queue
import re
import tempfile
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from goftarnegar import config
from goftarnegar import i18n
from goftarnegar.core import output
from goftarnegar.core import pending
from goftarnegar.ui import theme
from goftarnegar.core import updater
from goftarnegar.ui.hotkey_widget import HotkeyRecorder, format_hotkey
from goftarnegar.ui.provider_panel import ProviderPanel
from goftarnegar.ui.theme import C, Card, DangerButton, GhostButton, HelpPanel, PrimaryButton, Segmented, SidebarButton, SoftButton

NAV_ITEMS = [
    ("record", "nav_record"),
    ("provider", "nav_provider"),
    ("history", "nav_history"),
    ("help", "nav_help"),
]
PAGE_TITLES = {
    "record": ("page_record_title", "page_record_subtitle"),
    "provider": ("page_provider_title", "page_provider_subtitle"),
    "history": ("page_history_title", "page_history_subtitle"),
    "help": ("page_help_title", "page_help_subtitle"),
}
GUIDE_KEYS = ["guide_quick", "guide_record", "guide_provider", "guide_fail", "guide_privacy", "guide_fix"]


class SettingsWindow:
    def __init__(self, app, root: tk.Tk, initial_page: str = "record"):
        i18n.set_language(app.settings.get("ui_language", "fa"))
        self.app = app
        self.root = root
        self.settings: Dict[str, Any] = copy.deepcopy(app.settings)
        self.providers: Dict[str, Any] = copy.deepcopy(app.providers_doc)
        self._ui_queue: "queue.Queue" = queue.Queue()
        self._current_page = initial_page if initial_page in PAGE_TITLES else "record"
        self._pages: Dict[str, tk.Frame] = {}
        self._nav: Dict[str, SidebarButton] = {}
        self._built_lang = i18n.get_language()
        self._device_indices: List[Optional[int]] = []
        self._rel_adv_open = False
        self._history_entries: List[Dict[str, Any]] = []
        self._history_previews: List[str] = []
        self._selected_preview = ""
        self._history_text = ""
        self._provider_panel: Optional[ProviderPanel] = None
        self._update_busy = False
        self._update_release: Optional[updater.ReleaseInfo] = None

        theme.apply(root)
        self.win = tk.Toplevel(root)
        self.win.title("{} — {}".format(i18n.t("app_name"), i18n.t("settings_title")))
        self.win.geometry("1000x700")
        self.win.minsize(880, 620)
        self.win.configure(bg=C.BG)
        self.win.protocol("WM_DELETE_WINDOW", self._close)

        self._build_shell()
        self._build_record_page()
        self._build_provider_page()
        self._build_history_page()
        self._build_help_page()
        self._show_page(self._current_page)
        self.win.after(100, self._poll_ui)

    # ---------------------------------------------------------------- basics
    def _close(self) -> None:
        try:
            self.win.destroy()
        except Exception:
            pass

    def _post(self, fn) -> None:
        self._ui_queue.put(fn)

    def _poll_ui(self) -> None:
        try:
            while True:
                fn = self._ui_queue.get_nowait()
                try:
                    fn()
                except Exception:
                    pass
        except queue.Empty:
            pass
        try:
            if self.win.winfo_exists():
                self.win.after(100, self._poll_ui)
        except Exception:
            pass

    def _hint(self, text: str, ok: bool = True) -> None:
        try:
            self.status.configure(text=text, fg=C.OK if ok else C.DANGER)
        except Exception:
            pass

    def _help_inline(self, parent, prefix: str, steps: int = 4) -> None:
        step_list = [i18n.t("{}_step{}".format(prefix, i)) for i in range(1, steps + 1)]
        panel = HelpPanel(
            parent,
            i18n.t("{}_summary".format(prefix)),
            step_list,
            tip=i18n.t("help_tip", i18n.t("{}_tip".format(prefix))),
            wraplength=700,
        )
        panel.pack(fill="x", pady=(0, 14))

    def _card(self, parent, title: str, subtitle: str = "") -> tk.Frame:
        card = Card(parent)
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=C.SURFACE, padx=20, pady=18)
        inner.pack(fill="x")
        tk.Label(
            inner,
            text=title,
            bg=C.SURFACE,
            fg=C.TEXT,
            font=theme.f(12, "bold"),
            anchor=theme.text_anchor(),
            justify=theme.text_justify(),
        ).pack(fill="x")
        if subtitle:
            tk.Label(
                inner,
                text=subtitle,
                bg=C.SURFACE,
                fg=C.MUTED,
                font=theme.f(9),
                anchor=theme.text_anchor(),
                justify=theme.text_justify(),
                wraplength=700,
            ).pack(fill="x", pady=(3, 10))
        return inner

    def _page(self, key: str) -> tk.Frame:
        page = tk.Frame(self.content, bg=C.BG)
        scroll = theme.ScrollFrame(page)
        scroll.pack(fill="both", expand=True)
        self._pages[key] = page
        return scroll.inner

    # ----------------------------------------------------------------- shell
    def _build_shell(self) -> None:
        outer = tk.Frame(self.win, bg=C.BG)
        outer.pack(fill="both", expand=True)

        sidebar = tk.Frame(
            outer, bg=C.SURFACE, width=220,
            highlightbackground=C.BORDER, highlightthickness=1,
        )
        sidebar.pack(side=theme.lead_side(), fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=C.SURFACE)
        brand.pack(fill="x", padx=18, pady=(20, 14))
        tk.Label(
            brand, text=i18n.t("app_name"), bg=C.SURFACE, fg=C.TEXT,
            font=theme.f(15, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x")
        tk.Label(
            brand, text=i18n.t("app_tagline"), bg=C.SURFACE, fg=C.MUTED,
            font=theme.f(8), anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(2, 0))

        theme.hline(sidebar).pack(fill="x", padx=14, pady=(0, 10))

        for key, label_key in NAV_ITEMS:
            btn = SidebarButton(sidebar, text=i18n.t(label_key), command=lambda k=key: self._show_page(k))
            btn.pack(fill="x", padx=10, pady=2)
            btn.bind_hover()
            self._nav[key] = btn

        tk.Label(
            sidebar,
            text="{} · {}".format(i18n.t("app_name_en"), i18n.digits(config.VERSION)),
            bg=C.SURFACE,
            fg=C.MUTED,
            font=theme.f(8),
            anchor=theme.text_anchor(),
        ).pack(side="bottom", fill="x", padx=18, pady=16)

        main = tk.Frame(outer, bg=C.BG)
        main.pack(side=theme.trail_side(), fill="both", expand=True)

        header = tk.Frame(main, bg=C.BG)
        header.pack(fill="x", padx=24, pady=(20, 10))
        self._title_label = tk.Label(
            header, text="", bg=C.BG, fg=C.TEXT,
            font=theme.f(17, "bold"), anchor=theme.text_anchor(),
        )
        self._title_label.pack(fill="x")
        self._subtitle_label = tk.Label(
            header, text="", bg=C.BG, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=700,
        )
        self._subtitle_label.pack(fill="x", pady=(3, 0))

        self.status = tk.Label(
            main, text="", bg=C.BG, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=700,
        )
        self.status.pack(side="bottom", fill="x", padx=24, pady=(4, 12))

        self.content = tk.Frame(main, bg=C.BG)
        self.content.pack(side="top", fill="both", expand=True, padx=20, pady=(0, 6))

    def _show_page(self, key: str) -> None:
        if key not in self._pages:
            key = "record"
        for name, page in self._pages.items():
            if name == key:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        for name, btn in self._nav.items():
            btn.set_active(name == key)
        self._current_page = key
        title_key, sub_key = PAGE_TITLES[key]
        self._title_label.configure(text=i18n.t(title_key))
        self._subtitle_label.configure(text=i18n.t(sub_key))
        if key == "history":
            self._refresh_history()
        elif key == "provider" and self._provider_panel is not None:
            self._provider_panel.on_show()
        elif key == "help":
            self._refresh_pending_label()

    def _rebuild_ui(self, page: str) -> None:
        for child in list(self.win.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass
        self._pages = {}
        self._nav = {}
        self._provider_panel = None
        self._rel_adv_open = False
        self._update_busy = False
        self._update_release = None
        i18n.set_language(self.settings.get("ui_language", "fa"))
        self._built_lang = i18n.get_language()
        self._build_shell()
        self._build_record_page()
        self._build_provider_page()
        self._build_history_page()
        self._build_help_page()
        self._show_page(page)

    # ------------------------------------------------------------ record page
    def _build_record_page(self) -> None:
        inner = self._page("record")
        self._help_inline(inner, "help_record", 4)

        s = self.settings
        self.g_vars = {
            "language": tk.StringVar(value=str(s.get("language", "fa"))),
            "ui_language": tk.StringVar(value=str(s.get("ui_language", "fa"))),
            "mode": tk.StringVar(value=str(s.get("mode", "toggle"))),
            "send_mode": tk.StringVar(value=str(s.get("send_mode", "after_stop"))),
            "paste_target": tk.StringVar(value=str(s.get("paste_target", "cursor"))),
            "max_record_seconds": tk.StringVar(value=str(s.get("max_record_seconds", 120))),
            "auto_paste": tk.BooleanVar(value=bool(s.get("auto_paste", True))),
            "start_with_windows": tk.BooleanVar(value=bool(s.get("start_with_windows", False))),
            "sounds": tk.BooleanVar(value=bool(s.get("sounds", True))),
            "keep_audio_on_failure": tk.BooleanVar(value=bool(s.get("keep_audio_on_failure", True))),
            "auto_retry": tk.BooleanVar(value=bool(s.get("auto_retry", True))),
            "auto_retry_max": tk.StringVar(value=str(s.get("auto_retry_max", 3))),
            "read_timeout_seconds": tk.StringVar(value=str(s.get("read_timeout_seconds", 120))),
        }

        card = self._card(inner, i18n.t("section_hotkey_title"), i18n.t("section_hotkey_desc"))
        host = theme.field(card, i18n.t("lbl_record_hotkey"), i18n.t("hint_hotkey"))
        self.hotkey_recorder = HotkeyRecorder(host, value=str(s.get("hotkey", "ctrl+alt+space")))
        self.hotkey_recorder.pack(fill="x")
        host = theme.field(card, i18n.t("lbl_settings_hotkey"), i18n.t("hint_settings_hotkey"))
        self.settings_hotkey_recorder = HotkeyRecorder(host, value=str(s.get("settings_hotkey", "ctrl+alt+s")))
        self.settings_hotkey_recorder.pack(fill="x")
        host = theme.field(card, i18n.t("lbl_record_mode"), i18n.t("hint_record_mode"))
        self.mode_seg = Segmented(
            host, self.g_vars["mode"],
            [("toggle", i18n.t("mode_toggle")), ("ptt", i18n.t("mode_ptt"))],
        )
        self.mode_seg.pack(anchor=theme.text_anchor())
        host = theme.field(card, i18n.t("lbl_send_mode"), i18n.t("hint_send_mode"))
        self.send_seg = Segmented(
            host, self.g_vars["send_mode"],
            [("after_stop", i18n.t("send_after_stop")), ("live", i18n.t("send_live"))],
        )
        self.send_seg.pack(anchor=theme.text_anchor())

        card = self._card(inner, i18n.t("section_mic_title"), i18n.t("section_mic_desc"))
        host = theme.field(card, i18n.t("lbl_microphone"), i18n.t("hint_microphone"))
        self.g_device_var = tk.StringVar()
        self.g_device_combo = ttk.Combobox(host, textvariable=self.g_device_var, state="readonly")
        self.g_device_combo.pack(fill="x")
        self._load_devices()
        host = theme.field(card, i18n.t("lbl_transcribe_language"), i18n.t("hint_transcribe_language"))
        self.lang_seg = Segmented(
            host, self.g_vars["language"],
            [("fa", i18n.t("lang_fa")), ("en", i18n.t("lang_en")), ("", i18n.t("lang_auto"))],
        )
        self.lang_seg.pack(anchor=theme.text_anchor())
        host = theme.field(card, i18n.t("lbl_ui_language"), i18n.t("hint_ui_language"))
        self.ui_lang_seg = Segmented(
            host, self.g_vars["ui_language"],
            [("fa", i18n.t("lang_fa")), ("en", i18n.t("lang_en"))],
            command=self._on_ui_language_changed,
        )
        self.ui_lang_seg.pack(anchor=theme.text_anchor())
        host = theme.field(card, i18n.t("lbl_max_record_seconds"), i18n.t("hint_max_record_seconds"))
        ttk.Entry(host, textvariable=self.g_vars["max_record_seconds"], width=14).pack(anchor=theme.text_anchor())
        ttk.Checkbutton(card, text=i18n.t("chk_sounds"), variable=self.g_vars["sounds"]).pack(
            anchor=theme.text_anchor(), pady=(4, 0)
        )

        card = self._card(inner, i18n.t("section_paste_title"), i18n.t("section_paste_desc"))
        host = theme.field(card, i18n.t("lbl_paste_target"), i18n.t("hint_paste_target"))
        self.paste_seg = Segmented(
            host, self.g_vars["paste_target"],
            [("cursor", i18n.t("paste_cursor")), ("record_start", i18n.t("paste_record_start")), ("clipboard", i18n.t("paste_clipboard"))],
        )
        self.paste_seg.pack(anchor=theme.text_anchor(), pady=(0, 8))
        ttk.Checkbutton(card, text=i18n.t("chk_auto_paste"), variable=self.g_vars["auto_paste"]).pack(
            anchor=theme.text_anchor()
        )
        theme.hint_label(card, i18n.t("hint_auto_paste"), wraplength=700).pack(fill="x", pady=(2, 0))

        card = self._card(inner, i18n.t("section_system_title"))
        ttk.Checkbutton(card, text=i18n.t("chk_start_with_windows"), variable=self.g_vars["start_with_windows"]).pack(
            anchor=theme.text_anchor()
        )
        theme.hint_label(card, i18n.t("hint_autostart"), wraplength=700).pack(fill="x", pady=(2, 0))

        card = self._card(inner, i18n.t("section_reliability_title"), i18n.t("section_reliability_desc"))
        ttk.Checkbutton(card, text=i18n.t("chk_keep_audio"), variable=self.g_vars["keep_audio_on_failure"]).pack(
            anchor=theme.text_anchor(), pady=2
        )
        ttk.Checkbutton(card, text=i18n.t("chk_auto_retry"), variable=self.g_vars["auto_retry"]).pack(
            anchor=theme.text_anchor(), pady=2
        )
        adv_row = tk.Frame(card, bg=C.SURFACE)
        adv_row.pack(fill="x", pady=(8, 0))
        self._rel_adv_btn = SoftButton(adv_row, text=i18n.t("btn_advanced_settings"), command=self._toggle_rel_adv)
        self._rel_adv_btn.pack(side=theme.lead_side())
        self._rel_adv = tk.Frame(card, bg=C.SURFACE)
        host = theme.field(self._rel_adv, i18n.t("lbl_retry_max"), i18n.t("hint_retry_max"))
        ttk.Entry(host, textvariable=self.g_vars["auto_retry_max"], width=14).pack(anchor=theme.text_anchor())
        host = theme.field(self._rel_adv, i18n.t("lbl_read_timeout"), i18n.t("hint_read_timeout"))
        ttk.Entry(host, textvariable=self.g_vars["read_timeout_seconds"], width=14).pack(anchor=theme.text_anchor())
        if self._rel_adv_open:
            self._rel_adv.pack(fill="x", pady=(8, 0))
            self._rel_adv_btn.configure(text=i18n.t("btn_advanced_hide"))

        actions = tk.Frame(inner, bg=C.BG)
        actions.pack(fill="x", pady=(0, 14))
        PrimaryButton(actions, text=i18n.t("btn_save_settings"), command=self._save_record).pack(
            side=theme.lead_side()
        )

    def _toggle_rel_adv(self) -> None:
        self._rel_adv_open = not self._rel_adv_open
        if self._rel_adv_open:
            self._rel_adv.pack(fill="x", pady=(8, 0))
            self._rel_adv_btn.configure(text=i18n.t("btn_advanced_hide"))
        else:
            self._rel_adv.pack_forget()
            self._rel_adv_btn.configure(text=i18n.t("btn_advanced_settings"))

    def _load_devices(self) -> None:
        labels = [i18n.t("device_default")]
        indices: List[Optional[int]] = [None]
        try:
            import sounddevice as sd

            for idx, dev in enumerate(sd.query_devices()):
                if int(dev.get("max_input_channels", 0)) > 0:
                    labels.append("{}: {}".format(idx, dev.get("name", "")))
                    indices.append(idx)
        except Exception:
            pass
        self._device_indices = indices
        self.g_device_combo.configure(values=labels)
        current = self.settings.get("input_device")
        try:
            pos = indices.index(current) if current is not None else 0
        except ValueError:
            pos = 0
        self.g_device_var.set(labels[pos] if labels else "")

    def _on_ui_language_changed(self, value: str) -> None:
        new_lang = "en" if str(value).lower().startswith("en") else "fa"
        if new_lang == str(self.settings.get("ui_language", "fa")):
            return
        self.settings["ui_language"] = new_lang
        self._apply()
        self._rebuild_ui(self._current_page)

    def _save_record(self) -> None:
        hotkey = self.hotkey_recorder.get().strip().lower()
        settings_hotkey = self.settings_hotkey_recorder.get().strip().lower()
        from goftarnegar.core.hotkey import parse_hotkey

        if not parse_hotkey(hotkey)[1]:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_hotkey_invalid"), parent=self.win)
            return
        if settings_hotkey and not parse_hotkey(settings_hotkey)[1]:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_settings_hotkey_invalid"), parent=self.win)
            return
        try:
            max_seconds = int(float(self.g_vars["max_record_seconds"].get()))
            if max_seconds < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_max_seconds"), parent=self.win)
            return
        try:
            retry_max = max(0, int(float(self.g_vars["auto_retry_max"].get())))
        except ValueError:
            retry_max = 3
        try:
            read_timeout = max(15, int(float(self.g_vars["read_timeout_seconds"].get())))
        except ValueError:
            read_timeout = 120

        pos = self.g_device_combo.current()
        device = self._device_indices[pos] if 0 <= pos < len(self._device_indices) else None
        self.settings.update(
            {
                "language": self.g_vars["language"].get(),
                "ui_language": self.g_vars["ui_language"].get() or "fa",
                "hotkey": hotkey,
                "settings_hotkey": settings_hotkey,
                "mode": self.g_vars["mode"].get(),
                "send_mode": self.g_vars["send_mode"].get(),
                "paste_target": self.g_vars["paste_target"].get(),
                "max_record_seconds": max_seconds,
                "auto_paste": bool(self.g_vars["auto_paste"].get()),
                "start_with_windows": bool(self.g_vars["start_with_windows"].get()),
                "sounds": bool(self.g_vars["sounds"].get()),
                "input_device": device,
                "keep_audio_on_failure": bool(self.g_vars["keep_audio_on_failure"].get()),
                "auto_retry": bool(self.g_vars["auto_retry"].get()),
                "auto_retry_max": retry_max,
                "read_timeout_seconds": read_timeout,
            }
        )
        self._apply()
        self._hint(i18n.t("hint_saved"))

    def _apply(self) -> None:
        self.app.apply_settings_and_providers(copy.deepcopy(self.settings), copy.deepcopy(self.providers))

    # ---------------------------------------------------------- provider page
    def _build_provider_page(self) -> None:
        inner = self._page("provider")
        self._help_inline(inner, "help_provider", 4)
        self._provider_panel = ProviderPanel(inner, self)
        self._provider_panel.pack(fill="both", expand=True)

    # ----------------------------------------------------------- history page
    def _build_history_page(self) -> None:
        inner = self._page("history")
        self._help_inline(inner, "help_history", 3)

        card = self._card(inner, i18n.t("history_card_title"))
        top = tk.Frame(card, bg=C.SURFACE)
        top.pack(fill="x", pady=(0, 8))
        self._hist_count = tk.Label(top, text="", bg=C.SURFACE, fg=C.MUTED, font=theme.f(9), anchor=theme.text_anchor())
        self._hist_count.pack(side=theme.lead_side())
        GhostButton(top, text=i18n.t("btn_refresh"), command=self._refresh_history).pack(side=theme.trail_side())

        self.hist_tree = ttk.Treeview(
            card, columns=("time", "source", "preview"), show="headings", height=9, selectmode="browse"
        )
        for col, key, width in (
            ("time", "col_time", 130),
            ("source", "col_source", 190),
            ("preview", "col_preview", 360),
        ):
            self.hist_tree.heading(col, text=i18n.t(key), anchor=theme.text_anchor())
            self.hist_tree.column(col, width=width, anchor=theme.text_anchor(), stretch=True)
        self.hist_tree.pack(fill="x")
        self.hist_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_history_select())
        self.hist_tree.bind("<Button-3>", self._show_history_menu)
        self._hist_menu = tk.Menu(
            self.win, tearoff=0, bg=C.SURFACE, fg=C.TEXT,
            activebackground=C.ACCENT_SOFT, activeforeground=C.ACCENT, font=theme.f(9),
        )
        self._hist_menu.add_command(label=i18n.t("menu_copy_preview"), command=self._copy_history_preview)
        self._hist_menu.add_command(label=i18n.t("menu_copy_full"), command=self._copy_history)

        detail = self._card(inner, i18n.t("history_detail_title"))
        self._hist_meta = tk.Label(
            detail, text="", bg=C.SURFACE, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(),
        )
        self._hist_meta.pack(fill="x", pady=(0, 6))
        wrap = tk.Frame(detail, bg=C.SURFACE)
        wrap.pack(fill="x")
        self.hist_text = tk.Text(
            wrap, height=8, wrap="word", font=theme.f(10), bg=C.FIELD_BG, fg=C.TEXT,
            relief="flat", highlightthickness=1, highlightbackground=C.BORDER,
            highlightcolor=C.BORDER, padx=10, pady=10,
        )
        self.hist_text.tag_configure("body", justify=theme.text_justify())
        self.hist_text.configure(state="disabled")
        self.hist_text.pack(side=theme.lead_side(), fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.hist_text.yview)
        self.hist_text.configure(yscrollcommand=sb.set)
        sb.pack(side=theme.trail_side(), fill="y")
        foot = tk.Frame(detail, bg=C.SURFACE)
        foot.pack(fill="x", pady=(10, 0))
        self._hist_copy_btn = GhostButton(foot, text=i18n.t("btn_copy_text"), command=self._copy_history)
        self._hist_copy_btn.pack(side=theme.lead_side())
        self._hist_copy_preview_btn = GhostButton(
            foot, text=i18n.t("btn_copy_preview"), command=self._copy_history_preview
        )
        self._hist_copy_preview_btn.pack(side=theme.lead_side(), padx=theme.after_pad(8))
        self._hist_hint = tk.Label(
            foot, text=i18n.t("history_select_hint"), bg=C.SURFACE, fg=C.MUTED,
            font=theme.f(9), anchor=theme.text_anchor(), justify=theme.text_justify(),
        )
        self._hist_hint.pack(side=theme.lead_side(), fill="x", expand=True, padx=theme.after_pad(8))

    @staticmethod
    def _format_ts(ts: str) -> str:
        text = str(ts or "").replace("T", " ")
        return i18n.digits(text[:16]) if len(text) >= 16 else i18n.digits(text)

    @staticmethod
    def _make_preview(text: Any, limit: int = 90) -> str:
        preview = " ".join(str(text or "").split())
        if len(preview) > limit:
            preview = preview[: max(1, limit - 3)] + "…"
        return preview

    def _refresh_history(self) -> None:
        if not hasattr(self, "hist_tree"):
            return
        self._history_entries = config.load_history()
        self._history_previews = []
        for item in self.hist_tree.get_children():
            self.hist_tree.delete(item)
        self._hist_count.configure(text=i18n.t("history_count", i18n.digits(len(self._history_entries))))
        for i, entry in enumerate(self._history_entries):
            preview = self._make_preview(entry.get("text", ""))
            self._history_previews.append(preview)
            source = "{} / {}".format(entry.get("provider", "") or "—", entry.get("model", "") or "—")
            self.hist_tree.insert(
                "", "end", iid=str(i),
                values=(self._format_ts(entry.get("ts", "")), source, preview),
            )
        self._history_text = ""
        self._selected_preview = ""
        self._hist_meta.configure(text="")
        self._hist_hint.configure(text=i18n.t("history_select_hint"), fg=C.MUTED)
        try:
            self.hist_text.configure(state="normal")
            self.hist_text.delete("1.0", "end")
            self.hist_text.configure(state="disabled")
        except Exception:
            pass
        if self._history_entries:
            self.hist_tree.selection_set("0")
            self._on_history_select()

    def _on_history_select(self) -> None:
        sel = self.hist_tree.selection()
        if not sel:
            return
        try:
            entry = self._history_entries[int(sel[0])]
        except (ValueError, IndexError):
            return
        text = str(entry.get("text", "") or "")
        index = int(sel[0])
        self._history_text = text
        self._selected_preview = (
            self._history_previews[index]
            if 0 <= index < len(self._history_previews)
            else self._make_preview(text)
        )
        meta = "{}  ·  {} / {}  ·  {}s".format(
            self._format_ts(entry.get("ts", "")),
            entry.get("provider", "") or "—",
            entry.get("model", "") or "—",
            i18n.digits("{:.1f}".format(float(entry.get("duration", 0.0) or 0.0))),
        )
        self._hist_meta.configure(text=meta)
        self.hist_text.configure(state="normal")
        self.hist_text.delete("1.0", "end")
        self.hist_text.insert("1.0", text, "body")
        self.hist_text.configure(state="disabled")
        self._hist_hint.configure(text="", fg=C.MUTED)

    def _copy_history(self) -> None:
        if not self._history_text:
            self._hist_hint.configure(text=i18n.t("history_select_hint"), fg=C.MUTED)
            return
        try:
            output.set_clipboard(self._history_text)
            self._hist_hint.configure(text=i18n.t("copied_hint"), fg=C.OK)
            self._hint(i18n.t("copied_hint"))
        except Exception as exc:
            self._hist_hint.configure(text=str(exc), fg=C.DANGER)

    def _copy_history_preview(self) -> None:
        if not self._selected_preview:
            self._hist_hint.configure(text=i18n.t("preview_empty_hint"), fg=C.MUTED)
            return
        try:
            output.set_clipboard(self._selected_preview)
            self._hist_hint.configure(text=i18n.t("preview_copied_hint"), fg=C.OK)
            self._hint(i18n.t("preview_copied_hint"))
        except Exception as exc:
            self._hist_hint.configure(text=str(exc), fg=C.DANGER)

    def _show_history_menu(self, event) -> None:
        row = self.hist_tree.identify_row(event.y)
        if row:
            self.hist_tree.selection_set(row)
            self._on_history_select()
        try:
            self._hist_menu.tk_popup(int(event.x_root), int(event.y_root))
        finally:
            try:
                self._hist_menu.grab_release()
            except Exception:
                pass

    # -------------------------------------------------------------- help page
    def _build_help_page(self) -> None:
        inner = self._page("help")
        intro = self._card(inner, i18n.t("page_help_title"), i18n.t("help_help_summary"))
        for prefix in GUIDE_KEYS:
            card = self._card(inner, i18n.t(prefix + "_title"))
            tk.Label(
                card,
                text=i18n.t(prefix + "_body"),
                bg=C.SURFACE,
                fg=C.TEXT,
                font=theme.f(9),
                anchor=theme.text_anchor(),
                justify=theme.text_justify(),
                wraplength=700,
            ).pack(fill="x")

        update_card = self._card(
            inner,
            i18n.t("update_title"),
            i18n.t("update_current_version", i18n.digits(config.VERSION)),
        )
        self._update_status = tk.Label(
            update_card, text="", bg=C.SURFACE, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=700,
        )
        self._update_status.pack(fill="x")
        self._update_notes = tk.Label(
            update_card, text="", bg=C.SURFACE, fg=C.TEXT, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=700,
        )
        update_row = tk.Frame(update_card, bg=C.SURFACE)
        update_row.pack(fill="x", pady=(10, 0))
        self._update_check_btn = GhostButton(
            update_row, text=i18n.t("update_check_btn"), command=self._check_update
        )
        self._update_check_btn.pack(side=theme.lead_side())
        self._update_install_btn = PrimaryButton(
            update_row, text=i18n.t("update_install_btn"), command=self._install_update
        )
        self._update_install_btn.pack(side=theme.lead_side(), padx=theme.after_pad(8))
        self._update_install_btn.set_enabled(False)
        GhostButton(
            update_row, text=i18n.t("update_releases_btn"), command=self._open_releases
        ).pack(side=theme.lead_side(), padx=theme.after_pad(8))
        if str(config.UPDATE_REPO or "").strip():
            self._set_update_status(i18n.t("update_ready_hint"), C.MUTED)
        else:
            self._set_update_status(i18n.t("update_not_configured"), C.ACCENT)

        about = self._card(
            inner,
            i18n.t("about_title"),
            "{} — {}".format(i18n.t("app_name_en"), i18n.digits(config.VERSION)),
        )
        body = i18n.t("about_body").format(
            format_hotkey(str(self.settings.get("hotkey", "ctrl+alt+space"))),
            format_hotkey(str(self.settings.get("settings_hotkey", "ctrl+alt+s"))),
        )
        tk.Label(
            about, text=body, bg=C.SURFACE, fg=C.TEXT, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=700,
        ).pack(fill="x")
        self._help_pending_label = tk.Label(
            about, text="", bg=C.SURFACE, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(),
        )
        self._help_pending_label.pack(fill="x", pady=(14, 8))
        row = tk.Frame(about, bg=C.SURFACE)
        row.pack(fill="x")
        GhostButton(row, text=i18n.t("btn_open_wizard"), command=self._open_wizard).pack(side=theme.lead_side())
        DangerButton(row, text=i18n.t("btn_clear_pending"), command=self._clear_pending).pack(
            side=theme.lead_side(), padx=theme.after_pad(8)
        )
        self._refresh_pending_label()
        _ = intro

    # -------------------------------------------------------------- updates
    def _set_update_status(self, text: str, fg: str = C.MUTED) -> None:
        try:
            self._update_status.configure(text=text, fg=fg)
        except Exception:
            pass

    def _set_update_notes(self, notes: str) -> None:
        if not hasattr(self, "_update_notes"):
            return
        try:
            clean = str(notes or "").strip()
            if not clean:
                self._update_notes.pack_forget()
                self._update_notes.configure(text="")
                return
            if len(clean) > 700:
                clean = clean[:697] + "…"
            self._update_notes.configure(text=i18n.t("update_notes_title") + "\n" + clean)
            self._update_notes.pack(fill="x", pady=(8, 0))
        except Exception:
            pass

    def _set_update_buttons(self, check_on: bool, install_on: bool) -> None:
        try:
            self._update_check_btn.configure(state="normal" if check_on else "disabled")
        except Exception:
            pass
        try:
            self._update_install_btn.set_enabled(bool(install_on))
        except Exception:
            pass

    def _update_error_text(self, exc: Exception) -> str:
        kind = str(getattr(exc, "kind", "") or "")
        key = "upd_err_" + kind if kind else ""
        text = i18n.t(key) if key else ""
        if not text or text == key:
            return i18n.t("upd_err_generic", str(exc))
        if "{}" in text:
            return text.format(getattr(exc, "detail", "") or str(exc))
        return text

    def _check_update(self) -> None:
        if self._update_busy:
            return
        if not str(config.UPDATE_REPO or "").strip():
            self._set_update_status(i18n.t("update_not_configured"), C.ACCENT)
            return
        self._update_busy = True
        self._update_release = None
        self._set_update_buttons(False, False)
        self._set_update_notes("")
        self._set_update_status(i18n.t("update_checking"), C.ACCENT)

        def worker() -> None:
            try:
                release, available = updater.check_latest(config.UPDATE_REPO, config.VERSION)
            except Exception as exc:  # noqa: BLE001
                self._post(lambda e=exc: self._update_check_failed(e))
            else:
                self._post(lambda r=release, a=available: self._update_check_done(r, a))

        threading.Thread(target=worker, name="update-check", daemon=True).start()

    def _update_check_failed(self, exc: Exception) -> None:
        self._update_busy = False
        self._set_update_buttons(True, False)
        self._set_update_status(
            i18n.t("update_check_failed", self._update_error_text(exc)), C.DANGER
        )

    def _update_check_done(self, release: "updater.ReleaseInfo", available: bool) -> None:
        self._update_busy = False
        if not available:
            self._update_release = None
            self._set_update_buttons(True, False)
            self._set_update_notes("")
            self._set_update_status(i18n.t("update_none", i18n.digits(config.VERSION)), C.OK)
            return
        self._update_release = release
        self._set_update_notes(release.notes)
        can_install = bool(release.asset_url) and updater.can_self_update()
        self._set_update_buttons(True, can_install)
        if not release.asset_url:
            self._set_update_status(i18n.t("update_no_asset", release.tag), C.MUTED)
        elif not updater.can_self_update():
            self._set_update_status(
                i18n.t("update_available", release.tag) + " " + i18n.t("update_frozen_only"),
                C.ACCENT,
            )
        else:
            self._set_update_status(i18n.t("update_available", release.tag), C.OK)

    def _install_update(self) -> None:
        if self._update_busy or self._update_release is None:
            return
        release = self._update_release
        if not release.asset_url:
            return
        if not updater.can_self_update():
            self._set_update_status(i18n.t("update_frozen_only"), C.ACCENT)
            return
        if not messagebox.askyesno(
            i18n.t("app_name"), i18n.t("update_confirm", release.tag), parent=self.win
        ):
            return
        self._update_busy = True
        self._set_update_buttons(False, False)
        self._set_update_status(
            i18n.t("update_downloading", i18n.digits("0")), C.ACCENT
        )
        safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "-", release.tag or "latest").strip("-") or "latest"
        dest = Path(tempfile.gettempdir()) / "GoftarNegar-update" / (
            "GoftarNegar-Setup-{}.exe".format(safe_tag)
        )

        def worker() -> None:
            last = [0.0]

            def progress(done: int, total: int) -> None:
                now = time.time()
                finished = bool(total and done >= total)
                if now - last[0] < 0.2 and not finished:
                    return
                last[0] = now
                pct = int(done * 100 / total) if total else 0
                pct = max(0, min(100, pct))
                self._post(lambda p=pct: self._update_progress(p))

            try:
                path = updater.download_file(release.asset_url, dest, progress)
            except Exception as exc:  # noqa: BLE001
                self._post(lambda e=exc: self._update_download_failed(e))
            else:
                self._post(lambda p=path: self._update_downloaded(p))

        threading.Thread(target=worker, name="update-download", daemon=True).start()

    def _update_progress(self, pct: int) -> None:
        if not self._update_busy:
            return
        self._set_update_status(
            i18n.t("update_downloading", i18n.digits(str(pct))), C.ACCENT
        )

    def _update_download_failed(self, exc: Exception) -> None:
        self._update_busy = False
        self._set_update_buttons(True, bool(self._update_release and self._update_release.asset_url))
        self._set_update_status(
            i18n.t("update_failed", self._update_error_text(exc)), C.DANGER
        )

    def _update_downloaded(self, path: Path) -> None:
        self._set_update_status(i18n.t("update_downloaded"), C.OK)
        try:
            self.win.after(600, lambda p=path: self._launch_update(p))
        except Exception:
            pass

    def _launch_update(self, path: Path) -> None:
        try:
            updater.launch_installer(path)
        except Exception as exc:  # noqa: BLE001
            self._update_busy = False
            self._set_update_buttons(True, bool(self._update_release and self._update_release.asset_url))
            self._set_update_status(i18n.t("update_launch_failed", exc), C.DANGER)
            return
        self._set_update_status(i18n.t("update_starting"), C.OK)
        try:
            self.app.request_quit()
        except Exception:
            pass

    def _open_releases(self) -> None:
        try:
            url = updater.release_page(config.UPDATE_REPO)
        except Exception as exc:  # noqa: BLE001
            self._set_update_status(self._update_error_text(exc), C.ACCENT)
            return
        try:
            webbrowser.open(url)
        except Exception as exc:  # noqa: BLE001
            self._set_update_status(i18n.t("update_open_failed", exc), C.DANGER)

    def _refresh_pending_label(self) -> None:
        if not hasattr(self, "_help_pending_label"):
            return
        try:
            n = pending.count()
        except Exception:
            n = 0
        text = i18n.t("pending_count_label", i18n.digits(n)) if n else i18n.t("no_pending")
        self._help_pending_label.configure(text=text, fg=C.ACCENT if n else C.MUTED)

    def _open_wizard(self) -> None:
        try:
            self.app.open_wizard()
        except Exception:
            pass

    def _clear_pending(self) -> None:
        n = pending.count()
        if not n:
            self._hint(i18n.t("pending_cleared_none"))
            self._refresh_pending_label()
            return
        if not messagebox.askyesno(
            i18n.t("app_name"), i18n.t("confirm_clear_pending"), parent=self.win
        ):
            return
        removed = pending.clear_all()
        self._refresh_pending_label()
        self._hint(i18n.t("info_pending_cleared", i18n.digits(removed)))
        try:
            self.app.bar.set_pending_count(pending.count())
        except Exception:
            pass
        try:
            self.app.tray.refresh()
        except Exception:
            pass
