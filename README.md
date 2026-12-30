# S-organizer

A safe, reversible file organizer for **Windows** and **Termux (Android)**.
Scans your Desktop, Downloads, and (on Termux) Android shared folders,
classifies files into categories (Pictures, Documents, Music, Development, …),
and moves them into a single destination folder — with one-click undo.

![status](https://img.shields.io/badge/platform-Windows%20%7C%20Termux-blue)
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
- **GUI on desktop, CLI everywhere** — Termux and headless environments get
  the full CLI; Windows gets the desktop UI too.

## Installation

### Desktop (Windows) with GUI

```bash
pip install "s-organizer-tool[gui]"
```

### Termux (Android) / CLI only

```bash
pip install s-organizer-tool
```

Requires Python 3.10+. The GUI extra additionally needs `tkinter` (bundled
with the official Windows Python installer).

## Usage

### Desktop GUI

```bash
s-organizer
s-organizer --gui      # same thing, explicit flag
```

If the GUI is unavailable (Termux, headless Linux, missing `customtkinter`),
`s-organizer` prints a friendly message pointing you at `s-organizer-cli`
instead of crashing.

### Command line (works everywhere)

```bash
s-organizer-cli                 # preview only
s-organizer-cli --cli           # same, explicit flag
s-organizer-cli --apply         # move files
s-organizer-cli --undo          # reverse the last applied run
s-organizer-cli --show-destination
s-organizer-cli --set-destination "D:\Organized"
s-organizer-cli --set-destination default
```

### Termux (Android)

Termux has no display server by default, so use the CLI:

```bash
pkg install python
pip install s-organizer-tool

termux-setup-storage        # one-time: grants access to shared storage

s-organizer-cli             # preview
s-organizer-cli --apply     # move
s-organizer-cli --undo      # reverse
```

After `termux-setup-storage`, the following Android folders are scanned
automatically (when they exist):

- `/storage/emulated/0/Download`
- `/storage/emulated/0/Documents`
- `/storage/emulated/0/DCIM/Camera`
- `/storage/emulated/0/Pictures`
- `/storage/emulated/0/Movies`
- `/storage/emulated/0/Music`

On Termux, `s-organizer --gui` will not launch a window — it prints a
message telling you to use `s-organizer-cli`. (Installing `python-tkinter`
and an X11 environment is possible but not required.)

## Where your data lives

| Path | What |
|------|------|
| `~/.s-organizer/config.json` | Destination folder setting |
| `~/.s-organizer/logs/run_*.json` | Undo manifests |
| `~/Organized/` (default) | Organized files, by category |

Deleting `~/.s-organizer/` resets everything (config + undo history).

## What gets scanned

Desktop / Windows:

- `~/Desktop` and `~/OneDrive/Desktop`
- `~/Downloads` and `~/OneDrive/Downloads`

Termux / Android (when present, after `termux-setup-storage`):

- `/storage/emulated/0/Download`, `Documents`, `DCIM/Camera`,
  `Pictures`, `Movies`, `Music`

Symlinks and system junk (`desktop.ini`, `Thumbs.db`, `.DS_Store`) are skipped.

## Safety

- Nothing is moved until you click **Apply** (or run with `--apply` and
  type `YES`).
- Files whose names match sensitive patterns
  (`*.env`, `credentials.json`, `id_rsa`, `*password*`, `*secret*`,
  `*recovery-code*`, `firebase-adminsdk*`, …) are left untouched and shown
  in the **Skipped** tab / output.
- Existing files at the destination are never overwritten.
- Undo refuses to clobber files that already exist at the original path.

## Development

```bash
git clone https://github.com/Sizasutfu/S-organizer
cd S-organizer
python -m venv .venv
# Windows:
.\.venv\Scripts\Activate.ps1
# macOS / Linux / Termux:
source .venv/bin/activate

pip install -e ".[gui,dev]"
```

Run from source:

```bash
python -m organizer.organizer_gui      # desktop GUI
python -m organizer.organizer_cli      # CLI
python -m organizer.launcher           # s-organizer entry point
```

## License

MIT — see [LICENSE](https://github.com/Sizasutfu/s_py_editor/blob/main/LICENSE) for details.