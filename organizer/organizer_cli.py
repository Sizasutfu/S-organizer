"""
S-organizer CLI
---------------
Preview:
    s-organizer-cli
    s-organizer-cli --cli

Move files:
    s-organizer-cli --apply

Undo the most recent successful run:
    s-organizer-cli --undo

Change the destination folder:
    s-organizer-cli --set-destination "D:\\Organized"
    s-organizer-cli --set-destination default

Files are moved into the destination folder:
  - Desktop (Windows): ~/Organized
  - Termux (Android):  <shared storage>/Organized, i.e. /storage/emulated/0/Organized,
    so files are visible in the Android file manager. Requires termux-setup-storage.

A JSON manifest is saved for each applied run so moves can be reversed.
The destination and undo logs are shared with the GUI — see ~/.s-organizer/.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .organizer_core import (
    Plan,
    apply_plan,
    build_plan,
    default_organized_root,
    get_organized_root,
    is_termux,
    reset_organized_root,
    set_organized_root,
    termux_shared_storage,
    undo_latest,
)


def _use_color() -> bool:
    """ANSI colors only when writing to a terminal (Termux-friendly)."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(text: str, code: str) -> str:
    if not _use_color():
        return text
    return f"\033[{code}m{text}\033[0m"


GREEN = "32"
RED = "31"
CYAN = "36"


def show_plan(plan: Plan) -> None:
    root = get_organized_root()
    print("\n========== S-ORGANIZER ==========")
    print(f"Destination: {root}")
    print(f"Files ready to organize: {len(plan.moves)}")
    print(f"Sensitive/other files left untouched: {len(plan.skipped)}")

    if not plan.moves:
        print("\nNothing to organize.")
    else:
        print("\n--- Planned moves ---")
        for m in plan.moves:
            print(_c(f"[{m.category}]", CYAN), m.source.name)

    if plan.skipped:
        print("\n--- Left untouched for safety ---")
        for path, reason in plan.skipped:
            print(f"[SKIPPED] {path.name} — {reason}")

    print("\nPreview only: no files have been moved.")


def do_apply(plan: Plan) -> None:
    def progress(done: int, total: int, move, ok: bool, msg: str) -> None:
        if ok:
            print(_c("[MOVED]", GREEN),
                  f"{move.source.name} -> {move.destination.parent}")
        else:
            print(_c("[FAILED]", RED),
                  f"{move.source.name}: {msg}")

    result = apply_plan(plan, on_progress=progress)

    print("\n========== RESULTS ==========")
    print(f"Successfully moved: {len(result.completed)}")
    print(f"Failed: {len(result.failed)}")

    if result.manifest_path:
        print(f"Undo log saved: {result.manifest_path}")
        print("To reverse this run, execute: s-organizer-cli --undo")


def do_undo() -> None:
    restored, skipped, manifest = undo_latest()

    if manifest is None:
        print("No organizer history found.")
        return

    print(f"Undoing run: {manifest.name}")
    print("\n========== UNDO RESULTS ==========")
    print(f"Restored: {restored}")
    print(f"Skipped/failed: {skipped}")


def _termux_hint() -> None:
    if is_termux() and termux_shared_storage() is None:
        print(
            "Hint: run `termux-setup-storage` once so the app can write to "
            "Android shared storage. Without it, the destination falls back "
            f"to {default_organized_root()} (not visible in the file manager).",
            file=sys.stderr,
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="S-organizer — safely organize files from Desktop and Downloads."
    )

    # No-op flag: `s-organizer-cli --cli` behaves exactly like `s-organizer-cli`.
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in CLI mode (this is the default).",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Actually move files. Default is preview only.",
    )
    mode.add_argument(
        "--undo",
        action="store_true",
        help="Undo the most recent successful organizer run.",
    )
    mode.add_argument(
        "--set-destination",
        metavar="PATH",
        help=(
            "Set the destination folder (use 'default' to revert to "
            "the platform default)."
        ),
    )
    parser.add_argument(
        "--show-destination",
        action="store_true",
        help="Print the current destination folder and exit.",
    )

    args = parser.parse_args()

    _termux_hint()

    if args.show_destination:
        print(get_organized_root())
        return

    if args.set_destination:
        if args.set_destination.lower() == "default":
            reset_organized_root()
            print(f"Destination reset to default: {get_organized_root()}")
        else:
            new_path = Path(args.set_destination).expanduser()
            set_organized_root(new_path)
            print(f"Destination set to: {get_organized_root()}")
        return

    if args.undo:
        do_undo()
        return

    plan = build_plan()

    if args.apply:
        show_plan(plan)
        if not plan.moves:
            return

        answer = input(
            "\nThis will move the listed files into "
            f"{get_organized_root()}. Continue? Type YES: "
        ).strip()

        if answer == "YES":
            do_apply(plan)
        else:
            print("Cancelled. No files were moved.")
    else:
        show_plan(plan)
        print("\nTo move these files, run:")
        print("s-organizer-cli --apply")


if __name__ == "__main__":
    main()