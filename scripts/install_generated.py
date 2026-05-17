#!/usr/bin/env python3
"""Install generated Google Hermes skills into a local Hermes skills directory.

Defaults are dry-run. Use --apply to mutate the target.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def copy_tree(src: Path, dst: Path, apply: bool) -> None:
    if not src.exists():
        raise SystemExit(f"Source does not exist: {src}")
    print(f"Source: {src}")
    print(f"Target: {dst}")
    print(f"Mode: {'APPLY' if apply else 'DRY-RUN'}")
    for skill_dir in sorted(src.glob("google-*")):
        if not skill_dir.is_dir():
            continue
        target = dst / skill_dir.name
        action = "update" if target.exists() else "create"
        print(f"{action}: {target}")
        if apply:
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(skill_dir, target)
    manifest = src / "MANIFEST.json"
    if manifest.exists():
        print(f"copy: {dst / 'MANIFEST.json'}")
        if apply:
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(manifest, dst / "MANIFEST.json")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("dist/google"))
    parser.add_argument("--target", type=Path, default=Path("/opt/data/skills/google"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    copy_tree(args.source, args.target, args.apply)
    if not args.apply:
        print("Dry run only. Re-run with --apply to install.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
