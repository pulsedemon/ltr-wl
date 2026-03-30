"""Standalone entry point with preconfigured message for PyInstaller builds.

The message is injected at build time by ``build_executable.py`` which
rewrites the ``MESSAGE`` constant before invoking PyInstaller.
"""

from __future__ import annotations

from .app import run

MESSAGE = "YOUR MESSAGE HERE"


def main() -> None:
    """Launch the TV wall with the preconfigured message."""
    run(MESSAGE)


if __name__ == "__main__":
    main()
