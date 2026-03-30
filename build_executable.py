"""Build a single ltr-wl executable with a preconfigured message.

Usage:
    python build_executable.py "YOUR MESSAGE"
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

STANDALONE_PATH = Path(__file__).parent / "ltr_wl" / "standalone.py"
SPEC_PATH = Path(__file__).parent / "ltr_wl.spec"
SENTINEL = 'MESSAGE = "YOUR MESSAGE HERE"'


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a preconfigured ltr-wl executable",
    )
    parser.add_argument("message", type=str, help="message to bake into the executable")
    args = parser.parse_args()

    # Read, patch, build, restore
    original = STANDALONE_PATH.read_text()
    if SENTINEL not in original:
        print("Error: sentinel not found in standalone.py", file=sys.stderr)
        sys.exit(1)

    escaped = args.message.replace("\\", "\\\\").replace('"', '\\"')
    patched = original.replace(SENTINEL, f'MESSAGE = "{escaped}"')
    STANDALONE_PATH.write_text(patched)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "PyInstaller", str(SPEC_PATH), "--noconfirm"],
            check=False,
        )
    finally:
        # Always restore the original file
        STANDALONE_PATH.write_text(original)

    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
