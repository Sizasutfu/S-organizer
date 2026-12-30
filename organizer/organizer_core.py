"""organizer_core.py — pure logic for S-organizer."""
from __future__ import annotations

import json
import os
import shutil
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

HOME = Path.home()

# Fallback destination when nothing better is available.
# On Windows/desktop this is also the default destination.
DEFAULT_ORGANIZED_ROOT = HOME / "Organized"

# App data (config + undo logs) lives in a fixed location so undo keeps
# working even after the user changes their destination folder.
APP_DIR = HOME / ".s-organizer"
CONFIG_PATH = APP_DIR / "config.json"
LOG_DIR = APP_DIR / "logs"

# Pre-rename location (British spelling) — migrated once on first run.
_LEGACY_APP_DIR = HOME / ".s-organiser"


# ---------------- Termux helpers ----------------

def is_termux() -> bool:
    """True when running inside Termux on Android."""
    return (
        "TERMUX_VERSION" in os.environ
        or "com.termux" in os.environ.get("PREFIX", "")
    )


def termux_shared_storage() -> Path | None:
    """Writable Android shared-storage root, or None if not available.

    Termux exposes it as ``~/storage/shared`` after ``termux-setup-storage``.
    On some devices the raw mount is ``/storage/emulated/0`` or ``/sdcard``.
    """
    if not is_termux():
        return None

    candidates = (
        HOME / "storage" / "shared",   # canonical Termux symlink
        Path("/storage/emulated/0"),
        Path("/sdcard"),
    )
    for candidate in candidates:
        try:
            if candidate.exists() and os.access(candidate, os.W_OK):
                return candidate
        except OSError:
            continue
    return None


def default_organized_root() -> Path:
    """Default destination for the current platform.

    - Termux (with shared storage): <shared>/Organized — visible in the
      Android file manager.
    - Termux (without termux-setup-storage): ~/Organized (fallback; warn user).
    - Desktop (Windows): ~/Organized.
    """
    shared = termux_shared_storage()
    if shared is not None:
        return shared / "Organized"
    return DEFAULT_ORGANIZED_ROOT


def _termux_source_folders() -> list[Path]:
    """Android shared-storage folders to scan, when running under Termux."""
    shared = termux_shared_storage()
    if shared is None:
        return []

    candidates = [
        shared / "Download",
        shared / "Downloads",
        shared / "Documents",
        shared / "DCIM" / "Camera",
        shared / "Pictures",
        shared / "Movies",
        shared / "Music",
    ]
    return [p for p in candidates if p.exists()]


SOURCE_FOLDERS = [
    p for p in (
        HOME / "Desktop",
        HOME / "OneDrive" / "Desktop",
        HOME / "Downloads",
        HOME / "OneDrive" / "Downloads",
        *_termux_source_folders(),
    ) if p.exists()
]

FILE_TYPES = {
    "Pictures": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".ico"},
    "Music": {".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"},
    "Documents": {".pdf", ".docx", ".doc", ".txt", ".xlsx", ".xls",
                  ".pptx", ".ppt", ".csv", ".md", ".rtf", ".odt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Installers": {".exe", ".msi"},
    "Android Apps": {".apk", ".aab"},
    "Music Projects/FL Studio": {".flp"},
    "Music Projects/MIDI": {".mid", ".midi"},
    "Development/Python": {".py", ".pyw", ".ipynb"},
    "Development/Web": {".js", ".jsx", ".ts", ".tsx", ".html", ".css",
                        ".scss", ".vue", ".svelte", ".php"},
    "Development/Database": {".sql", ".sqlite", ".sqlite3", ".db"},
    "Development/Other": {".java", ".c", ".cpp", ".h", ".cs", ".go",
                          ".rs", ".rb", ".sh", ".bat", ".ps1",
                          ".json", ".xml", ".yml", ".yaml", ".toml"},
    "Shortcuts": {".lnk", ".url"},
}

SENSITIVE_NAME_PARTS = (
    "recovery-code", "recovery_code", "recovery codes",
    "password", "secret", "private-key", "private_key",
    "service-account", "service_account", "firebase-adminsdk",
)
SENSITIVE_EXACT_NAMES = {
    "google-services.json", "credentials.json", "id_rsa", "id_ed25519",
}
SYSTEM_JUNK = {".ds_store", "desktop.ini", "thumbs.db", ".localized"}
UNKNOWN_CATEGORY = "Review"


# ---------------- configuration ----------------

def _migrate_legacy_app_data() -> None:
    """One-time move from ~/.s-organiser to ~/.s-organizer."""
    if _LEGACY_APP_DIR.exists() and not APP_DIR.exists():
        try:
            shutil.move(str(_LEGACY_APP_DIR), str(APP_DIR))
        except OSError:
            pass


def _load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_config(cfg: dict) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass


def get_organized_root() -> Path:
    """Current destination.

    Priority: explicit user setting in config.json, otherwise the
    platform default (shared storage on Termux, ~/Organized on desktop).
    """
    raw = _load_config().get("organized_root")
    if raw:
        return Path(raw).expanduser()
    return default_organized_root()


def set_organized_root(path: Path | str) -> None:
    cfg = _load_config()
    cfg["organized_root"] = str(Path(path).expanduser())
    _save_config(cfg)


