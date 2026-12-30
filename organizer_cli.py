"""
S-organiser CLI
---------------
Preview:
    python organizer_cli.py

Move files:
    python organizer_cli.py --apply

Undo the most recent successful run:
    python organizer_cli.py --undo

Change the destination folder:
    python organizer_cli.py --set-destination "D:\\Organized"
    python organizer_cli.py --set-destination default

Files are moved into the destination folder (default ~/Organized).
A JSON manifest is saved for each applied run so moves can be reversed.
The destination and undo logs are shared with the GUI — see ~/.s-organiser/.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from organizer_core import (
    DEFAULT_ORGANIZED_ROOT,
    Plan,
    apply_plan,
    build_plan,
    get_organized_root,
    reset_organized_root,
    set_organized_root,
    undo_latest,
)


def show_plan(plan: Plan) -> None:
    root = get_organized_root()
    print("\n========== S-ORGANISER ==========")
    print(f"Destination: {root}")
    print(f"Files ready to organize: {len(plan.moves)}")
    print(f"Sensitive/other files left untouched: {len(plan.skipped)}")

    if not plan.moves:
        print("\nNothing to organize.")
    else:
        print("\n--- Planned moves ---")
        for m in plan.moves:
            print(f"[{m.category}] {m.source.name}")

    if plan.skipped:
        print("\n--- Left untouched for safety ---")
        for path, reason in plan.skipped:
            print(f"[SKIPPED] {path.name} — {reason}")

    print("\nPreview only: no files have been moved.")


def do_apply(plan: Plan) -> None:
    def progress(done: int, total: int, move, ok: bool, msg: str) -> None:
        if ok:
            print(f"[MOVED] {move.source.name} -> {move.destination.parent}")
        else:
            print(f"[FAILED] {move.source.name}: {msg}")

    result = apply_plan(plan, on_progress=progress)

    print("\n========== RESULTS ==========")
    print(f"Successfully moved: {len(result.completed)}")
    print(f"Failed: {len(result.failed)}")

    if result.manifest_path:
        print(f"Undo log saved: {result.manifest_path}")
        print("To reverse this run, execute: python organizer_cli.py --undo")


def do_undo() -> None:
    restored, skipped, manifest = undo_latest()

    if manifest is None:
        print("No organizer history found.")
        return

    print(f"Undoing run: {manifest.name}")
    print("\n========== UNDO RESULTS ==========")
    print(f"Restored: {restored}")
    print(f"Skipped/failed: {skipped}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="S-organiser — safely organize files from Desktop and Downloads."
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
            f"{DEFAULT_ORGANIZED_ROOT})."
        ),
    )
    parser.add_argument(
        "--show-destination",
        action="store_true",
        help="Print the current destination folder and exit.",
    )

    args = parser.parse_args()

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
        print("python organizer_cli.py --apply")


if __name__ == "__main__":
    main()