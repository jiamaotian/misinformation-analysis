# Final Round Analysis Handoff

This handoff supplies Kaitlyn's Dashboard analysis data. It reuses the team's three supplied Parquet files without rebuilding cleaning, Topic classification, or the original Ratings/Status JOIN.

## Start here

All deliverables are in `final-analysis/outputs/`. Read `dashboard_validation.md` for results and open questions, and `dashboard_metric_definitions.md` for field definitions, formulas, cutoff evidence, and missing-value rules.

Required deliverables:

- `requests_dashboard.parquet`: one row per eligible tweet x Feed, including posts without Notes and immature cohorts.
- `notes_dashboard.parquet`: one row per classified Note.
- `dashboard_metric_definitions.md`: field dictionary and metric definitions.
- `dashboard_validation.md`: full-data validation, scope, results, and pending confirmations.
- `topic_summary.csv`: full-range Topic reconciliation.
- `requests_weekly_check.csv`: weekly Coverage reconciliation per Feed.

Supplementary files include daily Requests reconciliation, daily classification scope, a source manifest with SHA-256 fingerprints, machine-readable audits, and extracted English validation-report text. Absolute paths in the manifest describe the producing machine; use the relative paths above after moving the handoff.

## Reproduce and verify

From the project root:

```sh
python -m pip install -r final-analysis/requirements.txt
python final-analysis/run_final_analysis.py
python final-analysis/verify_final_analysis.py
```

The program locates inputs relative to the project root and uses DuckDB column projection and aggregation with a 2 GB memory limit. The original source Parquets must exist under `data/dashboard_handoff/` in the same layout as the producing project; they are not included in the handoff archive. This run used DuckDB 2.0.1 in `/private/tmp/final-analysis-venv/bin/python`.

Do not consume outputs while `_INCOMPLETE` exists. Rerunning overwrites this analysis's outputs, never its source data. Use `--output-dir /path/to/new/output` for an alternative output directory; the independent verifier checks the standard outputs directory.

To build the English handoff archive after generating results:

```sh
python final-analysis/build_handoff.py
```

The packager runs the independent verifier before creating `final-analysis/outputs/dashboard_handoff_english.zip`. The archive preserves the `final-analysis/` directory structure and contains results, documentation, and reproducibility scripts, without original source Parquets or the original analysis-request document.

## Interpretation

Requests use Euan's recommended cutoff, `2026-09-30 04:01 UTC`, and the complete supplied Notes file for matching. Status scoring-run values are epoch minutes; the conservative Status cutoff is `2026-09-30 03:59:00 UTC`, with its second-level boundary pending confirmation. The supplied v1 mapping contains 985,734 classified Notes across nine substantive Topics. Ratings are cumulative within the supplied snapshot, not fixed-seven-day activity.

The existing `.gitignore` excludes full source data and analysis outputs. No Git commit, upload, publication, or deployment was performed. The original analysis request and prototype remain unchanged as input references and are excluded from the English handoff archive.
