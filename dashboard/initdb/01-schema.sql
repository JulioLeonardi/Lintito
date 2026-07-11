-- Schema for the enforcement-health telemetry store (Postgres).
-- Mirror of telemetry._CREATE_TABLE_PG in the enforcer — keep the columns in
-- sync. The live writer runs the same CREATE TABLE IF NOT EXISTS, so this is
-- just here to make the dashboard usable before the first real write.
CREATE TABLE IF NOT EXISTS enforcement_runs (
    id               BIGSERIAL PRIMARY KEY,
    repo             TEXT    NOT NULL,
    pr_number        INTEGER NOT NULL,
    head_sha         TEXT    NOT NULL,
    reviewed_at      TEXT    NOT NULL,
    verdict          TEXT    NOT NULL,
    issue_count      INTEGER NOT NULL,
    critical_count   INTEGER NOT NULL,
    warning_count    INTEGER NOT NULL,
    suggestion_count INTEGER NOT NULL,
    model            TEXT,
    tests_ran        INTEGER NOT NULL DEFAULT 0,
    enforcer_version TEXT,
    UNIQUE (repo, pr_number, head_sha)
);
