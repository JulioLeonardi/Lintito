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

## Test deployment: health dashboard

Bring up Postgres (schema + demo rows auto-loaded) and the enforcement-health
dashboard with one command:

```
docker compose up --build        # dashboard → http://localhost:8000
docker compose down -v           # stop and wipe the store (re-runs initdb)
```

The dashboard is read-only and repo/org-aggregate — pass/block rates,
most-blocked repos, daily verdict trend — and never keys on author. On first
load it shows demo data from `dashboard/initdb/02-sample.sql`; delete that file
(and `docker compose down -v`) to start empty. Real reviews populate it once the
worker below is running, since the worker writes telemetry to the same Postgres.

## Turning on the enforcer (Path B GitHub App)

The worker reviews every PR across an org automatically: target repos only need
an `enforcer.yml` — no per-repo workflow. It's gated behind a compose profile,
so it doesn't start with the plain dashboard.

**Prerequisites:** Docker, a LiteLLM endpoint, and org permission to install a
GitHub App.

### 1. Register a GitHub App

Org → **Settings → Developer settings → GitHub Apps → New GitHub App**.

- **Permissions** — Pull requests: *Read and write*; Contents: *Read-only*;
  Checks: *Read and write*; Metadata: *Read-only*.
- **Subscribe to events** — *Pull request*.
- **Webhook** — Active; set a **secret** (any random string). The URL can be a
  placeholder for now; you set the real (smee) URL in step 4.
- Create the App, then **generate a private key** (downloads a `.pem`) and note
  the **App ID**.
- **Install** the App on the org (all repos, or a selected set).

### 2. Configure locally

```
cp .env.example .env             # fill GITHUB_APP_ID, GITHUB_WEBHOOK_SECRET, LITELLM_*
```

Save the downloaded private key to `secrets/app.pem` (the path the worker
mounts). Both `.env` and `secrets/` are gitignored.

### 3. Start the worker

```
docker compose --profile worker up --build
```

This brings up Postgres + dashboard + the worker (listening on `:8080`, with
`/healthz` and `/webhook`).

### 4. Point GitHub at your local worker

Webhooks can't reach `localhost` directly — forward them with smee. Create a
channel at https://smee.io, then:

```
npx smee-client --url https://smee.io/<channel> --target http://localhost:8080/webhook
```

Set the App's **Webhook URL** to that `https://smee.io/<channel>`.

### 5. Onboard a repo

Add an `enforcer.yml` to the repo's default branch (start from
`.github/actions/enforcer/enforcer.example.yml`). Repos without one are skipped
silently.

### 6. Open a PR

The worker posts a review comment and a **Code Review Enforcer** check run, and
the review lands in the dashboard.

### 7. Make it actually block merges

A failing check does **not** block a merge on its own. Add a branch protection
rule or org ruleset that **requires the "Code Review Enforcer" status check** —
that's the switch that turns the review into enforcement.

### Notes

- Config is read from the PR **base** ref, so a PR can't relax its own rules by
  editing `enforcer.yml` within the same PR.
- Fork PRs are safe (only the diff is sent to the LLM). Don't enable `RUN_TESTS`
  for forks — that would execute untrusted code.
- The worker handles review jobs in-process (`BackgroundTasks`); fine for a test
  deployment, swap for a real queue at volume.
