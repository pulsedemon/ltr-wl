"""Entry point: python -m src "YOUR MESSAGE" """

from __future__ import annotations

import argparse

from . import io_npy
from .app import run


def main() -> None:
    parser = argparse.ArgumentParser(description="Glitchy TV wall")
    parser.add_argument("text", type=str, help="message to display across the TV grid")
    parser.add_argument("--preset", type=str, help="path to a .npy preset file")
    args = parser.parse_args()

    initial_state = None
    if args.preset:
        initial_state = io_npy.load_preset(args.preset)

    run(args.text, initial_state)


main()
