"""Provider & model management panel for the settings window."""
from __future__ import annotations

import copy
import json
import re
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from goftarnegar import i18n
from goftarnegar.ui import theme
from goftarnegar.providers.registry import KeyStoreError, delete_api_key, set_api_key
from goftarnegar.ui.theme import C, DangerButton, GhostButton, PrimaryButton, Segmented, SoftButton


def _ptype_display(ptype: str) -> str:
    if ptype == "custom_http":
        return i18n.t("ptype_http")
    return i18n.t("ptype_openai")


class ProviderPanel(tk.Frame):
    def __init__(self, master, host):
        super().__init__(master, bg=C.BG)
        self.host = host
        self._editing_provider: Optional[str] = None
        self._editing_model: Optional[str] = None
        self._prov_adv_open = False

        self._build_active_card()
        self._build_provider_card()
        self._build_models_card()

        self._on_provider_type_changed(self.p_vars["type"].get())
        self._update_adv_button()
        self.refresh_all()

    # --------------------------------------------------------------- helpers
    @property
    def settings(self) -> Dict[str, Any]:
        return self.host.settings

    @property
    def providers(self) -> Dict[str, Any]:
        return self.host.providers

    def _provider_list(self) -> List[Dict[str, Any]]:
        return self.providers.setdefault("providers", [])

    def _provider_names(self) -> List[str]:
        return [str(p.get("name", p.get("id"))) for p in self._provider_list()]

    def _provider_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        for prov in self._provider_list():
            if str(prov.get("name", prov.get("id"))) == name:
                return prov
        return None

    def _selected_provider(self) -> Optional[Dict[str, Any]]:
        sel = self.prov_tree.selection()
        if not sel:
            return None
        for prov in self._provider_list():
            if str(prov.get("id")) == str(sel[0]):
                return prov
        return None

    def _slug(self, name: str) -> str:
        base = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower() or "provider"
        existing = {str(p.get("id")) for p in self._provider_list()}
        if base not in existing:
            return base
        n = 2
        while "{}-{}".format(base, n) in existing:
            n += 1
        return "{}-{}".format(base, n)

    # ------------------------------------------------------------ active card
    def _build_active_card(self) -> None:
        body = self.host._card(
            self,
            i18n.t("section_active_title"),
            i18n.t("section_active_desc"),
        )
        self.active_provider_var = tk.StringVar()
        self.active_model_var = tk.StringVar()

        host_p = theme.field(body, i18n.t("lbl_provider"))
        self.active_provider_combo = ttk.Combobox(
            host_p, textvariable=self.active_provider_var, state="readonly"
        )
        self.active_provider_combo.pack(fill="x")
        self.active_provider_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_active_models())

        host_m = theme.field(body, i18n.t("lbl_model"), i18n.t("hint_active"))
        self.active_model_combo = ttk.Combobox(
            host_m, textvariable=self.active_model_var, state="readonly"
        )
        self.active_model_combo.pack(fill="x")

        row = tk.Frame(body, bg=C.SURFACE)
        row.pack(fill="x", pady=(2, 0))
        PrimaryButton(row, text=i18n.t("btn_save_active"), command=self._save_active).pack(
            side=theme.lead_side()
        )

    def _refresh_active(self) -> None:
        names = self._provider_names()
        self.active_provider_combo.configure(values=names)
        active_id = self.settings.get("active_provider")
        match = next(
            (p for p in self._provider_list() if str(p.get("id")) == str(active_id)), None
        )
        if match:
            self.active_provider_var.set(str(match.get("name", match.get("id"))))
        elif names:
            self.active_provider_var.set(names[0])
        else:
            self.active_provider_var.set("")
        self._refresh_active_models()

    def _refresh_active_models(self) -> None:
        prov = self._provider_by_name(self.active_provider_var.get())
        models = [str(m.get("id")) for m in (prov.get("models", []) if prov else [])]
        self.active_model_combo.configure(values=models)
        if models:
            current = self.settings.get("active_model")
            self.active_model_var.set(str(current) if str(current) in models else models[0])
        else:
            self.active_model_var.set("")

    def _save_active(self) -> None:
        prov = self._provider_by_name(self.active_provider_var.get())
        if not prov:
            self.host._hint(i18n.t("err_select_provider_first"), ok=False)
            return
        model_id = self.active_model_var.get().strip()
        if not model_id and prov.get("models"):
            model_id = str(prov["models"][0].get("id", ""))
        self.settings["active_provider"] = prov.get("id")
        self.settings["active_model"] = model_id
        self.host._apply()
        self.host._hint(i18n.t("hint_active_saved"))

    # ---------------------------------------------------------- provider card
    def _build_provider_card(self) -> None:
        body = self.host._card(
            self,
            i18n.t("section_provider_title"),
            i18n.t("section_provider_desc"),
        )
        self.prov_tree = ttk.Treeview(
            body, columns=("type",), show="tree headings", height=4, selectmode="browse"
        )
        self.prov_tree.heading("#0", text=i18n.t("col_name"), anchor=theme.text_anchor())
        self.prov_tree.heading("type", text=i18n.t("col_type"), anchor=theme.text_anchor())
        self.prov_tree.column("#0", width=340, anchor=theme.text_anchor())
        self.prov_tree.column("type", width=180, anchor=theme.text_anchor())
        self.prov_tree.pack(fill="x")
        self.prov_tree.bind("<<TreeviewSelect>>", lambda _e: self._load_provider_form())

        btns = tk.Frame(body, bg=C.SURFACE)
        btns.pack(fill="x", pady=(10, 4))
        GhostButton(btns, text=i18n.t("btn_new"), command=self._new_provider).pack(
            side=theme.lead_side()
        )
        DangerButton(btns, text=i18n.t("btn_delete"), command=self._delete_provider).pack(
            side=theme.lead_side(), padx=theme.after_pad(8)
        )

        tk.Label(
            body,
            text=i18n.t("provider_details_title"),
            bg=C.SURFACE,
            fg=C.TEXT,
            font=theme.f(11, "bold"),
            anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(12, 10))

        self.p_vars = {
            "name": tk.StringVar(),
            "type": tk.StringVar(value="openai_compat"),
            "base_url": tk.StringVar(),
            "url": tk.StringVar(),
            "auth_header": tk.StringVar(value="Authorization"),
            "auth_prefix": tk.StringVar(value="Bearer "),
            "file_field": tk.StringVar(value="file"),
            "text_path": tk.StringVar(value="text"),
            "extra": tk.StringVar(),
            "key": tk.StringVar(),
        }

        host = theme.field(body, i18n.t("lbl_name"), i18n.t("hint_name"))
        ttk.Entry(host, textvariable=self.p_vars["name"]).pack(fill="x")

        host_type = theme.field(body, i18n.t("lbl_type"), i18n.t("hint_type"))
        self.type_seg = Segmented(
            host_type,
            self.p_vars["type"],
            [("openai_compat", i18n.t("ptype_openai")), ("custom_http", i18n.t("ptype_http"))],
            command=self._on_provider_type_changed,
        )
        self.type_seg.pack(anchor=theme.text_anchor())

        self._p_urls = tk.Frame(body, bg=C.SURFACE)
        self._p_urls.pack(fill="x")
        self._p_openai_box = tk.Frame(self._p_urls, bg=C.SURFACE)
        self._p_http_box = tk.Frame(self._p_urls, bg=C.SURFACE)
        host_base = theme.field(
            self._p_openai_box, i18n.t("lbl_base_url"), i18n.t("hint_base_url")
        )
        ttk.Entry(host_base, textvariable=self.p_vars["base_url"]).pack(fill="x")
        host_url = theme.field(self._p_http_box, i18n.t("lbl_url"), i18n.t("hint_url"))
        ttk.Entry(host_url, textvariable=self.p_vars["url"]).pack(fill="x")

        host_key = theme.field(body, i18n.t("lbl_api_key"), i18n.t("hint_api_key"))
        ttk.Entry(host_key, textvariable=self.p_vars["key"], show="•").pack(fill="x")

        adv_row = tk.Frame(body, bg=C.SURFACE)
        adv_row.pack(fill="x", pady=(0, 4))
        self._adv_btn = SoftButton(adv_row, text=i18n.t("btn_show_advanced"), command=self._toggle_advanced)
        self._adv_btn.pack(side=theme.lead_side())

        self._adv_frame = tk.Frame(body, bg=C.SURFACE)
        self._adv_frame.pack_forget()
        self._build_advanced_fields()

        actions = tk.Frame(body, bg=C.SURFACE)
        actions.pack(fill="x", pady=(12, 0))
        PrimaryButton(actions, text=i18n.t("btn_save_provider"), command=self._save_provider).pack(
            side=theme.lead_side()
        )
        GhostButton(actions, text=i18n.t("btn_test"), command=self._test_provider).pack(
            side=theme.lead_side(), padx=theme.after_pad(8)
        )

        self._test_label = theme.hint_label(body, "", wraplength=640)
        self._test_label.pack(fill="x", pady=(8, 0))
        theme.hint_label(body, i18n.t("provider_note"), wraplength=640).pack(fill="x", pady=(4, 0))

    def _build_advanced_fields(self) -> None:
        specs = [
            ("auth_header", "lbl_auth_header", "hint_auth_header"),
            ("auth_prefix", "lbl_auth_prefix", "hint_auth_prefix"),
            ("file_field", "lbl_file_field", "hint_file_field"),
            ("text_path", "lbl_text_path", "hint_text_path"),
            ("extra", "lbl_extra_fields", "hint_extra_fields"),
        ]
        for var_key, label_key, hint_key in specs:
            host = theme.field(self._adv_frame, i18n.t(label_key), i18n.t(hint_key))
            ttk.Entry(host, textvariable=self.p_vars[var_key]).pack(fill="x")

    def _update_adv_button(self) -> None:
        self._adv_btn.configure(
            text=i18n.t("btn_hide_advanced") if self._prov_adv_open else i18n.t("btn_show_advanced")
        )

    def _toggle_advanced(self) -> None:
        self._prov_adv_open = not self._prov_adv_open
        if self._prov_adv_open:
            self._adv_frame.pack(fill="x", pady=(6, 0))
        else:
            self._adv_frame.pack_forget()
        self._update_adv_button()

    def _on_provider_type_changed(self, value) -> None:
        ptype = value or self.p_vars["type"].get()
        self._p_openai_box.pack_forget()
        self._p_http_box.pack_forget()
        if ptype == "custom_http":
            self._p_http_box.pack(fill="x")
        else:
            self._p_openai_box.pack(fill="x")

    def _refresh_provider_tree(self) -> None:
        for item in self.prov_tree.get_children():
            self.prov_tree.delete(item)
        editing = self._editing_provider
        for prov in self._provider_list():
            pid = str(prov.get("id"))
            self.prov_tree.insert(
                "", "end", iid=pid, text=str(prov.get("name", pid)),
                values=(_ptype_display(str(prov.get("type", "openai_compat"))),),
            )
        if editing and self.prov_tree.exists(editing):
            self.prov_tree.selection_set(editing)
            self.prov_tree.see(editing)

    def _new_provider(self) -> None:
        self._editing_provider = None
        self._editing_model = None
        for var in self.p_vars.values():
            var.set("")
        self.p_vars["type"].set("openai_compat")
        self.p_vars["auth_header"].set("Authorization")
        self.p_vars["auth_prefix"].set("Bearer ")
        self.p_vars["file_field"].set("file")
        self.p_vars["text_path"].set("text")
        self._clear_model_form()
        self._on_provider_type_changed("openai_compat")
        self._refresh_provider_tree()
        self._refresh_models_tree()
        self._test_label.configure(text="")
        self.host._hint(i18n.t("hint_provider_new"))

    def _clear_model_form(self) -> None:
        for key in ("id", "name", "stream_url"):
            self.m_vars[key].set("")
        self.m_vars["streaming"].set(False)

    def _load_provider_form(self) -> None:
        prov = self._selected_provider()
        if not prov:
            return
        self._editing_provider = str(prov.get("id"))
        self._editing_model = None
        self._clear_model_form()
        self.p_vars["name"].set(str(prov.get("name", "")))
        self.p_vars["type"].set(str(prov.get("type", "openai_compat")))
        self.p_vars["base_url"].set(str(prov.get("base_url", "")))
        self.p_vars["url"].set(str(prov.get("url", "")))
        self.p_vars["auth_header"].set(str(prov.get("auth_header", "Authorization")))
        self.p_vars["auth_prefix"].set(str(prov.get("auth_prefix", "Bearer ")))
        self.p_vars["file_field"].set(str(prov.get("file_field", "file")))
        self.p_vars["text_path"].set(str(prov.get("text_path", "text")))
        extra = prov.get("extra_fields")
        self.p_vars["extra"].set("" if not extra else json.dumps(extra, ensure_ascii=False))
        self.p_vars["key"].set("")
        self.type_seg.set(str(prov.get("type", "openai_compat")))
        self._on_provider_type_changed(self.p_vars["type"].get())
        self._test_label.configure(text="")
        self._refresh_models_tree()

    def _build_provider_cfg(self) -> Optional[Dict[str, Any]]:
        name = self.p_vars["name"].get().strip()
        if not name:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_provider_name_required"), parent=self.host.win)
            return None
        ptype = self.p_vars["type"].get() or "openai_compat"
        pid = self._editing_provider or self._slug(name)
        cfg: Dict[str, Any] = {"id": pid, "name": name, "type": ptype, "models": []}

        existing = None
        for prov in self._provider_list():
            if str(prov.get("id")) == pid:
                existing = prov
                break
        if existing and existing.get("models"):
            cfg["models"] = copy.deepcopy(existing["models"])

        if ptype == "openai_compat":
            cfg["base_url"] = self.p_vars["base_url"].get().strip()
            if not cfg["base_url"]:
                messagebox.showerror(i18n.t("app_name"), i18n.t("err_base_url_required"), parent=self.host.win)
                return None
        else:
            cfg["url"] = self.p_vars["url"].get().strip()
            if not cfg["url"]:
                messagebox.showerror(i18n.t("app_name"), i18n.t("err_url_required"), parent=self.host.win)
                return None
            cfg["auth_header"] = self.p_vars["auth_header"].get().strip()
            cfg["auth_prefix"] = self.p_vars["auth_prefix"].get()
            cfg["file_field"] = self.p_vars["file_field"].get().strip() or "file"
            cfg["text_path"] = self.p_vars["text_path"].get().strip() or "text"
            raw_extra = self.p_vars["extra"].get().strip()
            if raw_extra:
                try:
                    extra = json.loads(raw_extra)
                    if not isinstance(extra, dict):
                        raise ValueError("must be a JSON object")
                    cfg["extra_fields"] = extra
                except Exception as exc:
                    messagebox.showerror(i18n.t("app_name"), i18n.t("err_json_invalid", exc), parent=self.host.win)
                    return None
        return cfg

    def _upsert_provider(self, cfg: Dict[str, Any]) -> None:
        for i, prov in enumerate(self._provider_list()):
            if str(prov.get("id")) == str(cfg["id"]):
                self._provider_list()[i] = cfg
                return
        self._provider_list().append(cfg)

    def _save_provider(self) -> None:
        cfg = self._build_provider_cfg()
        if not cfg:
            return
        key = self.p_vars["key"].get().strip()
        if key:
            try:
                set_api_key(str(cfg["id"]), key)
            except KeyStoreError as exc:
                messagebox.showerror(i18n.t("app_name"), i18n.t("err_store_key", exc), parent=self.host.win)
                return
        self._upsert_provider(cfg)
        self._editing_provider = str(cfg["id"])
        if not self.settings.get("active_provider"):
            self.settings["active_provider"] = cfg["id"]
            if cfg.get("models"):
                self.settings["active_model"] = cfg["models"][0]["id"]
        self.p_vars["key"].set("")
        self.host._apply()
        self.refresh_all()
        self.host._hint(i18n.t("hint_key_saved") if key else i18n.t("hint_provider_saved"))

    def _delete_provider(self) -> None:
        prov = self._selected_provider()
        if not prov:
            self.host._hint(i18n.t("err_select_provider_first"), ok=False)
            return
        if not messagebox.askyesno(
            i18n.t("app_name"),
            i18n.t("confirm_delete_provider", prov.get("name")),
            parent=self.host.win,
        ):
            return
        pid = str(prov.get("id"))
        self._provider_list()[:] = [p for p in self._provider_list() if str(p.get("id")) != pid]
        try:
            delete_api_key(pid)
        except Exception:
            pass
        if str(self.settings.get("active_provider")) == pid:
            remaining = self._provider_list()
            self.settings["active_provider"] = remaining[0]["id"] if remaining else ""
            self.settings["active_model"] = (
                remaining[0]["models"][0]["id"] if remaining and remaining[0].get("models") else ""
            )
        self._editing_provider = None
        self.host._apply()
        self.refresh_all()
        self.host._hint(i18n.t("hint_provider_saved"))

    def _test_provider(self) -> None:
        cfg = self._build_provider_cfg()
        if not cfg:
            return
        key = self.p_vars["key"].get().strip()
        model = str(cfg["models"][0]["id"]) if cfg.get("models") else ""
        language = str(self.settings.get("language", "fa") or "")
        self._test_label.configure(text=i18n.t("hint_testing"), fg=C.MUTED)
        self.host._hint(i18n.t("hint_testing"))

        def worker() -> None:
            from goftarnegar.providers.registry import build_provider

            provider = build_provider(cfg, key) if key else build_provider(cfg)
            if provider is None:
                self.host._post(lambda: self._test_done(False, i18n.t("err_provider_unsupported")))
                return
            try:
                text = provider.test_connection(model, language, timeout=20)
                preview = (text or "OK")[:80]
                self.host._post(lambda: self._test_done(True, i18n.t("test_ok", preview)))
            except Exception as err:  # noqa: BLE001
                self.host._post(lambda e=err: self._test_done(False, str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _test_done(self, ok: bool, message: str) -> None:
        try:
            self._test_label.configure(text=message[:140], fg=C.OK if ok else C.DANGER)
        except Exception:
            pass
        self.host._hint(message[:120], ok)

    # ------------------------------------------------------------ models card
    def _build_models_card(self) -> None:
        body = self.host._card(
            self,
            i18n.t("section_models_title"),
            i18n.t("section_models_desc"),
        )
        self._model_for_label = tk.Label(
            body,
            text=i18n.t("hint_select_provider"),
            bg=C.SURFACE,
            fg=C.ACCENT,
            font=theme.f(9, "bold"),
            anchor=theme.text_anchor(),
            justify=theme.text_justify(),
        )
        self._model_for_label.pack(fill="x", pady=(0, 8))

        self.model_tree = ttk.Treeview(
            body, columns=("streaming",), show="tree headings", height=4, selectmode="browse"
        )
        self.model_tree.heading("#0", text=i18n.t("col_model_id"), anchor=theme.text_anchor())
        self.model_tree.heading("streaming", text=i18n.t("col_streaming"), anchor=theme.text_anchor())
        self.model_tree.column("#0", width=380, anchor=theme.text_anchor())
        self.model_tree.column("streaming", width=120, anchor=theme.text_anchor())
        self.model_tree.pack(fill="x")
        self.model_tree.bind("<<TreeviewSelect>>", lambda _e: self._load_model_form())

        tk.Label(
            body,
            text=i18n.t("model_details_title"),
            bg=C.SURFACE,
            fg=C.TEXT,
            font=theme.f(11, "bold"),
            anchor=theme.text_anchor(),
        ).pack(fill="x", pady=(12, 10))

        self.m_vars = {
            "id": tk.StringVar(),
            "name": tk.StringVar(),
            "streaming": tk.BooleanVar(value=False),
            "stream_url": tk.StringVar(),
        }
        host_id = theme.field(body, i18n.t("lbl_model_id"), i18n.t("hint_model_id"))
        ttk.Entry(host_id, textvariable=self.m_vars["id"]).pack(fill="x")
        host_name = theme.field(body, i18n.t("lbl_display_name"), i18n.t("hint_model_name"))
        ttk.Entry(host_name, textvariable=self.m_vars["name"]).pack(fill="x")

        ttk.Checkbutton(
            body, text=i18n.t("chk_streaming_support"), variable=self.m_vars["streaming"]
        ).pack(anchor=theme.text_anchor(), pady=(0, 4))
        theme.hint_label(body, i18n.t("hint_streaming"), wraplength=640).pack(fill="x", pady=(0, 8))

        host_stream = theme.field(body, i18n.t("lbl_stream_url"), i18n.t("hint_stream_url"))
        ttk.Entry(host_stream, textvariable=self.m_vars["stream_url"]).pack(fill="x")

        actions = tk.Frame(body, bg=C.SURFACE)
        actions.pack(fill="x", pady=(4, 0))
        PrimaryButton(actions, text=i18n.t("btn_save_model"), command=self._save_model).pack(
            side=theme.lead_side()
        )
        DangerButton(actions, text=i18n.t("btn_delete_model"), command=self._delete_model).pack(
            side=theme.lead_side(), padx=theme.after_pad(8)
        )

    def _current_model_provider(self) -> Optional[Dict[str, Any]]:
        prov = self._selected_provider()
        if prov:
            return prov
        names = self._provider_names()
        if len(names) == 1:
            return self._provider_by_name(names[0])
        return None

    def _refresh_models_tree(self) -> None:
        for item in self.model_tree.get_children():
            self.model_tree.delete(item)
        prov = self._current_model_provider()
        if not prov:
            self._model_for_label.configure(text=i18n.t("hint_select_provider"))
            return
        self._model_for_label.configure(text=str(prov.get("name", prov.get("id", ""))))
        editing = self._editing_model
        for model in prov.get("models", []):
            mid = str(model.get("id", ""))
            self.model_tree.insert(
                "", "end", iid=mid, text=mid,
                values=(i18n.t("yes") if model.get("streaming") else i18n.t("no"),),
            )
        if editing and self.model_tree.exists(editing):
            self.model_tree.selection_set(editing)
            self.model_tree.see(editing)

    def _load_model_form(self) -> None:
        prov = self._current_model_provider()
        sel = self.model_tree.selection()
        if not prov or not sel:
            return
        mid = str(sel[0])
        for model in prov.get("models", []):
            if str(model.get("id")) == mid:
                self._editing_model = mid
                self.m_vars["id"].set(str(model.get("id", "")))
                self.m_vars["name"].set(str(model.get("name", "")))
                self.m_vars["streaming"].set(bool(model.get("streaming")))
                self.m_vars["stream_url"].set(str(model.get("stream_url", "")))
                break

    def _save_model(self) -> None:
        prov = self._current_model_provider()
        if not prov:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_select_provider_first"), parent=self.host.win)
            return
        mid = self.m_vars["id"].get().strip()
        if not mid:
            messagebox.showerror(i18n.t("app_name"), i18n.t("err_model_id_required"), parent=self.host.win)
            return
        model = {
            "id": mid,
            "name": self.m_vars["name"].get().strip() or mid,
            "streaming": bool(self.m_vars["streaming"].get()),
            "stream_url": self.m_vars["stream_url"].get().strip(),
        }
        models = prov.setdefault("models", [])
        for i, existing in enumerate(models):
            if str(existing.get("id")) == mid:
                models[i] = model
                break
        else:
            models.append(model)
        if str(self.settings.get("active_provider")) == str(prov.get("id")) and not self.settings.get("active_model"):
            self.settings["active_model"] = mid
        self._editing_model = mid
        self.host._apply()
        self._refresh_models_tree()
        self._refresh_active()
        self.host._hint(i18n.t("hint_model_saved"))

    def _delete_model(self) -> None:
        prov = self._current_model_provider()
        sel = self.model_tree.selection()
        if not prov or not sel:
            self.host._hint(i18n.t("err_model_id_required"), ok=False)
            return
        mid = str(sel[0])
        if not messagebox.askyesno(
            i18n.t("app_name"), i18n.t("confirm_delete_model", mid), parent=self.host.win
        ):
            return
        prov["models"] = [m for m in prov.get("models", []) if str(m.get("id")) != mid]
        if (
            str(self.settings.get("active_provider")) == str(prov.get("id"))
            and str(self.settings.get("active_model")) == mid
        ):
            self.settings["active_model"] = str(prov["models"][0]["id"]) if prov.get("models") else ""
        self._editing_model = None
        self._clear_model_form()
        self.host._apply()
        self._refresh_models_tree()
        self._refresh_active()
        self.host._hint(i18n.t("hint_model_saved"))

    # ---------------------------------------------------------------- refresh
    def refresh_all(self) -> None:
        self._refresh_provider_tree()
        if self._editing_provider is None:
            prov = self._selected_provider()
            if prov:
                self._editing_provider = str(prov.get("id"))
        self._refresh_active()
        self._refresh_models_tree()

    def on_show(self) -> None:
        self.refresh_all()
