# Task 2 Handoff: Julia

## What is complete

The official Task 2 delivery is the validated **one-row-per-Note** integration plus separate rating sources and reusable DuckDB views. It preserves all 3,137,735 supplied Notes, matches Status safely, aggregates full-input Ratings without multiplying Notes, and records unmatched data and validation. The reusable detail view additionally supports ratings at their original grain without saving a 213-million-row file.

The giant physical rating-detail export was stopped by user choice. Its partial outputs are not part of this release. No downstream outcome analysis is performed by the loader.

## Folder layout

```text
Task2_Handoff/
  README.md
  JOIN_LOGIC_AND_ANALYSIS_GUIDE.md
  RESULTS.md
  load_task2.py
  manifest.json
  view_schema.csv
  evidence/
  data/
    notes_integrated.parquet
    ratings/                    nine original cleaned rating Parquet files
    requests/                   original batSignals ZIP, for Task 4
```

Large data are copied byte-for-byte from existing inputs and verified; they are not re-cleaned, rejoined or filtered. Maintain this layout when downloading the full folder to another machine. The loader resolves relative paths and does not depend on Julia's Windows directories. DuckDB 1.5.6 is the version used for validation; pandas and PyArrow are not required by the loader.

## To Yoojin: Task 3

Upload/share these three items:

1. `data/notes_integrated.parquet` (the main 89-column, one-row-per-Note data).
2. `JOIN_LOGIC_AND_ANALYSIS_GUIDE.md`.
3. `RESULTS.md`.

Use `summary_clean` or `topic_text` and review language/quality/use_for_topics flags. Define and document the classification cohort; preserve all Notes in the master data. Return at most one single-topic result per noteId, including review status and identifiable unclassified/ineligible Notes. Do not classify repeated rating rows.

## To Jiamao: Task 4

Share/download the complete folder, including all nine `data/ratings/` files, the Requests ZIP, loader and manifest. Status is already included in the Notes file; no separate Status file is needed for the supplied summary-history fields.

From a notebook in this folder:

```python
from load_task2 import connect

con = connect()  # verifies files, then registers views; no giant export
con.execute("DESCRIBE notes").fetchall()
con.execute("DESCRIBE notes_ratings_status").fetchall()
```

From a notebook elsewhere, add this folder to Python's module search path and call `connect(data_root="path/to/Task2_Handoff")`. Initialize the connection once per notebook; fingerprint verification reads the source files once, not once per SQL query.

| View | Use |
| --- | --- |
| notes | Note counts, topic joins, Note/Status response preparation; one row per Note. |
| ratings_source | All supplied raw rating detail; includes unmatched IDs. |
| ratings | Rating detail matched to supplied Notes; use for the Notes cohort. |
| notes_status | Unique Note/Status fields without full-period rating aggregates. |
| notes_ratings_status | On-demand Notes-led rating detail, retaining unrated Notes; all 121 selected fields. |

Julia owns the supplied key/grain/missing-value rules and join code. Jiamao owns date/eligibility cohorts, observation cutoff, W-day windows, metric formulas and denominators. The Requests-to-Notes coverage join is part of Task 4. Extract the Requests ZIP to access its Parquet; this loader does not calculate Requests eligibility or coverage.

Use the supplied views rather than independently rewriting the raw rating/Note JOIN. Set rating-window conditions carefully so zero-rating Notes remain in the intended denominator. The guide provides the exact missing-value and denominator rules. Verification-skipped previews do not establish rating-key usability.

## To Peyton and Kaitlyn: Tasks 5-6

Use the validated integration and Task 4's documented, versioned metric outputs. Validate later topic-label joins for unique Note keys, display filter/cohort counts and exclusions, and keep Note, rating and requested-post units distinct. Dashboard-specific compact outputs and final deployment are outside Task 2.

## Completion evidence

Read RESULTS.md and evidence/join_validation.csv. The original main table passed all 14 full-data gates. The package manifest verifies copied data and records the globally checked zero missing/repeated rating-key results. The Requests archive has copy-integrity verification only; its analysis-specific validation belongs to Task 4.
