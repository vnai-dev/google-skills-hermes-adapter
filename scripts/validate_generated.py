#!/usr/bin/env python3
"""Validate generated Hermes skill tree."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML is required: python3 -m pip install pyyaml", file=sys.stderr)
    raise

MAX_DESCRIPTION_LENGTH = 1024
MAX_SKILL_CONTENT_CHARS = 100_000


def validate_skill(path: Path) -> list[str]:
    errors: list[str] = []
    content = path.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return [f"{path}: missing opening frontmatter"]
    match = re.search(r"\n---\s*\n", content[3:])
    if not match:
        return [f"{path}: missing closing frontmatter"]
    fm_text = content[3 : match.start() + 3]
    body = content[match.end() + 3 :].strip()
    try:
        fm = yaml.safe_load(fm_text)
    except Exception as exc:  # noqa: BLE001
        return [f"{path}: invalid YAML: {exc}"]
    if not isinstance(fm, dict):
        errors.append(f"{path}: frontmatter must be mapping")
        return errors
    name = fm.get("name")
    desc = fm.get("description")
    if not name:
        errors.append(f"{path}: missing name")
    elif len(str(name)) > 64:
        errors.append(f"{path}: name too long")
    if not desc:
        errors.append(f"{path}: missing description")
    elif len(str(desc)) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"{path}: description too long")
    if not body:
        errors.append(f"{path}: empty body")
    if len(content) > MAX_SKILL_CONTENT_CHARS:
        errors.append(f"{path}: content too large")
    meta = fm.get("metadata", {}).get("hermes", {}) if isinstance(fm.get("metadata"), dict) else {}
    if not meta.get("source", {}).get("generated"):
        errors.append(f"{path}: missing metadata.hermes.source.generated")
    return errors


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dist/google")
    manifest = root / "MANIFEST.json"
    errors: list[str] = []
    if not manifest.exists():
        errors.append(f"{manifest}: missing")
    else:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        names = [s["name"] for s in data.get("skills", [])]
        if len(names) != len(set(names)):
            errors.append("manifest has duplicate generated names")
        for name in names:
            if not name.startswith("google-"):
                errors.append(f"{name}: generated name must start with google-")
            skill_path = root / name / "SKILL.md"
            if not skill_path.exists():
                errors.append(f"{skill_path}: missing")

    for skill_md in sorted(root.glob("google-*/SKILL.md")):
        errors.extend(validate_skill(skill_md))

    if errors:
        print("Validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Validation passed for {len(list(root.glob('google-*/SKILL.md')))} generated skills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
