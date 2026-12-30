# S-organiser

A safe, reversible file organizer for Windows. Scans your Desktop and
Downloads, classifies files into categories (Pictures, Documents, Music,
Development, …), and moves them into a single destination folder — with
one-click undo.

![status](https://img.shields.io/badge/platform-Windows-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)

## Features

- **Safe by default** — previews every move before touching a file.
- **Reversible** — every run writes a JSON manifest; undo restores files to
  their original locations.
- **Custom destination** — pick any folder; the choice is remembered.
- **Sensitive-file guard** — files that look like credentials or secrets
  (`*.env`, `credentials.json`, `*password*`, …) are never moved.
- **Category tree** — files land in `Pictures/`, `Documents/`, `Music/`,
  `Videos/`, `Archives/`, `Installers/`, `Android Apps/`,
  `Development/{Python,Web,Database,Other}/`, `Music Projects/{FL Studio,MIDI}/`,
  and a `Review/` bucket for unknown extensions.
- **Manual scan** — no background watcher; you trigger scans when you want.
- **Per-folder select-all** — tick a category header to toggle every file in it.
- **No overwrites** — name clashes get ` (1)`, ` (2)`, … suffixes.

## Installation

```bash
pip install s-organiser
```

Requires Python 3.10+ and `tkinter` (bundled with the official Windows
Python installer).

## Usage

### Desktop app

```bash
s-organiser
```

Or, from a checkout:

```bash
python -m organizer_gui
```

1. Click **Scan** — the Preview tab lists every file that will be moved,
   grouped by category.
2. Untick anything you'd rather leave where it is (or use a category header
   checkbox to toggle a whole folder).
3. Click **Apply selected** and confirm.
4. Changed your mind? Click **Undo last run**.

The destination defaults to `~/Organized`. Click **Change…** in the header
to pick a different folder — the choice is saved to
`~/.s-organiser/config.json` and remembered on the next launch.

### Command line

```bash
s-organiser-cli          # preview only
s-organiser-cli --apply  # move files
s-organiser-cli --undo   # reverse the last applied run
```

## Where your data lives

| Path | What |
|------|------|
| `~/.s-organiser/config.json` | Destination folder setting |
| `~/.s-organiser/logs/run_*.json` | Undo manifests |
| `~/Organized/` (default) | Organized files, by category |

Deleting `~/.s-organiser/` resets everything (config + undo history).

## What gets scanned

- `~/Desktop` and `~/OneDrive/Desktop`
- `~/Downloads` and `~/OneDrive/Downloads`

Symlinks and system junk (`desktop.ini`, `Thumbs.db`, `.DS_Store`) are skipped.

## Safety

- Nothing is moved until you click **Apply** and confirm.
- Files whose names match sensitive patterns
  (`*.env`, `credentials.json`, `id_rsa`, `*password*`, `*secret*`,
  `*recovery-code*`, `firebase-adminsdk*`, …) are left untouched and shown
  in the **Skipped** tab.
- Existing files at the destination are never overwritten.
- Undo refuses to clobber files that already exist at the original path.

## Development

```bash
git clone https://github.com/Sizasutfu/s-organiser
cd s-organiser
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Run the GUI from source:

```bash
python organizer_gui.py
```

## License

MIT