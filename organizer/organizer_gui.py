"""organizer_gui.py — S-organizer UI."""
from __future__ import annotations

import sys
import threading
from collections import defaultdict
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from . import __version__
from .organizer_core import (
    SOURCE_FOLDERS,
    get_organized_root, set_organized_root,
    Move, Plan, build_plan, apply_plan, undo_latest,
)


class OrganizerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"S-organizer {__version__}")
        self.geometry("1100x720")
        self.minsize(900, 600)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.current_plan: Plan | None = None
        self.check_vars: dict[Move, ctk.BooleanVar] = {}
        self.category_vars: dict[str, ctk.BooleanVar] = {}
        self.busy = False
        self.has_scanned = False

        self._build_ui()
        self._render_preview()
        self._render_skipped()

    # ------------------------------------------------------------- build
    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(16, 4))

        ctk.CTkLabel(
            header, text="S-organizer",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")

        self.root_label = ctk.CTkLabel(
            header, text=f"→ {get_organized_root()}",
            text_color="gray60",
        )
        self.root_label.pack(side="left", padx=(16, 4))

        self.folder_btn = ctk.CTkButton(
            header, text="Change…", width=70, height=24,
            command=self.on_change_folder,
            fg_color="gray30", hover_color="gray40",
        )
        self.folder_btn.pack(side="left", padx=(0, 16))

        ctk.CTkLabel(
            header,
            text="Sources: " + ", ".join(p.name for p in SOURCE_FOLDERS),
            text_color="gray60",
        ).pack(side="right")

        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", padx=16, pady=(8, 0))
        self.to_move_stat  = self._stat(stats, "To move", "0")
        self.selected_stat = self._stat(stats, "Selected", "0")
        self.skipped_stat  = self._stat(stats, "Skipped", "0")
        self.moved_stat    = self._stat(stats, "Moved (last run)", "0")

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=12)
        self.tabs.add("Preview")
        self.tabs.add("Skipped")
        self.tabs.add("Log")

        self.preview_scroll = ctk.CTkScrollableFrame(self.tabs.tab("Preview"))
        self.preview_scroll.pack(fill="both", expand=True)

        self.skipped_scroll = ctk.CTkScrollableFrame(self.tabs.tab("Skipped"))
        self.skipped_scroll.pack(fill="both", expand=True)

        self.log_box = ctk.CTkTextbox(self.tabs.tab("Log"))
        self.log_box.pack(fill="both", expand=True)
        self.log_box.configure(state="disabled")

        bar = ctk.CTkFrame(self)
        bar.pack(fill="x", padx=16, pady=(0, 16))

        self.scan_btn = self._btn(bar, "Scan", 100, self.on_scan,
                                  fg_color="gray30", hover_color="gray40")
        self.select_all_btn = self._btn(bar, "All", 60,
                                        lambda: self._select_all(True),
                                        fg_color="gray30", hover_color="gray40")
        self.select_none_btn = self._btn(bar, "None", 60,
                                         lambda: self._select_all(False),
                                         fg_color="gray30", hover_color="gray40")

        self.progress = ctk.CTkProgressBar(bar, width=220)
        self.progress.set(0)
        self.progress.pack(side="left", padx=16, pady=10)

        self.undo_btn = self._btn(bar, "Undo last run", 150, self.on_undo,
                                   fg_color="#8B4513", hover_color="#6B3410",
                                   side="right")
        self.apply_btn = self._btn(bar, "Apply selected", 170, self.on_apply,
                                   side="right")

    def _btn(self, parent, text, width, cmd, side="left",
             fg_color=None, hover_color=None):
        kwargs = {"text": text, "width": width, "command": cmd}
        if fg_color:
            kwargs["fg_color"] = fg_color
            kwargs["hover_color"] = hover_color
        b = ctk.CTkButton(parent, **kwargs)
        b.pack(side=side, padx=6, pady=10)
        return b

    def _stat(self, parent, title: str, value: str) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent, corner_radius=8)
        card.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(card, text=title, text_color="gray60").pack(
            anchor="w", padx=12, pady=(6, 0))
        val = ctk.CTkLabel(card, text=value,
                           font=ctk.CTkFont(size=20, weight="bold"))
        val.pack(anchor="w", padx=12, pady=(0, 6))
        return val

    # ----------------------------------------------------- folder change
    def on_change_folder(self):
        """Let the user pick a new destination folder."""
        if self.busy:
            return
        chosen = filedialog.askdirectory(
            parent=self,
            initialdir=str(get_organized_root()),
            title="Choose destination folder for organized files",
        )
        if not chosen:
            return
        set_organized_root(chosen)
        self.root_label.configure(text=f"→ {get_organized_root()}")
        self._log(f"Destination changed to: {get_organized_root()}")
        if self.has_scanned:
            self.on_scan()

    # ----------------------------------------------------------- scanning
    def on_scan(self):
        if self.busy:
            return
        self._set_busy(True)
        self.progress.set(0)
        self._log("Scanning…")

        def worker():
            plan = build_plan()
            self.after(0, lambda: self._on_plan_ready(plan))

        threading.Thread(target=worker, daemon=True).start()

    def _on_plan_ready(self, plan: Plan):
        self.current_plan = plan
        self.has_scanned = True
        self._render_preview()
        self._render_skipped()
        self._set_busy(False)
        self.progress.set(1)
        self.to_move_stat.configure(text=str(len(plan.moves)))
        self.skipped_stat.configure(text=str(len(plan.skipped)))
        self._update_selected_count()
        self._log(f"Scanned: {len(plan.moves)} to move, {len(plan.skipped)} skipped.")

    def _render_preview(self):
        for w in self.preview_scroll.winfo_children():
            w.destroy()
        self.check_vars.clear()
        self.category_vars.clear()

        if not self.has_scanned:
            ctk.CTkLabel(
                self.preview_scroll,
                text="Click “Scan” to look for files on Desktop and Downloads.",
                text_color="gray60",
                font=ctk.CTkFont(size=14),
            ).pack(pady=60)
            return

        if not self.current_plan or not self.current_plan.moves:
            ctk.CTkLabel(self.preview_scroll, text="Nothing to organize.",
                         text_color="gray60").pack(pady=60)
            return

        groups: dict[str, list[Move]] = defaultdict(list)
        for m in self.current_plan.moves:
            groups[m.category].append(m)

        for category in sorted(groups):
            header = ctk.CTkFrame(self.preview_scroll, fg_color=("gray85", "gray20"))
            header.pack(fill="x", padx=8, pady=(10, 2))

            cat_var = ctk.BooleanVar(value=True)
            self.category_vars[category] = cat_var

            ctk.CTkCheckBox(
                header, text="", variable=cat_var,
                width=22, checkbox_width=18, checkbox_height=18,
                command=lambda c=category: self._toggle_category(c),
            ).pack(side="left", padx=(8, 0), pady=4)

            ctk.CTkLabel(header, text=category,
                         font=ctk.CTkFont(size=13, weight="bold")).pack(
                side="left", padx=8, pady=4)
            ctk.CTkLabel(header, text=f"{len(groups[category])} file(s)",
                         text_color="gray60").pack(side="right", padx=8)

            for move in groups[category]:
                var = ctk.BooleanVar(value=True)
                self.check_vars[move] = var

                row = ctk.CTkFrame(self.preview_scroll, fg_color="transparent")
                row.pack(fill="x", padx=16, pady=1)

                ctk.CTkCheckBox(row, text="", variable=var,
                                width=22, checkbox_width=20, checkbox_height=20,
                                command=self._update_selected_count).pack(side="left")

                ctk.CTkLabel(row, text=move.source.name,
                             anchor="w").pack(side="left", padx=(8, 0),
                                              fill="x", expand=True)
                ctk.CTkLabel(row, text=move.source.parent.name,
                             text_color="gray60").pack(side="right", padx=8)

    def _render_skipped(self):
        for w in self.skipped_scroll.winfo_children():
            w.destroy()
        if not self.has_scanned:
            ctk.CTkLabel(self.skipped_scroll,
                         text="Click “Scan” first.",
                         text_color="gray60").pack(pady=40)
            return
        if not self.current_plan or not self.current_plan.skipped:
            ctk.CTkLabel(self.skipped_scroll, text="Nothing skipped.",
                         text_color="gray60").pack(pady=40)
            return
        for path, reason in self.current_plan.skipped:
            row = ctk.CTkFrame(self.skipped_scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=2)
            ctk.CTkLabel(row, text="⚠", text_color="#d97706",
                         width=20).pack(side="left")
            ctk.CTkLabel(row, text=path.name, anchor="w").pack(
                side="left", padx=4, fill="x", expand=True)
            ctk.CTkLabel(row, text=reason, text_color="gray60").pack(
                side="right", padx=8)

    # --------------------------------------------------------- selection
    def _select_all(self, value: bool):
        for var in self.check_vars.values():
            var.set(value)
        for var in self.category_vars.values():
            var.set(value)
        self._update_selected_count()

    def _toggle_category(self, category: str):
        value = self.category_vars[category].get()
        for move, var in self.check_vars.items():
            if move.category == category:
                var.set(value)
        self._update_selected_count()

    def _sync_category_vars(self):
        by_category: dict[str, list[bool]] = defaultdict(list)
        for move, var in self.check_vars.items():
            by_category[move.category].append(var.get())
        for category, values in by_category.items():
            if category in self.category_vars:
                self.category_vars[category].set(bool(values) and all(values))

    def _update_selected_count(self):
        self._sync_category_vars()
        self.selected_stat.configure(
            text=str(sum(1 for v in self.check_vars.values() if v.get())))

    def _selected_moves(self) -> list[Move]:
        return [m for m, v in self.check_vars.items() if v.get()]

    # ----------------------------------------------------------- actions
    def on_apply(self):
        if self.busy:
            return
        if not self.has_scanned or not self.current_plan:
            messagebox.showinfo("Nothing to apply", "Click Scan first.")
            return
        moves = self._selected_moves()
        if not moves:
            messagebox.showinfo("Nothing selected", "Select at least one file.")
            return
        if not messagebox.askyesno(
            "Confirm move",
            f"Move {len(moves)} file(s) into {get_organized_root()}?\n\n"
            "You can undo this from the Undo button.",
        ):
            return

        self._set_busy(True)
        self.progress.set(0)
        self._log(f"Applying {len(moves)} move(s)…")

        plan = Plan(moves=moves)

        def progress(done, total, move, ok, msg):
            self.after(0, lambda: self._on_move_progress(done, total, move, ok, msg))

        def worker():
            result = apply_plan(plan, on_progress=progress)
            self.after(0, lambda: self._on_apply_done(result))

        threading.Thread(target=worker, daemon=True).start()

    def _on_move_progress(self, done, total, move, ok, msg):
        self.progress.set(done / max(total, 1))
        if ok:
            self._log(f"[MOVED] {move.source.name} → {move.destination.parent.name}")
        else:
            self._log(f"[FAILED] {move.source.name}: {msg}")

    def _on_apply_done(self, result):
        self.progress.set(1)
        self.moved_stat.configure(text=str(len(result.completed)))
        self._log(f"Done. Moved {len(result.completed)}, failed {len(result.failed)}.")
        if result.manifest_path:
            self._log(f"Undo log: {result.manifest_path.name}")
        self._set_busy(False)
        self.on_scan()

    def on_undo(self):
        if self.busy:
            return
        if not messagebox.askyesno("Undo", "Undo the most recent successful run?"):
            return
        self._set_busy(True)
        self.progress.set(0)
        self._log("Undoing…")

        def worker():
            restored, skipped, manifest = undo_latest()
            self.after(0, lambda: self._on_undo_done(restored, skipped, manifest))

        threading.Thread(target=worker, daemon=True).start()

    def _on_undo_done(self, restored, skipped, manifest):
        self.progress.set(1)
        self._log(f"Undo complete. Restored {restored}, skipped {skipped}.")
        if manifest:
            self._log(f"Log: {manifest.name}")
        self._set_busy(False)
        self.on_scan()

    # ----------------------------------------------------------- helpers
    def _set_busy(self, busy: bool):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for b in (self.scan_btn, self.apply_btn, self.undo_btn,
                  self.select_all_btn, self.select_none_btn, self.folder_btn):
            b.configure(state=state)

    def _log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")


def main():
    # Accept an optional --gui flag so `s-organizer --gui` behaves the
    # same as plain `s-organizer`. Strip it before Tk sees sys.argv.
    sys.argv = [a for a in sys.argv if a != "--gui"]
    OrganizerApp().mainloop()


if __name__ == "__main__":
    main()