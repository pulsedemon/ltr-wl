"""Entry point: python -m src"""

import argparse

from . import io_npy
from .app import run


def main() -> None:
    parser = argparse.ArgumentParser(description="128×128 psychedelic 3D window")
    parser.add_argument("--preset", type=str, help="path to a .npy preset file")
    args = parser.parse_args()

    initial_state = None
    if args.preset:
        initial_state = io_npy.load_preset(args.preset)

    run(initial_state)


main()
