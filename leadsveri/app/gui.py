"""LeadsVeri desktop app — GUI layer (customtkinter + tkinterdnd2)."""

from __future__ import annotations

import asyncio
import os
import queue
import subprocess
import threading
from pathlib import Path

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

from . import core
from . import theme as th

APP_TITLE = "LeadsVeri"
APP_VERSION = "v0.1 Beta"

SPEED_PRESETS = {"Safe": 15, "Normal": 40, "Fast": 80}

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _font(size=14, weight="normal"):
    return ctk.CTkFont(family=th.FONT_FAMILY, size=size, weight=weight)


class Modal(ctk.CTkToplevel):
    """A small themed popup for errors / confirmations."""

    def __init__(self, parent, title, message, kind="error"):
        super().__init__(parent)
        self.title(title)
        self.configure(fg_color=th.BG_PANEL)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        accent = th.DANGER if kind == "error" else th.ACCENT
        icon = "⚠" if kind == "error" else "ℹ"

        ctk.CTkLabel(self, text=icon, font=_font(30), text_color=accent).pack(pady=(24, 6))
        ctk.CTkLabel(
            self, text=title, font=_font(16, "bold"), text_color=th.TEXT_PRIMARY
        ).pack(pady=(0, 8), padx=30)
        ctk.CTkLabel(
            self, text=message, font=_font(12), text_color=th.TEXT_SECONDARY,
            wraplength=340, justify="center",
        ).pack(pady=(0, 20), padx=30)
        ctk.CTkButton(
            self, text="OK", command=self.destroy, width=100, corner_radius=10,
            fg_color=accent, hover_color=th.ACCENT_HOVER, font=_font(13, "bold"),
        ).pack(pady=(0, 24))

        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        self.geometry(f"+{px + (pw - w) // 2}+{py + (ph - h) // 3}")


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)

        ctk.set_appearance_mode("dark")

        self.title(f"{APP_TITLE} {APP_VERSION}")
        self.geometry("980x720")
        self.minsize(860, 640)
        self.configure(fg_color=th.BG_ROOT)

        icon_path = ASSETS_DIR / "icon.ico"
        if icon_path.exists():
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        self.selected_path: str | None = None
        self.email_col = None
        self.website_col = None
        self.row_count = 0

        self.scan_queue: queue.Queue = queue.Queue()
        self.cancel_event = threading.Event()
        self.poll_job = None
        self.dots_job = None
        self._dots_state = 0

        self._build_layout()
        self._center_on_screen()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _center_on_screen(self):
        self.update_idletasks()
        w, h = 980, 720
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")

    def _build_layout(self):
        outer = ctk.CTkFrame(self, fg_color=th.BG_ROOT)
        outer.pack(fill="both", expand=True, padx=28, pady=22)

        self._build_header(outer)

        self.content = ctk.CTkFrame(outer, fg_color=th.BG_ROOT)
        self.content.pack(fill="both", expand=True, pady=(18, 0))

        self.setup_frame = ctk.CTkFrame(self.content, fg_color=th.BG_ROOT)
        self.progress_frame = ctk.CTkFrame(self.content, fg_color=th.BG_ROOT)
        self.done_frame = ctk.CTkFrame(self.content, fg_color=th.BG_ROOT)

        self._build_setup_frame()
        self._build_progress_frame()
        self._build_done_frame()

        self.setup_frame.pack(fill="both", expand=True)

        footer = ctk.CTkLabel(
            outer,
            text=f"LeadsVeri {APP_VERSION} — Free during beta · Built for cold outreach teams",
            font=_font(11),
            text_color=th.TEXT_MUTED,
        )
        footer.pack(pady=(14, 0))

    def _build_header(self, parent):
        header = ctk.CTkFrame(parent, fg_color=th.BG_ROOT)
        header.pack(fill="x")

        title_row = ctk.CTkFrame(header, fg_color=th.BG_ROOT)
        title_row.pack(anchor="w")

        ctk.CTkLabel(title_row, text="Leads", font=_font(26, "bold"), text_color=th.TEXT_PRIMARY).pack(side="left")
        ctk.CTkLabel(title_row, text="Veri", font=_font(26, "bold"), text_color=th.ACCENT).pack(side="left")

        ctk.CTkLabel(
            title_row, text=f"  {APP_VERSION}", font=_font(12, "bold"),
            text_color=th.WARNING, fg_color=th.WARNING_BG, corner_radius=10,
        ).pack(side="left", padx=(12, 0), ipadx=8, ipady=3)

        ctk.CTkLabel(
            header,
            text="Verify your leads before you spend time cold calling or cold emailing them.",
            font=_font(13), text_color=th.TEXT_SECONDARY,
        ).pack(anchor="w", pady=(4, 0))

    # ------------------------------------------------------------------
    # Setup screen
    # ------------------------------------------------------------------

    def _build_setup_frame(self):
        f = self.setup_frame

        self.drop_zone = ctk.CTkFrame(
            f, fg_color=th.BG_PANEL, corner_radius=18,
            border_width=2, border_color=th.BORDER, height=230,
        )
        self.drop_zone.pack(fill="x", pady=(4, 0))
        self.drop_zone.pack_propagate(False)

        self.drop_inner = ctk.CTkFrame(self.drop_zone, fg_color="transparent")
        self.drop_inner.place(relx=0.5, rely=0.5, anchor="center")

        self.drop_icon = ctk.CTkLabel(self.drop_inner, text="🗂", font=_font(42))
        self.drop_icon.pack()

        self.drop_title = ctk.CTkLabel(
            self.drop_inner, text="Drag & drop your Excel file here",
            font=_font(17, "bold"), text_color=th.TEXT_PRIMARY,
        )
        self.drop_title.pack(pady=(10, 2))

        self.drop_sub = ctk.CTkLabel(self.drop_inner, text="or", font=_font(12), text_color=th.TEXT_MUTED)
        self.drop_sub.pack()

        self.browse_btn = ctk.CTkButton(
            self.drop_inner, text="Browse File", width=160, height=36, corner_radius=10,
            fg_color=th.BG_CARD_HOVER, hover_color=th.BORDER, text_color=th.TEXT_PRIMARY,
            font=_font(13, "bold"), command=self._browse_file,
        )
        self.browse_btn.pack(pady=(10, 0))

        self.drop_hint = ctk.CTkLabel(
            self.drop_inner,
            text="Supports .xlsx, .xls, .csv  —  needs an Email and/or Website column",
            font=_font(11), text_color=th.TEXT_MUTED,
        )
        self.drop_hint.pack(pady=(10, 0))

        # Drag & drop wiring
        self.drop_zone.drop_target_register(DND_FILES)
        self.drop_zone.dnd_bind("<<Drop>>", self._on_drop)
        self.drop_zone.dnd_bind("<<DropEnter>>", lambda e: self._set_drop_zone_hover(True))
        self.drop_zone.dnd_bind("<<DropLeave>>", lambda e: self._set_drop_zone_hover(False))

        # File info card (shown after a valid file is loaded)
        self.file_card = ctk.CTkFrame(f, fg_color=th.BG_CARD, corner_radius=14)
        self.file_name_label = ctk.CTkLabel(
            self.file_card, text="", font=_font(13, "bold"), text_color=th.TEXT_PRIMARY, anchor="w",
        )
        self.file_name_label.pack(side="left", padx=(16, 4), pady=12)
        self.file_meta_label = ctk.CTkLabel(
            self.file_card, text="", font=_font(11), text_color=th.TEXT_SECONDARY, anchor="w",
        )
        self.file_meta_label.pack(side="left", padx=4, pady=12)
        ctk.CTkButton(
            self.file_card, text="Change File", width=100, height=28, corner_radius=8,
            fg_color=th.BG_CARD_HOVER, hover_color=th.BORDER, text_color=th.TEXT_SECONDARY,
            font=_font(11), command=self._browse_file,
        ).pack(side="right", padx=12, pady=10)

        # Options row
        options = ctk.CTkFrame(f, fg_color="transparent")
        options.pack(fill="x", pady=(20, 0))

        ctk.CTkLabel(options, text="Scan Speed", font=_font(13, "bold"), text_color=th.TEXT_PRIMARY).pack(anchor="w")
        self.speed_selector = ctk.CTkSegmentedButton(
            options, values=list(SPEED_PRESETS.keys()),
            fg_color=th.BG_CARD, selected_color=th.ACCENT, selected_hover_color=th.ACCENT_HOVER,
            unselected_color=th.BG_CARD, unselected_hover_color=th.BG_CARD_HOVER,
            text_color=th.TEXT_SECONDARY, font=_font(12),
        )
        self.speed_selector.set("Normal")
        self.speed_selector.pack(anchor="w", pady=(8, 4))
        ctk.CTkLabel(
            options, text="Fast checks more leads per second but may get rate-limited by some sites.",
            font=_font(11), text_color=th.TEXT_MUTED,
        ).pack(anchor="w")

        self.start_btn = ctk.CTkButton(
            f, text="Start Scan", height=48, corner_radius=12,
            fg_color=th.ACCENT, hover_color=th.ACCENT_HOVER, text_color="#ffffff",
            font=_font(16, "bold"), state="disabled", command=self._start_scan,
        )
        self.start_btn.pack(fill="x", pady=(24, 0))

    def _set_drop_zone_hover(self, active: bool):
        self.drop_zone.configure(border_color=th.ACCENT if active else th.BORDER)

    def _browse_file(self):
        path = ctk.filedialog.askopenfilename(
            title="Choose your leads spreadsheet",
            filetypes=[("Spreadsheets", "*.xlsx *.xls *.csv"), ("All files", "*.*")],
        )
        if path:
            self._load_file(path)

    def _on_drop(self, event):
        paths = self.tk.splitlist(event.data)
        if paths:
            self._load_file(paths[0])

    def _load_file(self, path: str):
        self.drop_title.configure(text="Reading file…")
        self.start_btn.configure(state="disabled")
        threading.Thread(target=self._load_file_worker, args=(path,), daemon=True).start()

    def _load_file_worker(self, path: str):
        try:
            df, email_col, website_col = core.load_leads_file(path)
        except core.LeadsFileError as e:
            self.after(0, self._load_file_failed, str(e))
            return
        except Exception as e:
            self.after(0, self._load_file_failed, f"Couldn't read that file.\n\n({e})")
            return
        self.after(0, self._load_file_success, path, len(df), email_col, website_col)

    def _load_file_failed(self, message: str):
        self.drop_title.configure(text="Drag & drop your Excel file here")
        Modal(self, "Can't Read That File", message, kind="error")

    def _load_file_success(self, path, row_count, email_col, website_col):
        self.selected_path = path
        self.row_count = row_count
        self.email_col = email_col
        self.website_col = website_col

        self.drop_title.configure(text="Drag & drop your Excel file here")
        self.file_name_label.configure(text=f"✔  {Path(path).name}")

        detected = []
        detected.append(f"Email column: '{email_col}'" if email_col else "No email column found")
        detected.append(f"Website column: '{website_col}'" if website_col else "No website column found")
        self.file_meta_label.configure(text=f"{row_count} leads   •   " + "   •   ".join(detected))

        self.file_card.pack(fill="x", pady=(12, 0))
        self.start_btn.configure(state="normal")

    # ------------------------------------------------------------------
    # Progress screen
    # ------------------------------------------------------------------

    def _build_progress_frame(self):
        f = self.progress_frame

        top = ctk.CTkFrame(f, fg_color="transparent")
        top.pack(fill="x")
        self.progress_status_label = ctk.CTkLabel(
            top, text="Scanning your leads", font=_font(18, "bold"), text_color=th.TEXT_PRIMARY,
        )
        self.progress_status_label.pack(side="left")

        self.progress_count_label = ctk.CTkLabel(top, text="0 / 0", font=_font(14), text_color=th.TEXT_SECONDARY)
        self.progress_count_label.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            f, height=14, corner_radius=7, fg_color=th.BG_PANEL,
            progress_color=th.ACCENT,
        )
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(14, 6))

        self.progress_pct_label = ctk.CTkLabel(f, text="0%", font=_font(11), text_color=th.TEXT_MUTED)
        self.progress_pct_label.pack(anchor="e")

        stats_row = ctk.CTkFrame(f, fg_color="transparent")
        stats_row.pack(fill="x", pady=(16, 10))
        self.live_alive_label = self._mini_stat(stats_row, "Alive", th.SUCCESS)
        self.live_dead_label = self._mini_stat(stats_row, "Dead", th.DANGER)

        self.log_box = ctk.CTkTextbox(
            f, fg_color=th.BG_PANEL, corner_radius=14, font=("Consolas", 12),
            text_color=th.TEXT_SECONDARY, wrap="none", activate_scrollbars=True,
        )
        self.log_box.pack(fill="both", expand=True, pady=(0, 14))
        self.log_box.configure(state="disabled")
        for tag, color in (("alive", th.SUCCESS), ("dead", th.DANGER), ("muted", th.TEXT_MUTED)):
            self.log_box.tag_config(tag, foreground=color)

        self.cancel_btn = ctk.CTkButton(
            f, text="Cancel Scan", height=40, corner_radius=10,
            fg_color="transparent", hover_color=th.DANGER_BG, text_color=th.DANGER,
            border_width=1, border_color=th.DANGER, font=_font(13, "bold"),
            command=self._cancel_scan,
        )
        self.cancel_btn.pack()

    def _mini_stat(self, parent, label, color):
        card = ctk.CTkFrame(parent, fg_color=th.BG_CARD, corner_radius=10)
        card.pack(side="left", padx=(0, 10), ipadx=14, ipady=8)
        value = ctk.CTkLabel(card, text="0", font=_font(20, "bold"), text_color=color)
        value.pack()
        ctk.CTkLabel(card, text=label, font=_font(11), text_color=th.TEXT_MUTED).pack()
        return value

    # ------------------------------------------------------------------
    # Done screen
    # ------------------------------------------------------------------

    def _build_done_frame(self):
        f = self.done_frame

        ctk.CTkLabel(f, text="✅", font=_font(46)).pack(pady=(10, 0))
        self.done_title_label = ctk.CTkLabel(
            f, text="Scan Finished!", font=_font(22, "bold"), text_color=th.TEXT_PRIMARY,
        )
        self.done_title_label.pack(pady=(6, 2))
        self.done_sub_label = ctk.CTkLabel(f, text="", font=_font(13), text_color=th.TEXT_SECONDARY)
        self.done_sub_label.pack(pady=(0, 20))

        stats = ctk.CTkFrame(f, fg_color="transparent")
        stats.pack()
        self.stat_total = self._stat_card(stats, "Total Leads", th.TEXT_PRIMARY)
        self.stat_web = self._stat_card(stats, "Websites Alive", th.SUCCESS)
        self.stat_email = self._stat_card(stats, "Emails Alive", th.SUCCESS)
        self.stat_likely = self._stat_card(stats, "Likely Active", th.ACCENT)

        btn_row = ctk.CTkFrame(f, fg_color="transparent")
        btn_row.pack(pady=(28, 0))

        self.open_file_btn = ctk.CTkButton(
            btn_row, text="Open Excel File", height=42, width=170, corner_radius=10,
            fg_color=th.ACCENT, hover_color=th.ACCENT_HOVER, font=_font(13, "bold"),
            command=self._open_output_file,
        )
        self.open_file_btn.pack(side="left", padx=6)

        self.open_folder_btn = ctk.CTkButton(
            btn_row, text="Open Folder", height=42, width=140, corner_radius=10,
            fg_color=th.BG_CARD_HOVER, hover_color=th.BORDER, text_color=th.TEXT_PRIMARY,
            font=_font(13, "bold"), command=self._open_output_folder,
        )
        self.open_folder_btn.pack(side="left", padx=6)

        ctk.CTkButton(
            btn_row, text="Start New Scan", height=42, width=150, corner_radius=10,
            fg_color="transparent", hover_color=th.BG_CARD_HOVER, text_color=th.TEXT_SECONDARY,
            border_width=1, border_color=th.BORDER, font=_font(13, "bold"),
            command=self._reset_to_setup,
        ).pack(side="left", padx=6)

    def _stat_card(self, parent, label, color):
        card = ctk.CTkFrame(parent, fg_color=th.BG_CARD, corner_radius=14, width=150, height=90)
        card.pack(side="left", padx=8)
        card.pack_propagate(False)
        value = ctk.CTkLabel(card, text="0", font=_font(26, "bold"), text_color=color)
        value.pack(pady=(16, 0))
        ctk.CTkLabel(card, text=label, font=_font(11), text_color=th.TEXT_MUTED).pack()
        return value

    # ------------------------------------------------------------------
    # Scan lifecycle
    # ------------------------------------------------------------------

    def _start_scan(self):
        if not self.selected_path:
            return

        speed = self.speed_selector.get() or "Normal"
        concurrency = SPEED_PRESETS.get(speed, 40)

        self.cancel_event = threading.Event()
        self.scan_queue = queue.Queue()

        self.progress_bar.set(0)
        self.progress_pct_label.configure(text="0%")
        self.progress_count_label.configure(text=f"0 / {self.row_count}")
        self.live_alive_label.configure(text="0")
        self.live_dead_label.configure(text="0")
        self.cancel_btn.configure(state="normal", text="Cancel Scan")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        self.setup_frame.pack_forget()
        self.done_frame.pack_forget()
        self.progress_frame.pack(fill="both", expand=True)

        self._alive_count = 0
        self._dead_count = 0
        self._animate_dots()

        threading.Thread(
            target=self._scan_worker,
            args=(self.selected_path, concurrency, self.scan_queue, self.cancel_event),
            daemon=True,
        ).start()

        self.poll_job = self.after(80, self._poll_scan_queue)

    def _animate_dots(self):
        if self.progress_frame.winfo_ismapped():
            dots = "." * (self._dots_state % 4)
            self.progress_status_label.configure(text=f"Scanning your leads{dots}")
            self._dots_state += 1
            self.dots_job = self.after(500, self._animate_dots)

    def _cancel_scan(self):
        self.cancel_event.set()
        self.cancel_btn.configure(state="disabled", text="Cancelling…")

    def _scan_worker(self, path, concurrency, q, cancel_event):
        def progress_cb(done, total, result):
            q.put(("progress", done, total, result))

        async def run():
            try:
                df, summary = await core.run_verification_async(
                    path, concurrency=concurrency,
                    progress_callback=progress_cb, cancel_event=cancel_event,
                )
                out_path = core.save_results(df, path)
                summary.output_path = str(out_path)
                q.put(("done", summary, cancel_event.is_set()))
            except core.LeadsFileError as e:
                q.put(("error", str(e)))
            except Exception as e:
                q.put(("error", f"Something went wrong during the scan:\n\n{e}"))

        asyncio.run(run())

    def _poll_scan_queue(self):
        messages = []
        try:
            while True:
                messages.append(self.scan_queue.get_nowait())
        except queue.Empty:
            pass

        latest_progress = None
        log_lines = []

        for msg in messages:
            kind = msg[0]
            if kind == "progress":
                _, done, total, result = msg
                latest_progress = (done, total)
                log_lines.append(result)
                if result.likely_alive:
                    self._alive_count += 1
                else:
                    self._dead_count += 1
            elif kind == "done":
                self._append_log_lines(log_lines)
                _, summary, was_cancelled = msg
                self._finish_scan(summary, was_cancelled)
                return
            elif kind == "error":
                self._append_log_lines(log_lines)
                _, message = msg
                self._fail_scan(message)
                return

        if log_lines:
            self._append_log_lines(log_lines)
        if latest_progress:
            done, total = latest_progress
            self.progress_count_label.configure(text=f"{done} / {total}")
            pct = done / total if total else 0
            self.progress_bar.set(pct)
            self.progress_pct_label.configure(text=f"{int(pct * 100)}%")
            self.live_alive_label.configure(text=str(self._alive_count))
            self.live_dead_label.configure(text=str(self._dead_count))

        self.poll_job = self.after(80, self._poll_scan_queue)

    def _append_log_lines(self, results):
        if not results:
            return
        self.log_box.configure(state="normal")
        for result in results:
            label = result.company_name or result.website or result.email or "Unknown lead"
            if result.likely_alive:
                icon, tag = "✔", "alive"
            else:
                icon, tag = "✖", "dead"
            detail = f"{result.website_status}"
            if result.email_status not in ("No Email Provided",):
                detail += f"  ·  {result.email_status}"
            line = f"{icon}  {label}  —  {detail}\n"
            self.log_box.insert("end", line, tag)

        # Keep the log from growing unbounded on huge lists.
        line_count = int(self.log_box.index("end-1c").split(".")[0])
        if line_count > 800:
            self.log_box.delete("1.0", f"{line_count - 500}.0")

        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _finish_scan(self, summary: core.VerificationSummary, was_cancelled: bool):
        self._stop_background_jobs()
        self.progress_bar.set(1.0)

        self.done_title_label.configure(text="Scan Cancelled" if was_cancelled else "Scan Finished!")
        note = " (partial results — scan was cancelled early)" if was_cancelled else ""
        self.done_sub_label.configure(
            text=f"Saved to {Path(summary.output_path).name}{note}"
        )

        self.stat_total.configure(text=str(summary.total))
        self.stat_web.configure(text=str(summary.websites_alive))
        self.stat_email.configure(text=str(summary.emails_alive))
        self.stat_likely.configure(text=str(summary.likely_alive))

        self._output_path = summary.output_path

        self.progress_frame.pack_forget()
        self.done_frame.pack(fill="both", expand=True)

    def _fail_scan(self, message: str):
        self._stop_background_jobs()
        self.progress_frame.pack_forget()
        self.setup_frame.pack(fill="both", expand=True)
        Modal(self, "Scan Failed", message, kind="error")

    def _stop_background_jobs(self):
        if self.poll_job:
            self.after_cancel(self.poll_job)
            self.poll_job = None
        if self.dots_job:
            self.after_cancel(self.dots_job)
            self.dots_job = None

    def _reset_to_setup(self):
        self.done_frame.pack_forget()
        self.setup_frame.pack(fill="both", expand=True)

    def _open_output_file(self):
        path = getattr(self, "_output_path", None)
        if path and Path(path).exists():
            os.startfile(path)

    def _open_output_folder(self):
        path = getattr(self, "_output_path", None)
        if path and Path(path).exists():
            subprocess.Popen(f'explorer /select,"{path}"')

    def on_close(self):
        self.cancel_event.set()
        self._stop_background_jobs()
        self.destroy()


def run():
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
