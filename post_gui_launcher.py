#!/usr/bin/env python3
"""
Post.edu launcher with FAFSA-style sectioned GUI using only built-in tkinter.
No external GUI dependencies required.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import concurrent.futures
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
import requests
import gspread
from google.oauth2.service_account import Credentials as GoogleCredentials
import google_auth_httplib2
import httplib2
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass


PROJECT_DIR = Path(__file__).parent
CONFIG_FILE = PROJECT_DIR / "config_post.txt"
BOT_SCRIPT = PROJECT_DIR / "apply_post_playwright.py"
SERVICE_ACCOUNT_FILE = PROJECT_DIR / "sele2025-94518f19ee42.json"
SAVED_SHEETS_FILE = PROJECT_DIR / "saved_sheets.json"

BG = "#0f1116"
CARD = "#171b24"
TEXT = "#e9edf5"
MUTED = "#98a2b3"
ACCENT = "#4f8cff"
SUCCESS = "#47c987"
DANGER = "#d9534f"

BACHELOR_PROGRAMS = [
    "Accounting",
    "Biology",
    "Business Administration",
    "Business Intelligence and Analytics",
    "Child Studies",
    "Communication and Media Studies",
    "Computer Information Systems",
    "Computer Science",
    "Criminal Justice",
    "Data Science",
    "Early Childhood Education",
    "Entrepreneurship",
    "Finance",
    "Gaming and Esports Management",
    "Human Resource Management",
    "Human Services",
    "Legal Studies",
    "Management",
    "Marketing",
    "Psychology",
    "Sport Management",
]


class Httplib2Response:
    def __init__(self, httplib2_resp, content):
        self.status_code = httplib2_resp.status
        self._content = content if isinstance(content, bytes) else content.encode("utf-8")
        self.headers = dict(httplib2_resp)
        self.ok = 200 <= self.status_code < 300

    @property
    def text(self):
        return self._content.decode("utf-8", errors="replace")

    @property
    def content(self):
        return self._content

    def json(self, **kwargs):
        return json.loads(self._content)

    def raise_for_status(self):
        if not self.ok:
            raise Exception(f"HTTP {self.status_code}")


class Httplib2Session:
    def __init__(self, credentials):
        self.credentials = credentials
        self._http = google_auth_httplib2.AuthorizedHttp(
            credentials,
            http=httplib2.Http(disable_ssl_certificate_validation=True),
        )

    def request(self, method, url, json=None, params=None, data=None, files=None, headers=None, timeout=None, **kwargs):
        if params:
            from urllib.parse import urlencode

            clean_params = {k: v for k, v in params.items() if v is not None}
            if clean_params:
                url = url + ("&" if "?" in url else "?") + urlencode(clean_params)

        body = None
        if json is not None:
            import json as json_mod

            body = json_mod.dumps(json)
            headers = headers or {}
            headers["Content-Type"] = "application/json"
        elif data is not None:
            body = data

        resp, content = self._http.request(url, method=method.upper(), body=body, headers=headers)
        return Httplib2Response(resp, content)

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)

    def put(self, url, **kwargs):
        return self.request("PUT", url, **kwargs)

    def patch(self, url, **kwargs):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url, **kwargs):
        return self.request("DELETE", url, **kwargs)


def create_gspread_client(service_account_file: Path) -> gspread.Client:
    scopes = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = GoogleCredentials.from_service_account_file(str(service_account_file), scopes=scopes)
    creds = creds.with_always_use_jwt_access(True)
    session = Httplib2Session(creds)
    return gspread.Client(auth=creds, session=session, http_client=gspread.http_client.HTTPClient)


def read_config() -> dict[str, str]:
    config: dict[str, str] = {}
    if not CONFIG_FILE.exists():
        return config
    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config


def write_config_value(key: str, value: str) -> None:
    if not CONFIG_FILE.exists():
        return

    lines = CONFIG_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    updated = False
    out: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            existing_key = stripped.split("=", 1)[0].strip()
            if existing_key == key:
                out.append(f"{key}={value}\n")
                updated = True
            else:
                out.append(line)
        else:
            out.append(line)

    if not updated:
        out.append(f"{key}={value}\n")

    CONFIG_FILE.write_text("".join(out), encoding="utf-8")


class PostLauncherGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Post University Bot Launcher")
        self.root.geometry("1120x860")
        self.root.configure(bg=BG)

        self.process: subprocess.Popen[str] | None = None
        self.is_running = False
        self.is_testing = False

        self.selected_sheet_id: str | None = None
        self.selected_sheet_name: str | None = None
        self.saved_sheets: list[dict[str, str]] = []
        self.sheet_selection_var = tk.StringVar(value="")

        self.start_row_var = tk.StringVar(value="33")
        self.end_row_var = tk.StringVar(value="33")
        self.profile_var = tk.StringVar(value="Random from pool")
        self.randomize_var = tk.BooleanVar(value=True)
        self.course_random_var = tk.BooleanVar(value=True)

        self.stealth_var = tk.BooleanVar(value=True)
        self.human_var = tk.BooleanVar(value=True)
        self.proxy_var = tk.BooleanVar(value=False)
        self.degree_mode_var = tk.StringVar(value="bachelors")
        self.status_var = tk.StringVar(value="Ready")

        self.profile_values: list[str] = ["Random from pool"]
        self.program_vars: dict[str, tk.BooleanVar] = {}

        self._configure_style()
        self._build_ui()
        self._load_config_to_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure("Card.TLabelframe", background=CARD, foreground=TEXT, bordercolor="#293042")
        style.configure("Card.TLabelframe.Label", background=CARD, foreground=TEXT, font=("Segoe UI", 12, "bold"))
        style.configure("Dark.TLabel", background=CARD, foreground=TEXT)
        style.configure("Muted.TLabel", background=CARD, foreground=MUTED)
        style.configure("Dark.TCheckbutton", background=CARD, foreground=TEXT)
        style.map("Dark.TCheckbutton", background=[("active", CARD)])

    def _card(self, parent: tk.Widget, title: str, subtitle: str) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text=title, style="Card.TLabelframe")
        frame.pack(fill="x", padx=8, pady=8)
        sub = ttk.Label(frame, text=subtitle, style="Muted.TLabel")
        sub.pack(anchor="w", padx=12, pady=(6, 8))
        return frame

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg="#0b0e14", height=92)
        header.pack(fill="x")

        tk.Label(
            header,
            text="POST UNIVERSITY BOT LAUNCHER",
            bg="#0b0e14",
            fg=TEXT,
            font=("Segoe UI", 24, "bold"),
        ).pack(anchor="w", padx=18, pady=(14, 0))

        tk.Label(
            header,
            text="FAFSA-style launcher customized for post.edu automation",
            bg="#0b0e14",
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(anchor="w", padx=18, pady=(2, 12))

        # Scrollable body so lower sections (Launch buttons) are always accessible.
        body_container = tk.Frame(self.root, bg=BG)
        body_container.pack(fill="both", expand=True, padx=10, pady=10)

        canvas = tk.Canvas(body_container, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(body_container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        body = tk.Frame(canvas, bg=BG)
        window_id = canvas.create_window((0, 0), window=body, anchor="nw")

        def _on_body_configure(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(event):
            canvas.itemconfigure(window_id, width=event.width)

        body.bind("<Configure>", _on_body_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.root.bind_all("<MouseWheel>", _on_mousewheel)

        self._build_step_sheet_selection(body)
        self._build_step_rows(body)
        self._build_step_profile(body)
        self._build_step_runtime(body)
        self._build_step_programs(body)
        self._build_actions(body)
        self._build_logs(body)

    def _build_step_sheet_selection(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Step 1: Select Google Sheet", "Choose the saved Google Sheet containing FAFSA data.")

        self.sheets_list_frame = tk.Frame(
            frame,
            bg="#0f141d",
            highlightthickness=1,
            highlightbackground="#293042",
        )
        self.sheets_list_frame.pack(fill="x", padx=12, pady=(0, 10))

        self.sheets_list_inner = tk.Frame(self.sheets_list_frame, bg="#0f141d")
        self.sheets_list_inner.pack(fill="x", padx=8, pady=8)

        btn_row = tk.Frame(frame, bg=CARD)
        btn_row.pack(fill="x", padx=12, pady=(0, 10))

        tk.Button(
            btn_row,
            text="Select Sheet",
            bg=ACCENT,
            fg="white",
            activebackground="#3d77dd",
            relief="flat",
            padx=14,
            pady=7,
            command=self.on_sheet_select,
        ).pack(side="left")

        tk.Button(
            btn_row,
            text="Add New Sheet",
            bg=SUCCESS,
            fg="white",
            activebackground="#2fab72",
            relief="flat",
            padx=14,
            pady=7,
            command=self.add_new_sheet,
        ).pack(side="left", padx=(8, 0))

        tk.Button(
            btn_row,
            text="Remove Selected",
            bg=DANGER,
            fg="white",
            activebackground="#bc4441",
            relief="flat",
            padx=14,
            pady=7,
            command=self.remove_selected_sheet,
        ).pack(side="left", padx=(8, 0))

        self.selected_sheet_label = tk.Label(
            frame,
            text="No sheet selected",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 10, "italic"),
        )
        self.selected_sheet_label.pack(anchor="w", padx=12, pady=(0, 12))

    def _build_step_rows(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Step 2: Row Range", "Select the spreadsheet rows to process.")

        row = tk.Frame(frame, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 12))

        ttk.Label(row, text="Start Row", style="Dark.TLabel").pack(side="left")
        ttk.Entry(row, textvariable=self.start_row_var, width=12).pack(side="left", padx=(8, 14))

        ttk.Label(row, text="End Row", style="Dark.TLabel").pack(side="left")
        ttk.Entry(row, textvariable=self.end_row_var, width=12).pack(side="left", padx=(8, 14))

        ttk.Button(row, text="Save Rows", command=self.save_rows_to_config).pack(side="left")
        ttk.Button(row, text="Open config_post.txt", command=self.open_config).pack(side="left", padx=(8, 0))

    def _build_step_profile(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Step 3: AdsPower Profile", "Choose a fixed profile or random from profile pool.")

        row = tk.Frame(frame, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 12))

        self.profile_combo = ttk.Combobox(row, textvariable=self.profile_var, width=50, state="readonly")
        self.profile_combo.pack(side="left")

        ttk.Checkbutton(
            row,
            text="Randomize from ADSPOWER_PROFILE_IDS",
            variable=self.randomize_var,
            style="Dark.TCheckbutton",
            command=self._on_randomize_toggle,
        ).pack(side="left", padx=(14, 0))

    def _build_step_runtime(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Step 4: Runtime Options", "These toggles are saved into config_post.txt before launch.")

        row = tk.Frame(frame, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 12))

        ttk.Checkbutton(row, text="Stealth Enabled", variable=self.stealth_var, style="Dark.TCheckbutton").pack(side="left")
        ttk.Checkbutton(row, text="Humanization Enabled", variable=self.human_var, style="Dark.TCheckbutton").pack(
            side="left", padx=(16, 0)
        )
        ttk.Checkbutton(row, text="Proxy Enabled", variable=self.proxy_var, style="Dark.TCheckbutton").pack(
            side="left", padx=(16, 0)
        )

    def _build_step_programs(self, parent: tk.Widget) -> None:
        frame = self._card(
            parent,
            "Step 5: Degree + Course Selection",
            "Choose degree type and program list, or keep random behavior.",
        )

        degree_row = tk.Frame(frame, bg=CARD)
        degree_row.pack(fill="x", padx=12, pady=(0, 8))

        ttk.Label(degree_row, text="Degree Type", style="Dark.TLabel").pack(side="left")
        self.degree_combo = ttk.Combobox(
            degree_row,
            textvariable=self.degree_mode_var,
            width=20,
            state="readonly",
            values=["bachelors", "undergraduate", "random"],
        )
        self.degree_combo.pack(side="left", padx=(8, 20))

        ttk.Checkbutton(
            degree_row,
            text="Random course from selected list",
            variable=self.course_random_var,
            style="Dark.TCheckbutton",
        ).pack(side="left")

        list_row = tk.Frame(frame, bg=CARD)
        list_row.pack(fill="both", expand=True, padx=12, pady=(4, 8))

        checkbox_panel = tk.Frame(list_row, bg="#0f141d", highlightthickness=1, highlightbackground="#293042")
        checkbox_panel.pack(side="left", fill="both", expand=True)

        cols = 3
        for idx, program in enumerate(BACHELOR_PROGRAMS):
            var = tk.BooleanVar(value=False)
            self.program_vars[program] = var
            r, c = divmod(idx, cols)
            cb = tk.Checkbutton(
                checkbox_panel,
                text=program,
                variable=var,
                bg="#0f141d",
                fg=TEXT,
                activebackground="#0f141d",
                activeforeground=TEXT,
                selectcolor="#0f141d",
                anchor="w",
                font=("Segoe UI", 10),
            )
            cb.grid(row=r, column=c, sticky="w", padx=8, pady=4)

        control_col = tk.Frame(list_row, bg=CARD)
        control_col.pack(side="left", fill="y", padx=(10, 0))

        ttk.Button(control_col, text="Select All", command=self._select_all_programs).pack(fill="x")
        ttk.Button(control_col, text="Clear", command=self._clear_programs).pack(fill="x", pady=(6, 0))
        ttk.Button(control_col, text="Select Random 5", command=self._select_random_five).pack(fill="x", pady=(6, 0))

    def _build_actions(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Step 6: Launch", "Start and monitor the bot from this window.")

        row = tk.Frame(frame, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 12))

        self.start_btn = tk.Button(
            row,
            text="Start Post Bot",
            bg=ACCENT,
            fg="white",
            activebackground="#3d77dd",
            relief="flat",
            padx=16,
            pady=7,
            command=self.start_bot,
        )
        self.start_btn.pack(side="left")

        self.test_btn = tk.Button(
            row,
            text="Connectivity Test",
            bg="#2a354a",
            fg="white",
            activebackground="#223045",
            relief="flat",
            padx=16,
            pady=7,
            command=self.run_connectivity_test,
        )
        self.test_btn.pack(side="left", padx=(8, 0))

        self.stop_btn = tk.Button(
            row,
            text="Stop",
            bg=DANGER,
            fg="white",
            activebackground="#bc4441",
            relief="flat",
            padx=16,
            pady=7,
            state="disabled",
            command=self.stop_bot,
        )
        self.stop_btn.pack(side="left", padx=(8, 0))

        ttk.Button(row, text="Clear Logs", command=self.clear_logs).pack(side="left", padx=(8, 0))

        ttk.Label(row, text="Status:", style="Dark.TLabel").pack(side="left", padx=(24, 0))
        self.status_label = tk.Label(row, textvariable=self.status_var, bg=CARD, fg=SUCCESS, font=("Segoe UI", 10, "bold"))
        self.status_label.pack(side="left", padx=(6, 0))

    def _build_logs(self, parent: tk.Widget) -> None:
        frame = self._card(parent, "Live Logs", "Runtime output from apply_post_playwright.py")
        self.log_box = ScrolledText(
            frame,
            height=16,
            wrap="word",
            bg="#0f141d",
            fg="#d8deea",
            insertbackground="#d8deea",
            font=("Consolas", 10),
            relief="flat",
        )
        self.log_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _load_config_to_ui(self) -> None:
        cfg = read_config()

        self.refresh_sheet_list_ui(preserve_selection=False)
        cfg_sheet_id = cfg.get("SHEET_ID", "").strip()
        cfg_sheet_name = cfg.get("SHEET_NAME", "").strip()

        if cfg_sheet_id:
            matching_index = next(
                (idx for idx, sheet in enumerate(self.saved_sheets) if sheet.get("id", "").strip() == cfg_sheet_id),
                None,
            )
            if matching_index is not None:
                self.sheet_selection_var.set(str(matching_index))
                self.selected_sheet_id = cfg_sheet_id
                self.selected_sheet_name = self.saved_sheets[matching_index].get("name", cfg_sheet_name)
                self.selected_sheet_label.configure(
                    text=f"Selected: {self.selected_sheet_name}",
                    fg=SUCCESS,
                    font=("Segoe UI", 10, "bold"),
                )
            else:
                self.selected_sheet_id = cfg_sheet_id
                self.selected_sheet_name = cfg_sheet_name or "Configured sheet"
                self.selected_sheet_label.configure(
                    text=f"Configured in config: {self.selected_sheet_name}",
                    fg=MUTED,
                    font=("Segoe UI", 10, "italic"),
                )

        self.start_row_var.set(cfg.get("START_ROW", "33"))
        self.end_row_var.set(cfg.get("END_ROW", "33"))

        self.stealth_var.set(cfg.get("STEALTH_ENABLED", "true").lower() == "true")
        self.human_var.set(cfg.get("HUMANIZATION_ENABLED", "true").lower() == "true")
        self.proxy_var.set(cfg.get("PROXY_ENABLED", "false").lower() == "true")
        self.course_random_var.set(cfg.get("RANDOMIZE_PROGRAM", "true").lower() == "true")
        self.degree_mode_var.set(cfg.get("DEGREE_MODE", "bachelors").strip().lower() or "bachelors")

        pool = [p.strip() for p in cfg.get("ADSPOWER_PROFILE_IDS", "").split(",") if p.strip()]
        fixed = cfg.get("ADSPOWER_PROFILE_ID", "").strip()
        self.profile_values = ["Random from pool"] + pool

        self.profile_combo["values"] = self.profile_values
        if fixed and fixed in self.profile_values:
            self.profile_var.set(fixed)
            self.randomize_var.set(False)
        else:
            self.profile_var.set("Random from pool")
            self.randomize_var.set(True)

        # Program checkbox/list selections
        configured = [p.strip() for p in cfg.get("SELECTED_PROGRAMS", "").split(",") if p.strip()]
        configured_set = {p.lower() for p in configured}
        for name, var in self.program_vars.items():
            var.set(name.lower() in configured_set)

        self._on_randomize_toggle()

    def _get_selected_programs(self) -> list[str]:
        return [name for name, var in self.program_vars.items() if var.get()]

    def _select_all_programs(self) -> None:
        for var in self.program_vars.values():
            var.set(True)

    def _clear_programs(self) -> None:
        for var in self.program_vars.values():
            var.set(False)

    def _select_random_five(self) -> None:
        import random as _random

        for var in self.program_vars.values():
            var.set(False)
        count = min(5, len(BACHELOR_PROGRAMS))
        picks = _random.sample(BACHELOR_PROGRAMS, k=count)
        for name in picks:
            self.program_vars[name].set(True)

    def _validate_rows(self) -> tuple[int, int] | None:
        start_raw = self.start_row_var.get().strip()
        end_raw = self.end_row_var.get().strip()
        if not start_raw.isdigit() or not end_raw.isdigit():
            messagebox.showerror("Invalid Input", "Start Row and End Row must be positive integers.")
            return None
        start_row, end_row = int(start_raw), int(end_raw)
        if start_row < 1 or end_row < 1:
            messagebox.showerror("Invalid Input", "Rows must be 1 or greater.")
            return None
        if end_row < start_row:
            messagebox.showerror("Invalid Input", "End Row must be greater than or equal to Start Row.")
            return None
        return start_row, end_row

    def _on_randomize_toggle(self) -> None:
        if self.randomize_var.get():
            self.profile_var.set("Random from pool")
            self.profile_combo.configure(state="disabled")
        else:
            self.profile_combo.configure(state="readonly")

    def _append_log(self, text: str) -> None:
        self.log_box.insert("end", text)
        self.log_box.see("end")

    def save_rows_to_config(self) -> None:
        rows = self._validate_rows()
        if not rows:
            return
        start_row, end_row = rows
        write_config_value("START_ROW", str(start_row))
        write_config_value("END_ROW", str(end_row))
        self.status_var.set(f"Saved rows {start_row} to {end_row}")

    def open_config(self) -> None:
        if not CONFIG_FILE.exists():
            messagebox.showerror("Missing File", "config_post.txt not found.")
            return
        if os.name == "nt":
            os.startfile(str(CONFIG_FILE))  # type: ignore[attr-defined]
        else:
            subprocess.run(["xdg-open", str(CONFIG_FILE)], check=False)

    def _persist_runtime_config(self, start_row: int, end_row: int) -> None:
        if self.selected_sheet_id:
            write_config_value("SHEET_ID", self.selected_sheet_id)

        write_config_value("START_ROW", str(start_row))
        write_config_value("END_ROW", str(end_row))
        write_config_value("STEALTH_ENABLED", "true" if self.stealth_var.get() else "false")
        write_config_value("HUMANIZATION_ENABLED", "true" if self.human_var.get() else "false")
        write_config_value("PROXY_ENABLED", "true" if self.proxy_var.get() else "false")
        write_config_value("DEGREE_MODE", self.degree_mode_var.get().strip().lower())
        write_config_value("RANDOMIZE_PROGRAM", "true" if self.course_random_var.get() else "false")

        selected_programs = self._get_selected_programs()
        write_config_value("SELECTED_PROGRAMS", ",".join(selected_programs))

        if self.randomize_var.get() or self.profile_var.get() == "Random from pool":
            write_config_value("ADSPOWER_PROFILE_ID", "")
        else:
            write_config_value("ADSPOWER_PROFILE_ID", self.profile_var.get().strip())

    def start_bot(self) -> None:
        if self.is_running:
            return
        if not BOT_SCRIPT.exists():
            messagebox.showerror("Missing File", "apply_post_playwright.py not found.")
            return
        if not CONFIG_FILE.exists():
            messagebox.showerror("Missing File", "config_post.txt not found.")
            return

        rows = self._validate_rows()
        if not rows:
            return
        start_row, end_row = rows

        if not (self.selected_sheet_id or read_config().get("SHEET_ID", "").strip()):
            messagebox.showerror("Sheet Required", "Select a Google Sheet in Step 1 before launching the bot.")
            return

        selected_programs = self._get_selected_programs()
        if not self.course_random_var.get() and not selected_programs:
            messagebox.showerror(
                "Program Selection Required",
                "You disabled random course mode. Please check at least one course before launch.",
            )
            return

        self._persist_runtime_config(start_row, end_row)

        cmd = [
            sys.executable,
            "-u",
            str(BOT_SCRIPT),
            "--config",
            str(CONFIG_FILE),
            "--start",
            str(start_row),
            "--end",
            str(end_row),
        ]

        self._append_log("\n" + "=" * 90 + "\n")
        self._append_log(f"Starting Post bot for rows {start_row} to {end_row}\n")
        self._append_log("Command: " + " ".join(cmd) + "\n")
        self._append_log("=" * 90 + "\n")

        try:
            self.process = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                universal_newlines=True,
            )
        except Exception as exc:
            messagebox.showerror("Launch Error", f"Failed to start bot:\n{exc}")
            return

        self.is_running = True
        self.status_var.set("Running")
        self.status_label.configure(fg=SUCCESS)
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")

        threading.Thread(target=self._read_output_loop, daemon=True).start()
        self.root.after(600, self._poll_process)

    def run_connectivity_test(self) -> None:
        if self.is_running or self.is_testing:
            return

        self.is_testing = True
        self.test_btn.configure(state="disabled")
        self.status_var.set("Running connectivity tests...")
        self.status_label.configure(fg=TEXT)

        self._append_log("\n" + "=" * 90 + "\n")
        self._append_log("Running connectivity tests...\n")
        self._append_log("=" * 90 + "\n")

        threading.Thread(target=self._connectivity_test_worker, daemon=True).start()

    def _connectivity_test_worker(self) -> None:
        cfg = read_config()
        adspower_url = cfg.get("ADSPOWER_API_URL", "http://127.0.0.1:50325").rstrip("/")
        sheet_id = cfg.get("SHEET_ID", "").strip()

        results: list[tuple[str, bool, str]] = []

        # Test 1: AdsPower API
        try:
            resp = requests.get(f"{adspower_url}/api/v1/browser/start", timeout=5)
            ok = resp.status_code < 500
            details = f"HTTP {resp.status_code}"
            results.append(("AdsPower API", ok, details))
        except Exception as e:
            results.append(("AdsPower API", False, str(e)))

        # Test 2: Google Sheets auth/open (direct attempt)
        try:
            if not SERVICE_ACCOUNT_FILE.exists():
                raise FileNotFoundError(f"Missing service account file: {SERVICE_ACCOUNT_FILE.name}")
            if not sheet_id:
                raise ValueError("SHEET_ID is empty in config_post.txt")

            def _auth_and_open() -> None:
                gc = create_gspread_client(SERVICE_ACCOUNT_FILE)
                gc.open_by_key(sheet_id)

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                fut = ex.submit(_auth_and_open)
                fut.result(timeout=12)

            results.append(("Google Sheets Auth", True, "Connected and opened spreadsheet"))
        except Exception as e:
            results.append(("Google Sheets Auth", False, str(e)))

        self.root.after(0, self._finish_connectivity_test, results)

    def _finish_connectivity_test(self, results: list[tuple[str, bool, str]]) -> None:
        passed = 0
        for name, ok, details in results:
            state = "PASS" if ok else "FAIL"
            self._append_log(f"[{state}] {name}: {details}\n")
            if ok:
                passed += 1

        self._append_log("-" * 90 + "\n")
        self._append_log(f"Connectivity summary: {passed}/{len(results)} checks passed\n")

        if passed == len(results):
            self.status_var.set("Connectivity OK")
            self.status_label.configure(fg=SUCCESS)
        else:
            self.status_var.set(f"Connectivity issues ({passed}/{len(results)})")
            self.status_label.configure(fg=DANGER)

        self.is_testing = False
        self.test_btn.configure(state="normal")

    def _read_output_loop(self) -> None:
        if not self.process or not self.process.stdout:
            return
        for line in self.process.stdout:
            self.root.after(0, self._append_log, line)

    def _poll_process(self) -> None:
        if not self.is_running or not self.process:
            return
        code = self.process.poll()
        if code is None:
            self.root.after(700, self._poll_process)
            return

        self.is_running = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

        if code == 0:
            self.status_var.set("Completed successfully")
            self.status_label.configure(fg=SUCCESS)
            self._append_log("\nBot completed successfully.\n")
        else:
            self.status_var.set(f"Exited with code {code}")
            self.status_label.configure(fg=DANGER)
            self._append_log(f"\nBot exited with code {code}.\n")

    def stop_bot(self) -> None:
        if not self.process or not self.is_running:
            return
        try:
            self.process.terminate()
        except Exception:
            pass
        self.status_var.set("Stopping...")

    def clear_logs(self) -> None:
        self.log_box.delete("1.0", "end")

    def _extract_sheet_id(self, value: str) -> str:
        value = value.strip()
        if not value:
            return ""
        if "/spreadsheets/d/" in value:
            match = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", value)
            if match:
                return match.group(1)
        if "/d/" in value:
            return value.split("/d/", 1)[1].split("/", 1)[0].strip()
        return value

    def load_saved_sheets(self) -> list[dict[str, str]]:
        try:
            raw = json.loads(SAVED_SHEETS_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return [{"name": str(name), "id": str(sheet_id)} for name, sheet_id in raw.items()]
            if isinstance(raw, list):
                out: list[dict[str, str]] = []
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("name", "")).strip()
                    sheet_id = str(item.get("id", "")).strip()
                    if name and sheet_id:
                        out.append({"name": name, "id": sheet_id})
                return out
        except FileNotFoundError:
            return []
        except Exception:
            return []
        return []

    def save_sheets(self, sheets: list[dict[str, str]]) -> None:
        data = {sheet["name"]: sheet["id"] for sheet in sheets}
        SAVED_SHEETS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def refresh_sheet_list_ui(self, preserve_selection: bool = True) -> None:
        previous_selection = self.sheet_selection_var.get() if preserve_selection else ""
        self.saved_sheets = self.load_saved_sheets()

        for widget in self.sheets_list_inner.winfo_children():
            widget.destroy()

        for idx, sheet in enumerate(self.saved_sheets):
            sheet_name = sheet.get("name", "Unnamed")
            sheet_id = sheet.get("id", "")
            display_text = f"{idx + 1}. {sheet_name} ({sheet_id[:8]}...)"
            radio = tk.Radiobutton(
                self.sheets_list_inner,
                text=display_text,
                variable=self.sheet_selection_var,
                value=str(idx),
                bg="#0f141d",
                fg=TEXT,
                activebackground="#0f141d",
                activeforeground=TEXT,
                selectcolor="#0f141d",
                anchor="w",
                font=("Segoe UI", 11),
            )
            radio.pack(anchor="w", pady=4, padx=4)

        if not self.saved_sheets:
            tk.Label(
                self.sheets_list_inner,
                text="No saved sheets yet. Click Add New Sheet.",
                bg="#0f141d",
                fg=MUTED,
                font=("Segoe UI", 10, "italic"),
            ).pack(anchor="w", pady=4, padx=4)
            self.sheet_selection_var.set("")
            self.selected_sheet_id = None
            self.selected_sheet_name = None
            self.selected_sheet_label.configure(
                text="No sheet selected",
                fg=MUTED,
                font=("Segoe UI", 10, "italic"),
            )
            return

        if previous_selection and previous_selection.isdigit():
            prev_idx = int(previous_selection)
            if 0 <= prev_idx < len(self.saved_sheets):
                self.sheet_selection_var.set(previous_selection)
                return
        self.sheet_selection_var.set("")

    def remove_selected_sheet(self) -> None:
        selected_idx = self.sheet_selection_var.get()
        if not selected_idx or not selected_idx.isdigit():
            messagebox.showwarning("No Selection", "Select a sheet to remove.")
            return

        idx = int(selected_idx)
        if idx < 0 or idx >= len(self.saved_sheets):
            messagebox.showwarning("Invalid Selection", "Please select a valid sheet.")
            return

        sheet = self.saved_sheets[idx]
        if not messagebox.askyesno(
            "Remove Sheet",
            f"Remove '{sheet['name']}' from saved sheets?\n\nThis only removes it from this launcher list.",
        ):
            return

        updated = [s for i, s in enumerate(self.saved_sheets) if i != idx]
        self.save_sheets(updated)

        if self.selected_sheet_id == sheet.get("id"):
            self.selected_sheet_id = None
            self.selected_sheet_name = None
            self.selected_sheet_label.configure(
                text="No sheet selected",
                fg=MUTED,
                font=("Segoe UI", 10, "italic"),
            )

        self.refresh_sheet_list_ui(preserve_selection=False)
        self.status_var.set(f"Removed sheet: {sheet['name']}")

    def on_sheet_select(self) -> None:
        selected_idx = self.sheet_selection_var.get()
        if not selected_idx or not selected_idx.isdigit():
            messagebox.showwarning("No Selection", "Please select a sheet from the list.")
            return

        idx = int(selected_idx)
        if idx < 0 or idx >= len(self.saved_sheets):
            messagebox.showwarning("Invalid Selection", "Please select a valid sheet from the list.")
            self.refresh_sheet_list_ui(preserve_selection=False)
            return

        sheet = self.saved_sheets[idx]
        self.selected_sheet_id = sheet["id"]
        self.selected_sheet_name = sheet["name"]

        write_config_value("SHEET_ID", self.selected_sheet_id)

        # SHEET_NAME in config_post.txt is a worksheet tab name, not the spreadsheet label.
        cfg_sheet_name = read_config().get("SHEET_NAME", "").strip()
        resolved_tab = self._resolve_valid_worksheet_name(self.selected_sheet_id, cfg_sheet_name)
        if resolved_tab:
            write_config_value("SHEET_NAME", resolved_tab)

        self.selected_sheet_label.configure(
            text=f"Selected: {self.selected_sheet_name}",
            fg=SUCCESS,
            font=("Segoe UI", 10, "bold"),
        )
        if resolved_tab and resolved_tab != cfg_sheet_name:
            self.status_var.set(f"Sheet selected: {self.selected_sheet_name} (tab: {resolved_tab})")
        else:
            self.status_var.set(f"Sheet selected: {self.selected_sheet_name}")

    def _resolve_valid_worksheet_name(self, sheet_id: str, preferred_tab: str) -> str:
        try:
            gc = create_gspread_client(SERVICE_ACCOUNT_FILE)
            spreadsheet = gc.open_by_key(sheet_id)
            worksheets = spreadsheet.worksheets()
            titles = [ws.title for ws in worksheets]
            if preferred_tab and preferred_tab in titles:
                return preferred_tab
            if "Bot - Post" in titles:
                return "Bot - Post"
            if titles:
                return titles[0]
        except Exception:
            return preferred_tab
        return preferred_tab

    def add_new_sheet(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Add New Sheet")
        dialog.geometry("520x260")
        dialog.configure(bg=CARD)
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="Add Google Sheet", bg=CARD, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(pady=(16, 12))

        tk.Label(dialog, text="Sheet name:", bg=CARD, fg=TEXT, font=("Segoe UI", 10)).pack(anchor="w", padx=24)
        name_entry = tk.Entry(dialog, width=60)
        name_entry.pack(padx=24, pady=(4, 10))

        tk.Label(dialog, text="Spreadsheet URL or ID:", bg=CARD, fg=TEXT, font=("Segoe UI", 10)).pack(anchor="w", padx=24)
        url_entry = tk.Entry(dialog, width=60)
        url_entry.pack(padx=24, pady=(4, 14))

        def _save_sheet() -> None:
            name = name_entry.get().strip()
            value = url_entry.get().strip()

            if not name:
                messagebox.showwarning("Invalid Input", "Please enter a sheet name.", parent=dialog)
                return
            if not value:
                messagebox.showwarning("Invalid Input", "Please enter a spreadsheet URL or ID.", parent=dialog)
                return

            sheet_id = self._extract_sheet_id(value)
            if not sheet_id:
                messagebox.showwarning("Invalid Input", "Could not parse a spreadsheet ID.", parent=dialog)
                return

            sheets = self.load_saved_sheets()
            if any(str(s.get("id", "")).strip() == sheet_id for s in sheets):
                messagebox.showwarning("Duplicate", "This sheet is already in your list.", parent=dialog)
                return

            sheets.append({"name": name, "id": sheet_id})
            self.save_sheets(sheets)
            dialog.destroy()

            self.refresh_sheet_list_ui(preserve_selection=False)
            self.status_var.set(f"Added sheet: {name}")

        button_row = tk.Frame(dialog, bg=CARD)
        button_row.pack(pady=(0, 10))

        tk.Button(
            button_row,
            text="Cancel",
            command=dialog.destroy,
            bg="#465063",
            fg="white",
            activebackground="#3a4352",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="left", padx=6)

        tk.Button(
            button_row,
            text="Add Sheet",
            command=_save_sheet,
            bg=SUCCESS,
            fg="white",
            activebackground="#2fab72",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="left", padx=6)

    def on_close(self) -> None:
        if self.is_running and self.process:
            if not messagebox.askyesno("Exit", "Bot is running. Stop and exit?"):
                return
            try:
                self.process.terminate()
            except Exception:
                pass
        self.root.destroy()


def main() -> int:
    root = tk.Tk()
    PostLauncherGUI(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
