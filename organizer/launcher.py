"""Launcher for the `s-organizer` command.

- On a desktop with customtkinter + tkinter + a display: opens the GUI.
- On Termux / headless / missing GUI deps: prints a clear message and
  points the user at the CLI instead of crashing with an ImportError.
"""
from __future__ import annotations

import sys


def gui_available() -> bool:
    try:
        import tkinter  # noqa: F401
        import customtkinter  # noqa: F401
        return True
    except Exception:
        return False


def _no_gui_message() -> None:
    print("GUI mode is not available in this environment.")
    print("On Termux, use the CLI instead:  s-organizer-cli")
    print("On desktop, install the GUI extra: pip install 's-organizer-tool[gui]'")
    print("Then run: s-organizer")
    sys.exit(1)


def main() -> None:
    if not gui_available():
        _no_gui_message()
        return

    try:
        from .organizer_gui import main as gui_main
        gui_main()
    except Exception as e:
        # e.g. tkinter.TclError: no display name and no $DISPLAY
        print(f"Could not start the GUI: {e}")
        print("Use the CLI instead: s-organizer-cli")
        sys.exit(1)


if __name__ == "__main__":
    main()