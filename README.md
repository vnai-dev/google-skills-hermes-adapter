# google-skills-hermes-adapter

Convert Google's official [`google/skills`](https://github.com/google/skills) repository into Hermes-compatible skills with deterministic namespacing and an update manifest.

## Why

Google skills use the Agent Skills format, which is close to Hermes `SKILL.md` but not identical to Hermes conventions. This adapter keeps upstream content intact where possible while adding Hermes metadata, category placement, source provenance, and conflict-safe names.

## Conflict policy

Generated skills are written under:

```text
dist/google/<skill-name>/SKILL.md
```

Each generated skill name is prefixed with `google-`, for example:

```text
google-cloud-run-basics
google-cloud-sql-basics
google-gke-basics
```

This avoids conflicts with hand-authored Hermes skills like `devops/cloud-run` or `cloud-cli-auth`.

A manifest is written to:

```text
dist/google/MANIFEST.json
```

It records upstream path, upstream commit, content hash, generated name, and copied support files. Future updates overwrite only generated files listed in this manifest.

## Quick start

```bash
python3 scripts/convert_google_skills.py \
  --source https://github.com/google/skills.git \
  --output dist/google

python3 scripts/validate_generated.py dist/google
```

For a local checkout:

```bash
python3 scripts/convert_google_skills.py \
  --source /tmp/google-skills-inspect \
  --output dist/google
```

## Install into Hermes user skills

Preview first:

```bash
rsync -avn dist/google/ /opt/data/skills/google/
```

Install/update generated Google skills:

```bash
rsync -av --delete dist/google/ /opt/data/skills/google/
```

Do not install generated files into hand-authored categories unless you intentionally want mixed ownership.

## Automatic updates

`update-google-skills.workflow.yml` is included as a ready-to-enable GitHub Actions workflow template. Move it to `.github/workflows/update-google-skills.yml` after pushing with a GitHub token that has the `workflow` scope.

The workflow runs weekly and on demand. It:

1. Checks out this adapter repo.
2. Runs the converter against `google/skills@main`.
3. Validates generated Hermes skills.
4. Opens a PR with changed generated files.

Because generated files are isolated under `dist/google/`, upstream updates do not overwrite local hand-authored skills.

## License

Adapter code in this repository can be licensed separately by the owner. Generated skill content derives from `google/skills`, which is Apache-2.0 per upstream.
