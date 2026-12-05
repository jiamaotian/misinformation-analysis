"""Check the final local dashboard bundle against every supplied dashboard row.

This reads the analysis handoff without modifying it. Run after
build_dashboard_browser_data.py with the project environment's Python.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data/dashboard_handoff/final-analysis/outputs"


def csv_rows(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def main() -> None:
    raw = (ROOT / "dashboard_browser_data.js").read_text(encoding="utf-8")
    prefix = "window.DASHBOARD_DATA="
    assert raw.startswith(prefix) and raw.rstrip().endswith(";"), "Invalid display bundle"
    bundle = json.loads(raw[len(prefix):].strip()[:-1])
    manifest = json.loads((DATA / "source_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["checks"]) == 34 and all(x["passed"] for x in manifest["checks"])
    assert bundle["version"] == manifest["analysis_version"] == "final-round-v1"

    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    con.execute("SET threads=4")
    requests = str(DATA / "requests_dashboard.parquet")
    notes = str(DATA / "notes_dashboard.parquet")
    request_count, request_distinct = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT (tweet_id, feed)) FROM read_parquet(?)", [requests]
    ).fetchone()
    note_count, note_distinct, classified_count = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT note_id), COUNT(*) FILTER (WHERE topic_status='classified') "
        "FROM read_parquet(?)", [notes]
    ).fetchone()
    assert request_count == request_distinct == bundle["requestRows"] == 697681
    assert note_count == note_distinct == classified_count == bundle["classifiedNotes"] == 985734

    request_groups = con.execute(
        "SELECT feed, CAST(eligibility_date_utc AS VARCHAR), COUNT(*), "
        "COUNT(covered_within_7d), COUNT(*) FILTER (WHERE covered_within_7d), "
        "COUNT(*) FILTER (WHERE covered_within_7d IS NULL) "
        "FROM read_parquet(?) GROUP BY 1,2", [requests]
    ).fetchall()
    actual_requests = {(feed, day): tuple(map(int, values))
                       for feed, day, *values in request_groups}
    csv_requests = csv_rows("requests_daily_check.csv")
    assert len(csv_requests) == len(bundle["requestDaily"])
    for row in csv_requests:
        key = (row["feed"], row["eligibility_date_utc"])
        expected = tuple(int(row[name]) for name in
                         ("cohort_posts", "eligible_posts", "covered_posts", "incomplete_followup_posts"))
        assert actual_requests.pop(key, (0, 0, 0, 0)) == expected, key
    assert not actual_requests, "Parquet Request groups absent from daily check"
    from_csv = {(r["feed"], r["eligibility_date_utc"]):
                [r["feed"], r["eligibility_date_utc"], int(r["cohort_posts"]),
                 int(r["eligible_posts"]), int(r["covered_posts"]),
                 int(r["incomplete_followup_posts"]), r["outside_snapshot_date"] == "true"]
                for r in csv_requests}
    assert len(from_csv) == len(bundle["requestDaily"])
    assert all(from_csv[(r[0], r[1])] == r for r in bundle["requestDaily"])

    note_groups = con.execute(
        "SELECT CAST(note_created_at_utc AS DATE)::VARCHAR, topic, COUNT(*), "
        "COUNT(*) FILTER (WHERE usable_rating_count > 0), "
        "SUM(helpful_count), SUM(somewhat_helpful_count), SUM(not_helpful_count), "
        "SUM(valid_helpfulness_count), "
        "COUNT(*) FILTER (WHERE first_status_within_7d IS NOT NULL), "
        "COUNT(*) FILTER (WHERE first_status_within_7d), "
        "COUNT(*) FILTER (WHERE NOT status_history_usable) "
        "FROM read_parquet(?) GROUP BY 1,2", [notes]
    ).fetchall()
    actual_notes = {(day, topic): tuple(int(x or 0) for x in values)
                    for day, topic, *values in note_groups}
    assert len(actual_notes) == len(bundle["noteDaily"])
    for row in bundle["noteDaily"]:
        key = (row[0], bundle["topics"][row[1]])
        assert actual_notes.pop(key) == tuple(row[2:11]), key
        assert len(row[11]) == row[9], (key, "completed-hour count")
    assert not actual_notes

    scope = csv_rows("notes_scope_daily.csv")
    assert sum(int(r["notes"]) for r in scope) == bundle["allNotes"] == 3137735
    assert sum(int(r["notes"]) for r in scope if r["topic_status"] == "classified") == note_count
    assert bundle["scopeDaily"] == [[r["note_created_date_utc"], r["topic_status"], int(r["notes"])]
                                    for r in scope]

    topic_rows = {r["topic"]: r for r in csv_rows("topic_summary.csv")}
    assert set(topic_rows) == set(bundle["topics"])
    summed = defaultdict(lambda: [0] * 9)
    for row in bundle["noteDaily"]:
        values = summed[bundle["topics"][row[1]]]
        for i, value in enumerate(row[2:11]):
            values[i] += value
    for topic, values in summed.items():
        reference = topic_rows[topic]
        for index, field in ((0, "notes"), (1, "notes_with_usable_ratings"),
                             (2, "helpful_count"), (3, "somewhat_helpful_count"),
                             (4, "not_helpful_count"), (5, "valid_helpfulness_count"),
                             (6, "completion_denominator"), (7, "completed_within_7d")):
            assert values[index] == int(reference[field]), (topic, field)
    completed_hours = defaultdict(list)
    for row in bundle["noteDaily"]:
        completed_hours[bundle["topics"][row[1]]].extend(row[11])
    for topic, hours in completed_hours.items():
        hours.sort()
        middle = len(hours) // 2
        median = hours[middle] if len(hours) % 2 else (hours[middle - 1] + hours[middle]) / 2
        assert abs(median - float(topic_rows[topic]["median_hours_completed_7d"])) < 1e-5, topic

    standard = [r for r in bundle["requestDaily"] if r[0] == "Standard" and
                "2026-09-07" <= r[1] <= "2026-09-30"]
    assert (sum(r[3] for r in standard), sum(r[4] for r in standard),
            sum(r[5] for r in standard)) == (6372, 3398, 3004)
    assert (sum(v[0] for v in summed.values()), sum(v[1] for v in summed.values()),
            sum(v[6] for v in summed.values()), sum(v[7] for v in summed.values())) == \
           (985734, 846885, 863998, 145774)
    print("PASS: 34 handoff checks; unique IDs; all Request daily groups; all Note daily/topic groups;")
    print("      Topic summary, full-scope exclusions, display bundle, and default dashboard totals.")


if __name__ == "__main__":
    main()
