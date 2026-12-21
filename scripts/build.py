# SPDX-License-Identifier: GPL-3.0-or-later
"""Package the extension as dist/nostalgia-<version>.zip, ready for Install from Disk.

Usage: python scripts/build.py

Equivalent to `blender --command extension build`, without needing Blender.
"""

import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "nostalgia"
DIST = ROOT / "dist"
EXCLUDED_DIRS = {"__pycache__"}


def read_version():
    manifest = (SOURCE / "blender_manifest.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', manifest, re.MULTILINE)
    if match is None:
        sys.exit("version not found in blender_manifest.toml")
    return match.group(1)


def main():
    version = read_version()
    DIST.mkdir(exist_ok=True)
    target = DIST / f"nostalgia-{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(SOURCE.rglob("*")):
            if path.is_dir():
                continue
            if EXCLUDED_DIRS.intersection(path.relative_to(SOURCE).parts):
                continue
            archive.write(path, path.relative_to(SOURCE).as_posix())
    print(target)


if __name__ == "__main__":
    main()
