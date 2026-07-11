-- DEMO DATA so `docker compose up` shows a populated dashboard on first run.
-- Not real telemetry. Delete this file (or `docker compose down -v` to reset
-- the volume) to start from an empty store and feed it real enforcer writes.
INSERT INTO enforcement_runs
    (repo, pr_number, head_sha, reviewed_at, verdict, issue_count,
     critical_count, warning_count, suggestion_count, model, tests_ran, enforcer_version)
VALUES
    -- acme/web PR 101: opened blocked, fixed across two pushes -> now passing
    ('acme/web',    101, 'aaa1', '2026-07-06T10:00:00+00:00', 'block', 3, 2, 1, 0, 'openai/llama-3.3-70b-instruct', 0, 'v1'),
    ('acme/web',    101, 'aaa2', '2026-07-07T09:30:00+00:00', 'warn',  1, 0, 1, 0, 'openai/llama-3.3-70b-instruct', 0, 'v1'),
    ('acme/web',    101, 'aaa3', '2026-07-08T14:00:00+00:00', 'pass',  0, 0, 0, 0, 'openai/llama-3.3-70b-instruct', 0, 'v1'),
    ('acme/web',    102, 'bbb1', '2026-07-08T15:00:00+00:00', 'pass',  0, 0, 0, 0, 'openai/llama-3.3-70b-instruct', 0, 'v1'),
    ('acme/api',     55, 'ccc1', '2026-07-07T11:00:00+00:00', 'block', 2, 1, 1, 0, 'openai/llama-3.3-70b-instruct', 1, 'v1'),
    ('acme/api',     56, 'ddd1', '2026-07-08T12:00:00+00:00', 'warn',  1, 0, 1, 0, 'openai/llama-3.3-70b-instruct', 1, 'v1'),
    ('acme/mobile',  12, 'eee1', '2026-07-08T08:00:00+00:00', 'block', 4, 3, 1, 0, 'openai/llama-3.3-70b-instruct', 0, 'v1');