def reset_organized_root() -> None:
    """Revert to the platform default."""
    cfg = _load_config()
    cfg.pop("organized_root", None)
    _save_config(cfg)


# ---------------- dataclasses ----------------

@dataclass(frozen=True)
class Move:
    source: Path
    destination: Path
    category: str


@dataclass
class Plan:
    moves: list[Move] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)


@dataclass
class ApplyResult:
    completed: list[Move] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)
    manifest_path: Path | None = None


# ---------------- classification ----------------

def is_sensitive(p: Path) -> bool:
    name = p.name.lower()
    if name == ".env" or name.startswith(".env."):
        return True
    if name in SENSITIVE_EXACT_NAMES:
        return True
    return any(part in name for part in SENSITIVE_NAME_PARTS)


def is_junk(p: Path) -> bool:
    return p.name.lower() in SYSTEM_JUNK


def get_category(p: Path) -> str:
    ext = p.suffix.lower()
    for cat, exts in FILE_TYPES.items():
        if ext in exts:
            return cat
    return UNKNOWN_CATEGORY


def unique_destination(path: Path, reserved: set[Path] | None = None) -> Path:
    reserved = reserved or set()
    if not path.exists() and path not in reserved:
        return path
    counter = 1
    while True:
        cand = path.with_name(f"{path.stem} ({counter}){path.suffix}")
        if not cand.exists() and cand not in reserved:
            return cand
        counter += 1


def find_files() -> tuple[list[Path], list[tuple[Path, str]]]:
    files, errors = [], []
    for source in SOURCE_FOLDERS:
        if not source.exists():
            continue
        try:
            for item in source.iterdir():
                if item.is_symlink():
                    errors.append((item, "Symlink – skipped"))
                elif item.is_file():
                    files.append(item)
        except PermissionError as e:
            errors.append((source, f"No access: {e}"))
    return files, errors


def build_plan() -> Plan:
    plan = Plan()
    files, errors = find_files()
    plan.skipped.extend(errors)

    root = get_organized_root()
    reserved: set[Path] = set()
    for f in files:
        if is_junk(f):
            continue
        if is_sensitive(f):
            plan.skipped.append((f, "Possible sensitive file"))
            continue
        cat = get_category(f)
        dest = unique_destination(root / cat / f.name, reserved)
        reserved.add(dest)
        plan.moves.append(Move(f, dest, cat))
    return plan


# ---------------- apply / undo ----------------

def _move_with_retry(src: Path, dst: Path, attempts: int = 3, delay: float = 0.4):
    for i in range(attempts):
        try:
            shutil.move(str(src), str(dst))
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay)


def _save_manifest(moves: list[Move]) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = LOG_DIR / f"run_{ts}.json"
    payload = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "organized_root": str(get_organized_root()),
        "moves": [
            {"source": str(m.source), "destination": str(m.destination)}
            for m in moves
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def apply_plan(
    plan: Plan,
    on_progress: Callable[[int, int, Move, bool, str], None] | None = None,
) -> ApplyResult:
    result = ApplyResult()
    total = len(plan.moves)
    try:
        for i, move in enumerate(plan.moves, start=1):
            if not move.source.exists():
                result.failed.append((move.source, "Source no longer exists"))
                if on_progress:
                    on_progress(i, total, move, False, "Source no longer exists")
                continue

            dest = unique_destination(move.destination)
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                _move_with_retry(move.source, dest)
                result.completed.append(Move(move.source, dest, move.category))
                if on_progress:
                    on_progress(i, total, move, True, "")
            except (OSError, shutil.Error) as e:
                result.failed.append((move.source, str(e)))
                if on_progress:
                    on_progress(i, total, move, False, str(e))
    finally:
        if result.completed:
            result.manifest_path = _save_manifest(result.completed)
    return result


def _migrate_legacy_logs() -> None:
    """One-time copy from the old ~/Organized/.organizer_logs location."""
    legacy = DEFAULT_ORGANIZED_ROOT / ".organizer_logs"
    if not legacy.exists():
        return
    if LOG_DIR.exists() and any(LOG_DIR.glob("run_*.json")):
        return
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        for f in legacy.glob("run_*.json"):
            shutil.copy2(f, LOG_DIR / f.name)
    except OSError:
        pass


def undo_latest() -> tuple[int, int, Path | None]:
    """Return (restored, skipped, manifest_used)."""
    _migrate_legacy_logs()

    if not LOG_DIR.exists():
        return 0, 0, None
    manifests = sorted(LOG_DIR.glob("run_*.json"), reverse=True)
    if not manifests:
        return 0, 0, None

    manifest_path = manifests[0]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0, 0, manifest_path

    restored = skipped = 0
    moves = manifest.get("moves", [])
    for item in reversed(moves):
        current = Path(item["destination"])
        original = Path(item["source"])
        if not current.exists() or original.exists():
            skipped += 1
            continue
        try:
            original.parent.mkdir(parents=True, exist_ok=True)
            _move_with_retry(current, original)
            restored += 1
        except (OSError, shutil.Error):
            skipped += 1

    if restored and restored + skipped == len(moves):
        manifest_path.rename(manifest_path.with_name(manifest_path.stem + ".undone.json"))
    return restored, skipped, manifest_path


# Migrate old config/log dir as soon as the module is imported.
_migrate_legacy_app_data()