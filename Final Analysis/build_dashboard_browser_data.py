"""Build a local, ID-free browser data bundle from the validated final handoff.

Run from Final Analysis. The script reads the ignored handoff outputs at the
repository root and writes the display bundle beside the app. Review any changes
to that bundle before publishing them.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "data/dashboard_handoff/final-analysis/outputs"
TARGET = ROOT / "dashboard_browser_data.js"


def main() -> None:
    notes = SOURCE / "notes_dashboard.parquet"
    requests = SOURCE / "requests_dashboard.parquet"
    for path in (notes, requests, SOURCE / "requests_daily_check.csv", SOURCE / "notes_scope_daily.csv"):
        if not path.is_file():
            raise FileNotFoundError(path)
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=4")
    con.execute("SET TimeZone='UTC'")
    daily_rows = con.execute(
        """
        SELECT CAST(note_created_at_utc AS DATE)::VARCHAR AS day, topic,
          COUNT(*)::BIGINT AS notes,
          COUNT(*) FILTER (WHERE usable_rating_count > 0)::BIGINT AS rated,
          SUM(helpful_count)::BIGINT AS helpful,
          SUM(somewhat_helpful_count)::BIGINT AS somewhat,
          SUM(not_helpful_count)::BIGINT AS not_helpful,
          SUM(valid_helpfulness_count)::BIGINT AS valid,
          COUNT(*) FILTER (WHERE first_status_within_7d IS NOT NULL)::BIGINT AS evaluable,
          COUNT(*) FILTER (WHERE first_status_within_7d = TRUE)::BIGINT AS completed,
          COUNT(*) FILTER (WHERE NOT status_history_usable)::BIGINT AS history_unusable,
          LIST(hours_to_first_status ORDER BY hours_to_first_status)
            FILTER (WHERE first_status_within_7d = TRUE) AS completed_hours
        FROM read_parquet(?)
        GROUP BY 1,2 ORDER BY 1,2
        """, [str(notes)]
    ).fetchall()
    topics = sorted({row[1] for row in daily_rows})
    topic_index = {name: idx for idx, name in enumerate(topics)}
    note_daily = [
        [row[0], topic_index[row[1]], *[int(v or 0) for v in row[2:11]],
         [round(float(v), 6) for v in (row[11] or [])]]
        for row in daily_rows
    ]
    with (SOURCE / "requests_daily_check.csv").open(newline="") as f:
        request_daily = [
            [r["feed"], r["eligibility_date_utc"], int(r["cohort_posts"]),
             int(r["eligible_posts"]), int(r["covered_posts"]),
             int(r["incomplete_followup_posts"]), r["outside_snapshot_date"] == "true"]
            for r in csv.DictReader(f)
        ]
    with (SOURCE / "notes_scope_daily.csv").open(newline="") as f:
        scope_daily = [[r["note_created_date_utc"], r["topic_status"], int(r["notes"])]
                       for r in csv.DictReader(f)]
    source_counts = con.execute(
        "SELECT (SELECT COUNT(*) FROM read_parquet(?)), (SELECT COUNT(*) FROM read_parquet(?))",
        [str(requests), str(notes)]
    ).fetchone()
    if source_counts != (697681, 985734):
        raise ValueError(f"Handoff counts changed: {source_counts}")
    if sum(row[2] for row in note_daily) != source_counts[1]:
        raise ValueError("Daily Note totals do not match source")
    if sum(row[3] for row in request_daily) + sum(row[5] for row in request_daily) != source_counts[0]:
        raise ValueError("Daily Requests totals do not match source")
    bundle = {
        "version": "final-round-v1",
        "requestCutoff": "2026-09-30T04:01:00Z",
        "statusCutoff": "2026-09-30T03:59:00Z",
        "requestMinDate": min(row[1] for row in request_daily if row[2]),
        "requestMaxDate": max(row[1] for row in request_daily if row[2]),
        "noteMinDate": min(row[0] for row in note_daily),
        "noteMaxDate": max(row[0] for row in note_daily),
        "topics": topics,
        "requestDaily": request_daily,
        "noteDaily": note_daily,
        "scopeDaily": scope_daily,
        "allNotes": 3137735,
        "classifiedNotes": source_counts[1],
        "requestRows": source_counts[0],
    }
    safe_json = (json.dumps(bundle, separators=(",", ":"), ensure_ascii=False)
                 .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))
    TARGET.write_text("window.DASHBOARD_DATA=" + safe_json + ";\n", encoding="utf-8")
    print(f"Wrote {TARGET} ({TARGET.stat().st_size:,} bytes); "
          f"{len(note_daily):,} Note-day-Topic groups and {len(request_daily):,} Request-day-Feed groups")


if __name__ == "__main__":
    main()
