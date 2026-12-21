"""First-run onboarding wizard (Persian RTL, 4 simple steps).

Steps: provider details → recording hotkey → microphone test → summary.
Every step carries its own short help + step-by-step guide. The wizard upserts
the configured provider instead of wiping existing providers.
"""
from __future__ import annotations

import copy
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from goftarnegar import i18n
from goftarnegar.ui import theme
from goftarnegar.core.hotkey import parse_hotkey
from goftarnegar.ui.hotkey_widget import HotkeyRecorder, format_hotkey
from goftarnegar.providers.registry import KeyStoreError, set_api_key
from goftarnegar.ui.theme import C, Card, GhostButton, HelpPanel, PrimaryButton

_PRESETS = [
    ("OpenAI", "https://api.openai.com/v1", "whisper-1"),
    ("Groq", "https://api.groq.com/openai/v1", "whisper-large-v3"),
]
_STEP_LABELS = ("wiz_step_provider", "wiz_step_hotkey", "wiz_step_mic", "wiz_step_done")


def _presets():
    return [(i18n.t("wiz_preset_manual"), "", "")] + list(_PRESETS)


class WizardWindow:
    def __init__(self, app, root: tk.Tk, on_done=None):
        self.app = app
        self.root = root
        self.on_done = on_done
        self._rec = None
        self._testing = False
        self._step = 0
        self._mic_tested = False
        theme.apply(root)

        self.win = tk.Toplevel(root)
        self.win.title("{} — {}".format(i18n.t("app_name"), i18n.t("wizard_title")))
        self.win.geometry("720x660")
        self.win.minsize(640, 580)
        self.win.configure(bg=C.BG)
        self.win.protocol("WM_DELETE_WINDOW", self._skip)

        head = tk.Frame(self.win, bg=C.BG)
        head.pack(fill="x", padx=24, pady=(20, 8))
        tk.Label(
            head, text=i18n.t("wiz_welcome"), bg=C.BG, fg=C.TEXT,
            font=theme.f(17, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x")
        tk.Label(
            head, text=i18n.t("wiz_intro"), bg=C.BG, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=640,
        ).pack(fill="x", pady=(3, 0))

        self._stepper = tk.Frame(self.win, bg=C.BG)
        self._stepper.pack(fill="x", padx=24, pady=(6, 6))
        self._step_labels: List[tk.Label] = []
        for i, key in enumerate(_STEP_LABELS):
            lbl = tk.Label(self._stepper, text="", bg=C.BG, font=theme.f(9), anchor="center")
            lbl.pack(side=theme.lead_side(), padx=(0, 8) if theme.is_rtl() else (8, 0), expand=True, fill="x")
            self._step_labels.append(lbl)

        self._body_host = tk.Frame(self.win, bg=C.BG)
        self._body_host.pack(fill="both", expand=True, padx=24, pady=(4, 4))

        self._frames: List[tk.Frame] = []
        self._build_provider_step()
        self._build_hotkey_step()
        self._build_mic_step()
        self._build_done_step()

        self._foot = tk.Frame(self.win, bg=C.BG)
        self._foot.pack(fill="x", padx=24, pady=(6, 18))
        self._back_btn = GhostButton(self._foot, text=i18n.t("wiz_back"), command=self._back)
        self._next_btn = PrimaryButton(self._foot, text=i18n.t("wiz_next"), command=self._next)
        self._skip_btn = GhostButton(self._foot, text=i18n.t("wiz_skip"), command=self._skip)
        self._next_btn.pack(side=theme.lead_side())
        self._back_btn.pack(side=theme.lead_side(), padx=theme.after_pad(8))
        self._skip_btn.pack(side=theme.trail_side())

        self._show_step(0)

    # ---------------------------------------------------------------- steps
    def _step_frame(self) -> tk.Frame:
        frame = tk.Frame(self._body_host, bg=C.BG)
        self._frames.append(frame)
        return frame

    def _help(self, parent, prefix: str, steps: int = 3) -> None:
        step_list = [i18n.t("{}_step{}".format(prefix, i)) for i in range(1, steps + 1)]
        HelpPanel(
            parent,
            i18n.t("{}_summary".format(prefix)),
            step_list,
            tip=i18n.t("help_tip", i18n.t("{}_tip".format(prefix))),
            wraplength=600,
        ).pack(fill="x", pady=(0, 12))

    def _build_provider_step(self) -> None:
        frame = self._step_frame()
        self._help(frame, "wiz_provider_help", 3)
        card = Card(frame)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C.SURFACE, padx=20, pady=16)
        inner.pack(fill="x")
        tk.Label(
            inner, text=i18n.t("wiz_provider"), bg=C.SURFACE, fg=C.TEXT,
            font=theme.f(12, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(0, 10))

        host = theme.field(inner, i18n.t("wiz_preset"))
        self._preset_items = _presets()
        self.preset_var = tk.StringVar(value=self._preset_items[0][0])
        self.preset_combo = ttk.Combobox(
            host, textvariable=self.preset_var,
            values=[p[0] for p in self._preset_items], state="readonly",
        )
        self.preset_combo.pack(fill="x")
        self.preset_combo.bind("<<ComboboxSelected>>", self._on_preset)

        self.v_name = tk.StringVar(value=i18n.t("wiz_provider_default"))
        self.v_url = tk.StringVar()
        self.v_model = tk.StringVar()
        self.v_key = tk.StringVar()

        host = theme.field(inner, i18n.t("wiz_name"), i18n.t("hint_name"))
        ttk.Entry(host, textvariable=self.v_name).pack(fill="x")
        host = theme.field(inner, i18n.t("wiz_base_url"), i18n.t("hint_base_url"))
        ttk.Entry(host, textvariable=self.v_url).pack(fill="x")
        host = theme.field(inner, i18n.t("wiz_model_id"), i18n.t("hint_model_id"))
        ttk.Entry(host, textvariable=self.v_model).pack(fill="x")
        host = theme.field(inner, i18n.t("wiz_api_key"), i18n.t("wiz_key_hint"))
        ttk.Entry(host, textvariable=self.v_key, show="•").pack(fill="x")

    def _on_preset(self, _e=None) -> None:
        for label, url, model in self._preset_items:
            if label == self.preset_var.get():
                if url:
                    self.v_url.set(url)
                if model:
                    self.v_model.set(model)
                return

    def _build_hotkey_step(self) -> None:
        frame = self._step_frame()
        self._help(frame, "wiz_hotkey_help", 2)
        card = Card(frame)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C.SURFACE, padx=20, pady=16)
        inner.pack(fill="x")
        tk.Label(
            inner, text=i18n.t("wiz_hotkey"), bg=C.SURFACE, fg=C.TEXT,
            font=theme.f(12, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(0, 10))
        self.hotkey = HotkeyRecorder(inner, value=str(self.app.settings.get("hotkey", "ctrl+alt+space")))
        self.hotkey.pack(fill="x")

    def _build_mic_step(self) -> None:
        frame = self._step_frame()
        self._help(frame, "wiz_mic_help", 2)
        card = Card(frame)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C.SURFACE, padx=20, pady=16)
        inner.pack(fill="x")
        tk.Label(
            inner, text=i18n.t("wiz_mic_test"), bg=C.SURFACE, fg=C.TEXT,
            font=theme.f(12, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(0, 10))
        row = tk.Frame(inner, bg=C.SURFACE)
        row.pack(fill="x")
        GhostButton(row, text=i18n.t("wiz_start_test"), command=self._start_mic_test).pack(
            side=theme.lead_side()
        )
        self.mic_status = tk.Label(
            row, text="", bg=C.SURFACE, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(),
        )
        self.mic_status.pack(side=theme.lead_side(), fill="x", expand=True, padx=theme.after_pad(10))
        self._level_canvas = tk.Canvas(
            inner, height=12, bg=C.SURFACE_ALT, highlightthickness=0, bd=0
        )
        self._level_canvas.pack(fill="x", pady=(12, 0))

    def _draw_level(self, level: float) -> None:
        try:
            c = self._level_canvas
            c.delete("all")
            w = max(1, int(c.winfo_width()))
            h = max(1, int(c.winfo_height()))
            value = max(0.0, min(1.0, float(level)))
            fill = int(w * value)
            if fill <= 1:
                return
            x0 = 0 if not theme.is_rtl() else w - fill
            c.create_rectangle(x0, 0, x0 + fill, h, fill=C.ACCENT, outline="")
        except Exception:
            pass

    def _build_done_step(self) -> None:
        frame = self._step_frame()
        self._help(frame, "wiz_done_help", 0)
        card = Card(frame)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C.SURFACE, padx=20, pady=16)
        inner.pack(fill="x")
        tk.Label(
            inner, text=i18n.t("wiz_summary_title"), bg=C.SURFACE, fg=C.TEXT,
            font=theme.f(12, "bold"), anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(0, 10))
        self._summary_label = tk.Label(
            inner, text="", bg=C.SURFACE, fg=C.TEXT, font=theme.f(10),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=600,
        )
        self._summary_label.pack(fill="x")
        tk.Label(
            inner, text=i18n.t("wiz_ready"), bg=C.SURFACE, fg=C.MUTED, font=theme.f(9),
            anchor=theme.text_anchor(), justify=theme.text_justify(), wraplength=600,
        ).pack(fill="x", pady=(12, 0))

    # ------------------------------------------------------------ navigation
    def _show_step(self, index: int) -> None:
        self._step = max(0, min(index, len(self._frames) - 1))
        for i, frame in enumerate(self._frames):
            if i == self._step:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for i, lbl in enumerate(self._step_labels):
            active = i == self._step
            done = i < self._step
            color = C.ACCENT if active else (C.TEXT if done else C.MUTED)
            weight = "bold" if active else "normal"
            lbl.configure(
                text="{}  {}".format(i18n.digits(str(i + 1)), i18n.t(_STEP_LABELS[i])),
                fg=color,
                font=theme.f(9, weight),
            )
        self._back_btn.pack_forget()
        if self._step > 0:
            self._back_btn.pack(side=theme.lead_side(), padx=theme.after_pad(8))
        if self._step == len(self._frames) - 1:
            self._next_btn.configure(text=i18n.t("wiz_finish"))
            self._skip_btn.pack_forget()
            self._refresh_summary()
        else:
            self._next_btn.configure(text=i18n.t("wiz_next"))
            if not self._skip_btn.winfo_ismapped():
                self._skip_btn.pack(side=theme.trail_side())

    def _refresh_summary(self) -> None:
        name = self.v_name.get().strip() or i18n.t("wiz_provider_default")
        url = self.v_url.get().strip() or "—"
        model = self.v_model.get().strip() or "—"
        hotkey = format_hotkey(self.hotkey.get() or "ctrl+alt+space")
        mic = i18n.t("wiz_mic_done") if self._mic_tested else i18n.t("wiz_mic_not_tested")
        lines = [
            i18n.t("wiz_summary_provider", name),
            url,
            i18n.t("wiz_summary_model", model),
            i18n.t("wiz_summary_hotkey", hotkey),
            i18n.t("wiz_summary_mic", mic),
        ]
        self._summary_label.configure(text="\n".join(lines))

    def _next(self) -> None:
        if self._step == 0:
            if not self.v_url.get().strip():
                messagebox.showerror(i18n.t("app_name"), i18n.t("wiz_err_url"), parent=self.win)
                return
            if not self.v_model.get().strip():
                messagebox.showerror(i18n.t("app_name"), i18n.t("wiz_err_model"), parent=self.win)
                return
        if self._step == 1:
            if not parse_hotkey(self.hotkey.get().strip().lower())[1]:
                messagebox.showerror(i18n.t("app_name"), i18n.t("err_hotkey_invalid"), parent=self.win)
                return
        if self._step == len(self._frames) - 1:
            self._finish()
            return
        self._show_step(self._step + 1)

    def _back(self) -> None:
        self._show_step(self._step - 1)

    # ------------------------------------------------------------- mic test
    def _start_mic_test(self) -> None:
        if self._testing:
            return
        try:
            from goftarnegar.core.recorder import Recorder
        except Exception as exc:  # noqa: BLE001
            self.mic_status.configure(text=i18n.t("wiz_err", exc), fg=C.DANGER)
            return
        self._testing = True
        self._mic_tested = False
        self.mic_status.configure(text=i18n.t("wiz_recording"), fg=C.ACCENT)

        def on_level(level: float) -> None:
            pct = int(max(0.0, min(1.0, float(level))) * 100)

            def update() -> None:
                try:
                    self.mic_status.configure(
                        text=i18n.t("wiz_mic_level", i18n.digits(str(pct))), fg=C.ACCENT
                    )
                    self._draw_level(level)
                except Exception:
                    pass

            try:
                self.win.after(0, update)
            except Exception:
                pass

        try:
            self._rec = Recorder(on_level=on_level)
            self._rec.start(max_seconds=3.0)
        except Exception as exc:  # noqa: BLE001
            self._testing = False
            self.mic_status.configure(text=i18n.t("wiz_mic_failed", exc), fg=C.DANGER)
            return
        self.win.after(3000, self._stop_mic_test)

    def _stop_mic_test(self) -> None:
        if not self._testing:
            return
        self._testing = False
        try:
            if self._rec is not None:
                _wav, _pcm, duration = self._rec.stop()
                self._rec = None
                self.mic_status.configure(text=i18n.t("wiz_mic_ok", duration), fg=C.OK)
                self._mic_tested = True
                self._draw_level(0.0)
        except Exception as exc:  # noqa: BLE001
            self.mic_status.configure(text=i18n.t("wiz_err", exc), fg=C.DANGER)

    # --------------------------------------------------------------- finish
    def _slug(self, name: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower() or "provider"

    def _build_docs(self) -> Optional[Dict[str, Any]]:
        url = self.v_url.get().strip().rstrip("/")
        model = self.v_model.get().strip()
        name = self.v_name.get().strip() or i18n.t("wiz_provider_default")
        if not url:
            messagebox.showerror(i18n.t("app_name"), i18n.t("wiz_err_url"), parent=self.win)
            return None
        if not model:
            messagebox.showerror(i18n.t("app_name"), i18n.t("wiz_err_model"), parent=self.win)
            return None
        pid = self._slug(name)
        return {
            "id": pid,
            "name": name,
            "type": "openai_compat",
            "base_url": url,
            "models": [
                {"id": model, "name": model, "streaming": False, "stream_url": ""}
            ],
        }

    def _merge_providers(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        doc = copy.deepcopy(self.app.providers_doc)
        providers = doc.get("providers")
        if not isinstance(providers, list):
            providers = []
        for i, existing in enumerate(providers):
            if str(existing.get("id")) == str(cfg["id"]):
                providers[i] = cfg
                break
        else:
            providers.append(cfg)
        doc["providers"] = providers
        return doc

    def _finish(self) -> None:
        cfg = self._build_docs()
        if cfg is None:
            return
        key = self.v_key.get().strip()
        if key:
            try:
                set_api_key(cfg["id"], key)
            except KeyStoreError as exc:
                messagebox.showerror(i18n.t("app_name"), i18n.t("wiz_err_key", exc), parent=self.win)
                return
        settings = copy.deepcopy(self.app.settings)
        settings.update(
            {
                "active_provider": cfg["id"],
                "active_model": cfg["models"][0]["id"],
                "hotkey": self.hotkey.get().strip().lower() or "ctrl+alt+space",
                "onboarded": True,
            }
        )
        providers = self._merge_providers(cfg)
        self.app.apply_settings_and_providers(settings, providers)
        self._close()
        self._notify_done()

    def _skip(self) -> None:
        settings = copy.deepcopy(self.app.settings)
        settings["onboarded"] = True
        self.app.apply_settings_and_providers(settings, copy.deepcopy(self.app.providers_doc))
        self._close()
        self._notify_done()

    def _notify_done(self) -> None:
        if self.on_done:
            try:
                self.on_done()
            except Exception:
                pass

    def _close(self) -> None:
        self._testing = False
        try:
            if self._rec is not None:
                self._rec.cancel()
                self._rec = None
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass
