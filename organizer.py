"""
Windows PC File Organizer
-------------------------
Preview:
    python organizer.py

Move files:
    python organizer.py --apply

Undo the most recent successful run:
    python organizer.py --undo

Files are moved into ~/Organized, not scattered across Windows folders.
A JSON manifest is saved for each applied run so moves can be reversed.
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

HOME = Path.home()
ORGANIZED_ROOT = HOME / "Organized"
LOG_DIR = ORGANIZED_ROOT / ".organizer_logs"

SOURCE_FOLDERS = [
    HOME / "Desktop",
    HOME / "Downloads",
]

# Category -> subfolder inside ~/Organized
FILE_TYPES = {
    "Pictures": {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
        ".svg", ".ico", ".jfif", ".tif", ".tiff", ".heic",
    },
    "Music": {
        ".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg", ".wma",
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v",
    },
    "Documents": {
        ".pdf", ".docx", ".doc", ".txt", ".xlsx", ".xls",
        ".pptx", ".ppt", ".csv", ".md", ".rtf", ".odt",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
    },
    "Installers": {
        ".exe", ".msi", ".msix",
    },
    "Android Apps": {
        ".apk", ".aab", ".apks", ".xapk",
    },
    "Music Projects/FL Studio": {
        ".flp",
    },
    "Music Projects/MIDI": {
        ".mid", ".midi",
    },
    "Development/Python": {
        ".py", ".pyw", ".ipynb",
    },
    "Development/Web": {
        ".js", ".jsx", ".ts", ".tsx", ".html", ".htm",
        ".css", ".scss", ".sass", ".vue", ".svelte",
        ".php", ".mdx",
    },
    "Development/Database": {
        ".sql", ".sqlite", ".sqlite3", ".db",
    },
    "Development/Other": {
        ".java", ".c", ".cpp", ".h", ".hpp", ".cs",
        ".go", ".rs", ".rb", ".sh", ".bat", ".ps1",
        ".json", ".xml", ".yml", ".yaml", ".toml",
    },
    "Shortcuts": {
        ".lnk", ".url",
    },
}

# These files are left where they are because they may contain credentials,
# recovery codes, passwords, or private configuration.
SENSITIVE_NAME_PARTS = (
    "recovery-code",
    "recovery_code",
    "recovery codes",
    "password",
    "secret",
    "private-key",
    "private_key",
    "service-account",
    "service_account",
    "firebase-adminsdk",
)

SENSITIVE_EXACT_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "google-services.json",
    "credentials.json",
    "id_rsa",
    "id_ed25519",
}

# Files with no recognized extension are sent to Review rather than guessed.
UNKNOWN_CATEGORY = "Review"


def is_sensitive(file_path: Path) -> bool:
    name = file_path.name.lower()

    if name in SENSITIVE_EXACT_NAMES:
        return True

    return any(part in name for part in SENSITIVE_NAME_PARTS)


def get_category(file_path: Path) -> str:
    extension = file_path.suffix.lower()

    for category, extensions in FILE_TYPES.items():
        if extension in extensions:
            return category

    return UNKNOWN_CATEGORY


def unique_destination(path: Path) -> Path:
    """Return a free path without overwriting an existing file."""
    if not path.exists():
        return path

    counter = 1
    while True:
        candidate = path.with_name(
            f"{path.stem} ({counter}){path.suffix}"
        )
        if not candidate.exists():
            return candidate
        counter += 1


def find_files():
    """Yield files directly inside each selected source folder."""
    for source in SOURCE_FOLDERS:
        if not source.exists():
            print(f"[MISSING FOLDER] {source}")
            continue

        try:
            for item in source.iterdir():
                if item.is_file():
                    yield item
        except PermissionError:
            print(f"[NO ACCESS] {source}")


def build_plan():
    """Build a list of proposed moves without changing any files."""
    plan = []
    skipped = []

    for file_path in find_files():
        if is_sensitive(file_path):
            skipped.append((file_path, "Possible sensitive/credential file"))
            continue

        category = get_category(file_path)
        target_folder = ORGANIZED_ROOT / category
        target_file = unique_destination(target_folder / file_path.name)

        plan.append({
            "source": str(file_path),
            "destination": str(target_file),
            "category": category,
        })

    return plan, skipped


def show_plan(plan, skipped):
    print("\n========== PC FILE ORGANIZER ==========")
    print(f"Destination: {ORGANIZED_ROOT}")
    print(f"Files ready to organize: {len(plan)}")
    print(f"Sensitive files left untouched: {len(skipped)}")

    if not plan:
        print("\nNothing to organize.")
    else:
        print("\n--- Planned moves ---")
        for item in plan:
            source = Path(item["source"])
            print(f"[{item['category']}] {source.name}")

    if skipped:
        print("\n--- Left untouched for safety ---")
        for file_path, reason in skipped:
            print(f"[SKIPPED] {file_path.name} — {reason}")

    print("\nPreview only: no files have been moved.")


def save_manifest(records):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    manifest_path = LOG_DIR / f"run_{timestamp}.json"

    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "moves": records,
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    return manifest_path


def apply_plan(plan):
    """Move files and record only successful moves."""
    completed = []
    failed = []

    for item in plan:
        source = Path(item["source"])
        destination = Path(item["destination"])

        # Re-check before moving in case something changed after preview.
        if not source.exists():
            failed.append((source, "Source no longer exists"))
            continue

        destination = unique_destination(destination)

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(destination))

            completed.append({
                "source": str(source),
                "destination": str(destination),
            })
            print(f"[MOVED] {source.name} -> {destination.parent}")

        except (OSError, shutil.Error) as error:
            failed.append((source, str(error)))
            print(f"[FAILED] {source.name}: {error}")

    manifest_path = None
    if completed:
        manifest_path = save_manifest(completed)

    print("\n========== RESULTS ==========")
    print(f"Successfully moved: {len(completed)}")
    print(f"Failed: {len(failed)}")

    if manifest_path:
        print(f"Undo log saved: {manifest_path}")
        print("To reverse this run, execute: python organizer.py --undo")


def undo_latest():
    """Reverse the latest logged run, without overwriting files."""
    if not LOG_DIR.exists():
        print("No organizer history found.")
        return

    manifests = sorted(LOG_DIR.glob("run_*.json"), reverse=True)
    if not manifests:
        print("No organizer history found.")
        return

    manifest_path = manifests[0]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read undo log: {error}")
        return

    moves = manifest.get("moves", [])
    restored = 0
    skipped = 0

    print(f"Undoing run: {manifest.get('created_at', manifest_path.name)}")

    # Reverse order is safer when moves have related paths.
    for item in reversed(moves):
        current = Path(item["destination"])
        original = Path(item["source"])

        if not current.exists():
            print(f"[NOT FOUND] {current}")
            skipped += 1
            continue

        if original.exists():
            print(f"[ALREADY EXISTS] Cannot restore over: {original}")
            skipped += 1
            continue

        try:
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(current), str(original))
            print(f"[RESTORED] {original.name}")
            restored += 1
        except (OSError, shutil.Error) as error:
            print(f"[FAILED] {current.name}: {error}")
            skipped += 1

    print("\n========== UNDO RESULTS ==========")
    print(f"Restored: {restored}")
    print(f"Skipped/failed: {skipped}")

    # Keep the log as history; a second undo will safely skip missing files.


def main():
    parser = argparse.ArgumentParser(
        description="Safely organize files from Desktop and Downloads."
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

    args = parser.parse_args()

    if args.undo:
        undo_latest()
        return

    plan, skipped = build_plan()

    if args.apply:
        show_plan(plan, skipped)
        if not plan:
            return

        answer = input(
            "\nThis will move the listed files into Organized. "
            "Continue? Type YES: "
        ).strip()

        if answer == "YES":
            apply_plan(plan)
        else:
            print("Cancelled. No files were moved.")
    else:
        show_plan(plan, skipped)
        print("\nTo move these files, run:")
        print("python organizer.py --apply")


if __name__ == "__main__":
    main()
