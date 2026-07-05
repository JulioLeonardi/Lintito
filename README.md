# Lintito
Diff checking, feedback providing, architecture enforcing LLM-wrapper tool

## Local testing

Use Python 3.12 to match the Action's Docker image (`python:3.12-slim`).

### Unit tests (offline)

The unit tests mock GitHub and the LLM, so they run fully offline.

```
pip install -r .github/actions/enforcer/requirements-dev.txt
cd .github/actions/enforcer && pytest
```

### Live round-trip against a real PR

`run_local.py` runs the real pipeline (live GitHub diff → live LiteLLM →
formatted comment) against an existing PR. It reads credentials from `.env` at
the repo root: the `LITELLM_*` vars plus a `GITHUB_TOKEN` (repo read + PR write).

```
pip install -r .github/actions/enforcer/requirements.txt
cd .github/actions/enforcer
python run_local.py --pr owner/repo#123          # dry run — prints the comment
python run_local.py --pr owner/repo#123 --post   # actually posts the comment
```

Config defaults to `enforcer.example.yml`; override with `--config`.
