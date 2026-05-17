#!/usr/bin/env python3
"""Convert google/skills Agent Skills into Hermes-compatible skills.

Design goals:
- Preserve upstream content and support files.
- Prefix generated skill names with `google-` to avoid conflicts.
- Write generated output to an isolated tree (`dist/google`).
- Maintain a manifest so future updates are deterministic and auditable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML is required: python3 -m pip install pyyaml", file=sys.stderr)
    raise

MAX_DESCRIPTION_LENGTH = 1024
MAX_SKILL_CONTENT_CHARS = 100_000
ALLOWED_SUPPORT_DIRS = {"references", "reference", "templates", "scripts", "assets"}


def run(cmd: list[str], cwd: Path | None = None) -> str:
    proc = subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True)
    return proc.stdout.strip()


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "skill"


def prefixed_name(name: str) -> str:
    base = slugify(name)
    if base.startswith("google-"):
        return base[:64]
    return f"google-{base}"[:64].rstrip("-")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def split_frontmatter(content: str, path: Path) -> tuple[dict[str, Any], str]:
    if not content.startswith("---"):
        raise ValueError(f"{path} missing YAML frontmatter")
    match = re.search(r"\n---\s*\n", content[3:])
    if not match:
        raise ValueError(f"{path} missing closing frontmatter delimiter")
    end = match.start() + 3
    fm_text = content[3:end]
    body = content[match.end() + 3 :]
    fm = yaml.safe_load(fm_text) or {}
    if not isinstance(fm, dict):
        raise ValueError(f"{path} frontmatter is not a mapping")
    return fm, body.lstrip("\n")


def normalize_description(raw: Any, fallback_name: str) -> str:
    desc = str(raw or f"Use when working with Google {fallback_name} skills.").strip()
    desc = re.sub(r"\s+", " ", desc)
    if not desc.lower().startswith("use when"):
        desc = f"Use when working with Google Cloud or Google product workflows. Upstream: {desc}"
    if len(desc) > MAX_DESCRIPTION_LENGTH:
        desc = desc[: MAX_DESCRIPTION_LENGTH - 1].rstrip() + "…"
    return desc


def build_frontmatter(upstream_fm: dict[str, Any], generated_name: str, source_rel: str, upstream_commit: str) -> dict[str, Any]:
    upstream_name = str(upstream_fm.get("name") or generated_name)
    tags = ["google", "generated", "upstream"]
    if "cloud" in source_rel.split("/"):
        tags.append("google-cloud")
    return {
        "name": generated_name,
        "description": normalize_description(upstream_fm.get("description"), upstream_name),
        "version": "1.0.0",
        "author": "Google / converted for Hermes",
        "license": "Apache-2.0",
        "metadata": {
            "hermes": {
                "tags": tags,
                "related_skills": ["cloud-cli-auth"],
                "source": {
                    "repo": "google/skills",
                    "path": source_rel,
                    "commit": upstream_commit,
                    "upstream_name": upstream_name,
                    "generated": True,
                },
            }
        },
    }


def render_skill(fm: dict[str, Any], body: str, upstream_name: str, source_rel: str) -> str:
    header = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
    provenance = (
        f"\n\n> Converted from Google Agent Skill `{upstream_name}` "
        f"at `google/skills/{source_rel}`. Generated file: edit upstream or converter, not this output directly.\n"
    )
    return f"---\n{header}\n---\n\n{body.rstrip()}\n{provenance}"


def copy_support_files(src_skill_dir: Path, dst_skill_dir: Path) -> list[dict[str, str]]:
    copied: list[dict[str, str]] = []
    for child in src_skill_dir.iterdir():
        if not child.is_dir() or child.name not in ALLOWED_SUPPORT_DIRS:
            continue
        # Normalize Google's singular `reference` to Hermes-friendly `references`.
        dst_name = "references" if child.name == "reference" else child.name
        dst_child = dst_skill_dir / dst_name
        if dst_child.exists():
            shutil.rmtree(dst_child)
        shutil.copytree(child, dst_child)
        for path in sorted(p for p in dst_child.rglob("*") if p.is_file()):
            copied.append({
                "path": path.relative_to(dst_skill_dir).as_posix(),
                "sha256": sha256_file(path),
            })
    return copied


def acquire_source(source: str, ref: str, workdir: Path) -> tuple[Path, str]:
    src_path = Path(source).expanduser()
    if src_path.exists():
        commit = run(["git", "rev-parse", "HEAD"], cwd=src_path) if (src_path / ".git").exists() else "local"
        return src_path.resolve(), commit

    checkout = workdir / "google-skills"
    run(["git", "clone", "--depth", "1", "--branch", ref, source, str(checkout)])
    commit = run(["git", "rev-parse", "HEAD"], cwd=checkout)
    return checkout, commit


def convert(source: str, output: Path, ref: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="google-skills-") as tmp:
        src_root, upstream_commit = acquire_source(source, ref, Path(tmp))
        skills_root = src_root / "skills"
        if not skills_root.exists():
            raise SystemExit(f"No skills/ directory found in {src_root}")

        if output.exists():
            shutil.rmtree(output)
        output.mkdir(parents=True, exist_ok=True)

        manifest: dict[str, Any] = {
            "schema": 1,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "ref": ref,
            "upstream_commit": upstream_commit,
            "namespace": "google",
            "conflict_policy": "prefix skill names with google- and write only under dist/google",
            "skills": [],
        }

        for skill_md in sorted(skills_root.rglob("SKILL.md")):
            source_rel = skill_md.relative_to(src_root).as_posix()
            raw = skill_md.read_text(encoding="utf-8")
            upstream_fm, body = split_frontmatter(raw, skill_md)
            upstream_name = str(upstream_fm.get("name") or skill_md.parent.name)
            generated_name = prefixed_name(upstream_name)
            dst_dir = output / generated_name
            dst_dir.mkdir(parents=True, exist_ok=True)

            fm = build_frontmatter(upstream_fm, generated_name, source_rel, upstream_commit)
            rendered = render_skill(fm, body, upstream_name, source_rel)
            if len(rendered) > MAX_SKILL_CONTENT_CHARS:
                raise ValueError(f"Generated {generated_name} exceeds Hermes size limit")
            (dst_dir / "SKILL.md").write_text(rendered, encoding="utf-8")
            support_files = copy_support_files(skill_md.parent, dst_dir)

            manifest["skills"].append({
                "name": generated_name,
                "upstream_name": upstream_name,
                "source_path": source_rel,
                "output_path": (dst_dir / "SKILL.md").relative_to(output).as_posix(),
                "sha256": sha256_text(rendered),
                "support_files": support_files,
            })

        (output / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="https://github.com/google/skills.git", help="Git URL or local checkout path")
    parser.add_argument("--ref", default="main", help="Git ref/branch when cloning")
    parser.add_argument("--output", type=Path, default=Path("dist/google"))
    args = parser.parse_args()

    manifest = convert(args.source, args.output, args.ref)
    print(f"Converted {len(manifest['skills'])} skills from {manifest['upstream_commit']} into {args.output}")
    for skill in manifest["skills"]:
        print(f"- {skill['name']} <= {skill['source_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
