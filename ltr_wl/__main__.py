"""Entry point: python -m ltr_wl "YOUR MESSAGE" """

from __future__ import annotations

import argparse

import setproctitle

from . import io_npy
from .app import run

APP_NAME = "thisisnotavirus"


def main() -> None:
    setproctitle.setproctitle(APP_NAME)
    parser = argparse.ArgumentParser(description="Glitchy TV wall")
    parser.add_argument("text", type=str, help="message to display across the TV grid")
    parser.add_argument("--preset", type=str, help="path to a .npy preset file")
    parser.add_argument(
        "--profile", action="store_true", help="enable per-phase timing"
    )
    args = parser.parse_args()

    initial_state = None
    if args.preset:
        try:
            initial_state = io_npy.load_preset(args.preset)
        except (FileNotFoundError, TypeError, ValueError, OSError) as exc:
            parser.error(f"Failed to load preset: {exc}")

    run(args.text, initial_state, profile=args.profile)


if __name__ == "__main__":
    main()
