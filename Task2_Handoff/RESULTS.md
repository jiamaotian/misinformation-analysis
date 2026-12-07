# Task 2 Handoff Results

**Official delivery: the completed Note-level integration, separate original rating sources, and portable on-demand JOIN definitions.** The giant materialized rating-detail export was stopped by user choice. Its partial files are not included or presented as a completed dataset.

## Released data

- `data/notes_integrated.parquet`: **3,137,735 Notes, one row per noteId, 89 columns**; 1,819,947,244 bytes (1.82 GB).
- `data/ratings/`: **nine original cleaned Parquet shards**, 235,530,477 individual ratings; 10,827,971,753 bytes.
- `data/requests/`: the original batSignals ZIP for Task 4; copy integrity verified, eligibility and coverage JOIN not performed.
- Total copied data: **12,729,043,261 bytes (12.73 GB)**. Files were copied and checksum-verified, without re-cleaning, filtering or recomputing the existing integration.

## Validated scope

| Source or match count | Records / Notes |
| --- | ---: |
| Notes in main table | 3,137,735 |
| Notes with Status | 2,897,146 |
| Notes without Status, retained | 240,589 |
| Notes with source ratings | 2,819,736 |
| Notes without source ratings, retained | 317,999 |
| Source rating records across nine shards | 235,530,477 |
| Rating records matching supplied Notes | 212,762,691 |
| Source rating records without supplied Notes | 22,767,786 |
| Source Status records without supplied Notes | 446,672 |
| Repeated contributor/Note key groups in selected ratings | 0 |
| Rating records with missing keys | 0 |

All 31 fields in Euan's completed Notes cleaning file are preserved in the main table. The other 58 fields are 40 Status copies, 13 Note-level rating aggregates, and 5 match checks/derived indicators. Missing Status and undefined shares remain NULL. Count zeros describe supplied observations, not platform-wide absence.

## Validation and reproducibility

- The original Note-level integration passed **14 / 14 full-data validation gates**, including exact preservation of Notes fields, unique/nonblank keys, row/ID retention and rating/match reconciliations.
- Every released data file was copied byte-for-byte and checked against its expected SHA-256 or CRC. The loader verifies the main-table SHA-256 and all nine rating CRCs before using the recorded global zero missing/repeated rating-key results.
- The production loader was checked against the packaged file fingerprints and real Parquet schemas. Notes/source-rating row counts were checked from their files. The views contain 89 columns for notes, 73 for notes_status and **121 for notes_ratings_status**.
- Adversarial loader tests cover unrated placeholders, actual ratings with NULL helpfulness, unmatched source ratings, elapsed-time helper values, portable paths, changed-file rejection and unknown key usability when fingerprint verification is skipped.
- The full 121-column view was **not materialized or fully counted** during handoff preparation. Its expected expanded row count is **213,080,690**, derived from 212,762,691 matched rating records plus 317,999 unrated Notes. The join definitions were validated on fixtures and their real schemas were checked.

**No coverage, topic classification, response-time median, or window-specific helpfulness analysis was performed for this handoff.** Schema and integrity checks are separate from downstream outcome analysis.

## Interfaces and ownership

| Interface | Grain / owner use |
| --- | --- |
| notes / main Parquet | One Note per row; Task 3 classification and Task 4 Note-level preparation. |
| ratings_source | All supplied individual ratings, including unmatched Note IDs. |
| ratings | Source ratings matched to this Notes cohort; no date/window/label restriction. |
| notes_status | Unique Note/Status fields, without the full-period rating totals. |
| notes_ratings_status | Virtual Notes LEFT JOIN individual Ratings; keeps unrated Notes and all 121 selected fields on demand. |

Julia owns these validated integration rules and interfaces. Yoojin owns topic preparation/classification and example review. Jiamao owns cohort/window/cutoff definitions, outcome denominators and Requests-based coverage. Kaitlyn and Peyton consume the agreed outputs for dashboard and final integration. Analysts can query the supplied views without writing a new raw rating/Note JOIN.

## Files to share

- Task 3: the main Parquet, JOIN_LOGIC_AND_ANALYSIS_GUIDE.md and RESULTS.md.
- Task 4: the full Task2_Handoff folder, preserving data/ratings and data/requests paths, plus load_task2.py and manifest.json.
- Requests coverage still requires Task 4 to preserve eligible requests without Notes. Do not substitute a Notes count for its denominator.

## Evidence

- [Handoff instructions](README.md)
- [JOIN logic, fields and analyst guidance](JOIN_LOGIC_AND_ANALYSIS_GUIDE.md)
- [Portable loader](load_task2.py)
- [Package manifest](manifest.json)
- [On-demand view schema](view_schema.csv)
- [Original validation gates](evidence/join_validation.csv)
- [Original source validation summary](evidence/validation_summary.json)
- [Package and loader verification](evidence/handoff_verification.json)
