# Google Skills → Hermes Skills Design

## Source

Upstream: `https://github.com/google/skills`

Current upstream layout inspected:

```text
skills/cloud/<skill-name>/SKILL.md
skills/cloud/<skill-name>/references/*.md
skills/cloud/<skill-name>/assets/*
```

There are currently 13 upstream skills, including Cloud Run, Cloud SQL, GKE, Firebase, BigQuery, AlloyDB, Gemini API, and Google Cloud WAF recipes.

## Conversion rules

1. Read every upstream `skills/**/SKILL.md`.
2. Parse YAML frontmatter and body.
3. Generate Hermes-compatible frontmatter:
   - `name`: `google-<upstream-name>`
   - `description`: upstream description normalized to start with `Use when ...` and capped at 1024 chars
   - `version`: `1.0.0`
   - `author`: `Google / converted for Hermes`
   - `license`: `Apache-2.0`
   - `metadata.hermes.tags`: `google`, `generated`, `upstream`, and `google-cloud` when applicable
   - `metadata.hermes.source`: upstream repo/path/commit/name
4. Preserve upstream Markdown body.
5. Append a provenance footer.
6. Copy support files from allowed dirs:
   - `references/`
   - `reference/` → normalized to `references/`
   - `templates/`
   - `scripts/`
   - `assets/`
7. Write `MANIFEST.json` with hashes and upstream commit.

## Conflict avoidance

- Generated tree is isolated at `dist/google/`.
- Generated skill names are prefixed with `google-`.
- Updates delete/recreate only the generated output directory.
- Installation into Hermes should target `/opt/data/skills/google/`, not existing hand-authored categories.

## Future improvement ideas

- Add a curated overlay system:

```text
overlays/google-cloud-run-basics/SKILL.patch.md
```

This would allow Peter-specific additions without editing generated files.

- Add upstream diff summary in PR body.
- Add a script to install generated skills into Hermes local skill dir with a dry-run default.
- Add a conflict scanner comparing generated names against current `skills_list` output.
