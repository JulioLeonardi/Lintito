"""Dump the dashboard read layer as JSON — a dependency-free smoke test for a
telemetry store before standing up a real serving layer.

    python dashboard/report.py --db .github/actions/enforcer/enforcer_telemetry.db
    python dashboard/report.py --db path/to.db --repo org/service-a
"""
import argparse
import json

from queries import connect, repos_by_block_rate, summary, verdict_trend_by_day


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", required=True, help="Path to the telemetry SQLite DB")
    ap.add_argument("--repo", default=None, help="Filter to one repo (org/name)")
    args = ap.parse_args()

    conn = connect(args.db)
    report = {
        "summary": summary(conn, repo=args.repo),
        "verdict_trend_by_day": verdict_trend_by_day(conn, repo=args.repo),
        "repos_by_block_rate": repos_by_block_rate(conn),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
