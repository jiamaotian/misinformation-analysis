# Notes JOIN Logic and Downstream Analysis Guide

This document describes Julia's task 2 integration using Euan's completed Notes cleaning output. It explains the join logic, all added fields, and the decisions analysts must make before comparing topics, ratings, response outcomes, or coverage.

## 1. Current inputs and output

| Dataset | Selected source | Rows | Grain |
| --- | --- | ---: | --- |
| Notes | `Cleaned_data_final/notes_text_clean.parquet` | 3,137,735 | One Note per `noteId` |
| Ratings | Nine distinct Ratings Parquet shards from the ZIP files in `Cleaned_data_final/` | 235,530,477 | Individual contributor ratings; key checked across all shards |
| Status | Status Parquet from the ZIP file in `Cleaned_data_final/` | 3,343,818 | One snapshot record per `noteId`, including summary history fields |
| Integrated Notes | `data/notes_integrated.parquet` | 3,137,735 | Exactly one row per supplied Note |

The output has **89 columns: all 31 columns from Euan's file plus 58 integration fields**. Euan's file replaces the five original Notes ZIP members; they are not appended again. The older `cleaned_v2/` dataset and the separate main-branch dashboard subset are outside this integration.

Euan's `createdAt`, `summary_raw`, `summary_clean`, `topic_text`, language/URL fields, duplicate-text flags and `use_for_topics` remain unchanged. The original Notes aliases `summary` and `createdAtMillis` are not recreated. No date, topic, language, duplicate-text or `use_for_topics` filter is applied during integration.

## 2. Join logic

### Step 1: Select and verify the sources

The pipeline reads Euan's single Notes file and saves its SHA-256. It verifies the selected Ratings/Status archive members and extracted files. One renamed Ratings download, `ratings-00006.parquet(1)`, is excluded because its size, CRC and SHA-256 match the canonical `ratings-00006.parquet`. Archive dispositions and the exact input list are saved for reproducibility.

### Step 2: Validate keys before joining

Use `noteId` as the only join key. IDs remain strings; floating-point identifier columns are rejected to avoid accepting potentially rounded IDs. Notes and Status must each have nonblank, unique `noteId` values. The pipeline stops on a failed key check rather than dropping Notes or arbitrarily selecting a Status record.

Several Notes may share a `tweetId`. This is legitimate and is not a duplicate Note. Repeated text across different Note IDs is also retained.

### Step 3: Check rating keys across all shards

A **usable rating** has non-NULL, nonblank `noteId` and `raterParticipantId`, and its `(noteId, raterParticipantId)` pair appears exactly once across the complete selected Ratings input. Missing-key rows and every row in a repeated-key group are excluded from usable-rating metrics, while their source records and exclusion counts remain available. This conservative policy does not choose a latest rating or silently deduplicate exact repeats.

In this run, there were **zero missing-key ratings and zero repeated contributor/Note key groups** after selecting distinct archive members. Key usability does not establish timestamp validity, a recognized helpfulness label, or eligibility for an analysis window.

### Step 4: Aggregate Ratings before joining

Group Ratings by `noteId` to calculate source/usable/excluded counts, helpfulness counts, and earliest/latest positive parseable rating times. The result, `ratings_by_note`, has at most one row per rating Note ID. It also retains unmatched IDs, so it covers a wider scope than the integrated Notes table.

This step prevents one Note with many ratings from becoming many rows in the master Notes table. Rating keys are checked in 64 temporary partitions to bound memory; full IDs, rather than hashes alone, determine equality.

### Step 5: Perform two LEFT JOINs from Notes

The following is an illustrative projection of the production joins. The production query retains every Notes column, prefixes all 40 Status columns with `status_`, and adds all 13 rating aggregates and 5 derived indicators listed below.

```sql
SELECT
    n.*,
    s.currentStatus AS status_currentStatus,
    s.noteId IS NOT NULL AS status_observed,
    r.noteId IS NOT NULL AS ratings_observed,
    COALESCE(r.rating_count, 0) AS rating_count
FROM notes AS n
LEFT JOIN status AS s
    ON n.noteId = s.noteId
LEFT JOIN ratings_by_note AS r
    ON n.noteId = r.noteId;
```

A Note with no Status or Ratings match remains in the output. Missing Status values, rating times and undefined shares remain NULL. Rating counts are zero when no qualifying source rows exist; that is an observed count within this snapshot, not an imputed real-world fact.

For the creation-time consistency flag, compare Status `createdAtMillis` with `epoch_ms(n.createdAt)`. This converts the Notes timestamp to milliseconds for comparison only; it does not replace the original timestamp.

### Step 6: Validate the result

The run passed **14 full-data validation gates and 9 unit tests**. Gates check nonblank/unique keys, row and ID preservation, exact preservation of all 31 Notes fields, rating-category accounting, and matched/unmatched reconciliation. A separate read-only connection reopened the completed database, and the Notes input SHA-256 was rechecked.

| Match result | Notes retained |
| --- | ---: |
| With matching Status | 2,897,146 |
| Without matching Status | 240,589 |
| With matching Ratings | 2,819,736 |
| Without matching Ratings | 317,999 |

The unmatched Status and Ratings Note groups can overlap; do not add their counts to obtain a distinct excluded-Notes total. Neither group is removed from the master table.

## 3. Added fields and calculation methods

The following table covers **all 58 added columns**: 40 copied Status fields, 13 Ratings aggregates, and 5 join checks or derived indicators. Timestamp/UTC pairs and related provenance columns share table rows for readability but remain separate columns in the output. Copied Status values and existing UTC derivatives are not recalculated by this integration.

| Added field(s) | Source | Calculation or transfer method | Missing values and interpretation |
| --- | --- | --- | --- |
| `status_noteId` | Status | Match on the Notes `noteId` and carry over the Status `noteId`. | NULL when unmatched; identifies whether a Status record matched. |
| `status_noteAuthorParticipantId` | Status | Copy `noteAuthorParticipantId` directly. | Preserve missing values; this adds the Status author field only. Euan's Notes file has no unprefixed author field. |
| `status_createdAtMillis`, `status_createdAtMillis_utc` | Status | Copy the Note creation timestamp recorded in Status and its existing UTC derivative. | The numeric field is in milliseconds; this JOIN does not clean or convert it again. |
| `status_timestampMillisOfFirstNonNMRStatus`, `status_timestampMillisOfFirstNonNMRStatus_utc` | Status | Copy the first non-Needs More Ratings (NMR) timestamp and its existing UTC derivative. | Missing values do not mean zero response time or prove that no transition occurred. |
| `status_firstNonNMRStatus` | Status | Copy `firstNonNMRStatus` directly. | Preserve missing values; do not infer the first status from the current status. |
| `status_timestampMillisOfCurrentStatus`, `status_timestampMillisOfCurrentStatus_utc` | Status | Copy the current-status timestamp and its existing UTC derivative. | Unmatched or missing source values remain NULL; numeric source values are not repaired. |
| `status_currentStatus` | Status | Copy `currentStatus` directly. | Unmatched or missing source values remain NULL; do not substitute NMR. |
| `status_timestampMillisOfLatestNonNMRStatus`, `status_timestampMillisOfLatestNonNMRStatus_utc` | Status | Copy the latest non-NMR timestamp and its existing UTC derivative. | Preserve source values and missingness; do not reconstruct a complete event history. |
| `status_mostRecentNonNMRStatus` | Status | Copy `mostRecentNonNMRStatus` directly. | Preserve source values and missingness. |
| `status_timestampMillisOfStatusLock`, `status_timestampMillisOfStatusLock_utc` | Status | Copy the status-lock timestamp and its existing UTC derivative. | Preserve source values and missingness. |
| `status_lockedStatus` | Status | Copy `lockedStatus` directly. | Preserve source values and missingness. |
| `status_timestampMillisOfRetroLock`, `status_timestampMillisOfRetroLock_utc` | Status | Copy `timestampMillisOfRetroLock` and its existing UTC derivative. | Preserve source values and missingness without inferring additional business meaning. |
| `status_currentCoreStatus`, `status_currentExpansionStatus`, `status_currentGroupStatus` | Status | Copy the Core, Expansion, and Group status fields separately. | Keep each field independently; do not use them to fill one another or replace `status_currentStatus`. |
| `status_currentDecidedBy` | Status | Copy `currentDecidedBy` directly. | Preserve source values and missingness. |
| `status_currentModelingGroup` | Status | Copy `currentModelingGroup` directly. | Preserve source values and missingness; this is not a numeric performance measure. |
| `status_timestampMillisOfMostRecentStatusChange`, `status_timestampMillisOfMostRecentStatusChange_utc` | Status | Copy the most recent status-change timestamp and its existing UTC derivative. | Numeric source values may include retained nonpositive values; the JOIN does not reconvert or impute them. |
| `status_timestampMillisOfNmrDueToMinStableCrhTime`, `status_timestampMillisOfNmrDueToMinStableCrhTime_utc` | Status | Copy the corresponding source timestamp and its existing UTC derivative. | Preserve source values and missingness without inferring additional status events. |
| `status_currentMultiGroupStatus` | Status | Copy `currentMultiGroupStatus` directly. | Preserve source values and missingness. |
| `status_currentModelingMultiGroup` | Status | Copy `currentModelingMultiGroup` directly. | Preserve source values and missingness. |
| `status_timestampMinuteOfFinalScoringOutput` | Status | Copy `timestampMinuteOfFinalScoringOutput` directly. | This field is in minutes, not milliseconds; this JOIN adds no UTC conversion for it. |
| `status_timestampMillisOfFirstNmrDueToMinStableCrhTime`, `status_timestampMillisOfFirstNmrDueToMinStableCrhTime_utc` | Status | Copy the corresponding source timestamp and its existing UTC derivative. | Preserve source values and missingness without inferring additional status events. |
| `status_timestampMillisAbovePcrhThreshold`, `status_timestampMillisAbovePcrhThreshold_utc` | Status | Copy the PCRH-threshold timestamp and its existing UTC derivative. | Preserve source values and missingness without reinterpreting negative or missing values. |
| `status_pcrh_state` | Status | Copy the upstream cleaning field `pcrh_state`. | The upstream cleaner defines this flag; the JOIN does not recalculate it. |
| `status__source_file`, `status__source_member`, `status__source_row`, `status__raw_values`, `status__changed_mask` | Status | Copy `_source_file`, `_source_member`, `_source_row`, `_raw_values`, and `_changed_mask`, adding the `status_` prefix. | Preserve file, member, row, and cleaning provenance; NULL when unmatched. The double underscore comes from joining the prefix to the original field name. |
| `source_rating_count` | Ratings aggregate | For each `noteId`, count all source rating rows using `COUNT(*)`, including rows subsequently excluded by key rules. | Zero when there are no matching source rows; this describes the supplied snapshot. |
| `rating_count` | Ratings aggregate | Count usable rating rows for each `noteId`. | Zero when no usable ratings exist; a recognized helpfulness label is not required. |
| `excluded_rating_count` | Ratings aggregate | Count unusable rating rows; equals `source_rating_count - rating_count`. | Zero when no rows are excluded. |
| `repeated_key_rating_count` | Ratings aggregate | Count every rating row belonging to a repeated `(noteId, raterParticipantId)` group. | Counts rows, not repeated-key groups. Rows with missing keys are assigned to the next field first. |
| `missing_key_rating_count` | Ratings aggregate | Count rows where `noteId` or `raterParticipantId` is NULL or empty after trimming whitespace. | Mutually exclusive with repeated-key exclusions. Rows missing `noteId` cannot match Notes and remain in unmatched aggregates. |
| `helpful_count` | Ratings aggregate | Count usable ratings with `helpfulnessLevel = 'HELPFUL'`. | Zero when no rows qualify; do not infer labels from legacy boolean fields. |
| `somewhat_helpful_count` | Ratings aggregate | Count usable ratings with `helpfulnessLevel = 'SOMEWHAT_HELPFUL'`. | Zero when no rows qualify. |
| `not_helpful_count` | Ratings aggregate | Count usable ratings with `helpfulnessLevel = 'NOT_HELPFUL'`. | Zero when no rows qualify; missing labels are not negative ratings. |
| `valid_helpfulness_count` | Ratings aggregate | `helpful_count + somewhat_helpful_count + not_helpful_count`. | Denominator for the helpfulness share; excludes missing and unrecognized labels. |
| `missing_helpfulness_count` | Ratings aggregate | Count usable ratings whose `helpfulnessLevel` is NULL or empty after trimming whitespace. | Included in rating activity counts but excluded from the recognized-label denominator. |
| `unknown_helpfulness_count` | Ratings aggregate | Count usable ratings with a non-NULL, nonblank label that does not exactly match any of the three recognized labels. | Do not normalize case, trim nonblank labels for category matching, or infer a category. |
| `first_rating_at_ms` | Ratings aggregate | Among usable ratings, apply `TRY_CAST(createdAtMillis AS BIGINT)`, retain positive values, and take `MIN`. | NULL when no qualifying time exists; Unix epoch milliseconds. No restriction to times after Note creation or within an analysis window. |
| `last_rating_at_ms` | Ratings aggregate | Apply the same filters as the preceding field and take the maximum parsed timestamp. | NULL when no qualifying time exists; milliseconds. A positive integer does not establish that all date-plausibility checks passed. |
| `status_observed` | JOIN-derived | `status_noteId IS NOT NULL`. | TRUE when matched, FALSE otherwise; does not establish a non-NMR response. |
| `ratings_observed` | JOIN-derived | Check whether a Ratings aggregate row matched on `noteId`. | TRUE when at least one source rating exists, even if all its ratings are excluded by key rules. |
| `usable_ratings_observed` | JOIN-derived | `COALESCE(rating_count, 0) > 0`. | TRUE when at least one usable rating exists; FALSE otherwise. |
| `status_creation_time_matches` | JOIN check | When Status matches, compare `status_createdAtMillis = epoch_ms(createdAt)`. | TRUE if equal, FALSE if different, and NULL if unmatched or either timestamp is missing. Flags differences without changing timestamps. |
| `observed_helpfulness_share` | JOIN-derived | When `valid_helpfulness_count > 0`, calculate `helpful_count / valid_helpfulness_count` using floating-point division. | Range 0-1; NULL when the denominator is zero or no ratings match. `SOMEWHAT_HELPFUL` contributes only to the denominator. |

The per-Note counts satisfy:

```text
source_rating_count = rating_count + excluded_rating_count
excluded_rating_count = repeated_key_rating_count + missing_key_rating_count
valid_helpfulness_count = helpful_count + somewhat_helpful_count + not_helpful_count
rating_count = valid_helpfulness_count + missing_helpfulness_count + unknown_helpfulness_count
```

## 4. Guidance for downstream analysts

### A. State the unit, cohort and denominator for every metric

A row in this table is a Note, not a post, rating or request. State the selected dates, topic policy, language policy, observation window, missing-data exclusions and denominator with each result. Show both the number of Notes and the number of ratings when comparing rating patterns across topics.

For Notes-based rating analysis, use the integrated Notes table or explicitly match rating details to the selected Note IDs. Of all 235,530,477 supplied rating rows, **212,762,691 match the supplied Notes** and **22,767,786 do not**. Summing the entire `ratings_by_note` table or querying all of `ratings_usable` without matching the Note cohort includes those unmatched ratings. Similarly, 446,672 source Status rows have no supplied Note and do not belong in a Notes-cohort denominator.

### B. Keep topic eligibility separate from integration

Use `topic_text` or `summary_clean` as the supplied text input. `classification` is the original Note classification, not a semantic topic label produced by this JOIN. Topic labels must be supplied by the topic-classification workflow.

The output retains **1,505,086 Notes with `use_for_topics=True` and 1,632,649 with `use_for_topics=False`**. Decide and document whether to use this upstream flag for a specific analysis; the JOIN itself does not filter on it. Report how many Notes are selected, excluded, unclassified or assigned Unknown. Do not silently apply a topic-text eligibility rule to overall coverage or all-note response metrics.

When adding a single-topic result, validate that the topic table has at most one row per `noteId`, then LEFT JOIN it to the master table. Retain Notes without a label. For multiple topics per Note, define an attribution or weighting rule: exploding labels creates repeated Note rows, so topic totals may overlap and cannot automatically be added together. Duplicate-text flags do not authorize deleting distinct Notes; review examples separately.

### C. Distinguish rating opinions from official Status

Ratings recognize `HELPFUL`, `SOMEWHAT_HELPFUL` and `NOT_HELPFUL`. Their denominator is `valid_helpfulness_count`, which excludes missing and unrecognized labels. Missing helpfulness is never a negative rating, and legacy boolean fields are not used to infer a label.

Status uses different labels: `CURRENTLY_RATED_HELPFUL`, `CURRENTLY_RATED_NOT_HELPFUL` and `NEEDS_MORE_RATINGS`. A high share of HELPFUL contributor ratings is not the same metric as an official Helpful Status. `SOMEWHAT_HELPFUL` contributes to the current helpfulness-share denominator but not its numerator. Any alternative weighting must be explicitly defined as a different metric.

For a pooled rating share, divide total helpful ratings by total recognized ratings. Averaging `observed_helpfulness_share` weights rated Notes equally and excludes undefined shares; it answers a different question. Report the number of Notes with recognized ratings for either approach.

### D. Do not convert missing matches into outcomes

`status_observed=False` means no Status record matched this supplied Note; it does not establish NMR, Not Helpful, or failure to respond. `ratings_observed=False` means no rating rows matched this snapshot. `ratings_observed=True` and `usable_ratings_observed=False` would mean ratings exist but none passed the key rules; keep that separate from no source ratings.

Keep undefined proportions and response times NULL. A real observed count of zero is different from an unknown outcome. Missing matches can reflect source scope and cannot establish platform-wide absence.

### E. Define response and rating windows explicitly

The aggregates cover the full selected rating input, with **no analysis cutoff or observation window**. `first_rating_at_ms` and `last_rating_at_ms` use positive parseable integers only; they do not require ratings to follow Note creation and do not certify all timestamp plausibility checks.

For first-day activity or another time-window metric, return to the `ratings_usable` detail view, match it to the selected Notes, validate rating times against `createdAt`, and restrict them to the declared window and cutoff. State whether interval endpoints are inclusive or exclusive. A Note must have enough follow-up before the chosen cutoff for a fixed-window comparison. Do not assume the full-input `rating_count` is a first-day count or derive first-day counts from minimum/maximum times alone.

For first non-NMR response outcomes, require usable matched history, `status_creation_time_matches=True`, a recognized first-event label, and a usable event timestamp consistent with Note creation. Explicitly distinguish a supported still-NMR history from missing or unusable history. A transition after the selected window is not a transition within that window. Report eligible, completed, noncompleted and excluded Note counts; define whether a response-time median uses completed events only or another stated method. This snapshot contains summary history fields, not a complete transition-event log. These response outcomes are not calculated by the JOIN.

### F. Use the right timestamp and source units

Use UTC consistently. Notes creation time is `createdAt`, a typed timestamp. `epoch_ms(createdAt)` provides comparable Unix milliseconds when needed. Status fields named `timestampMillis...` are milliseconds; `status_timestampMinuteOfFinalScoringOutput` is in **minutes**. Existing `_utc` fields were supplied by upstream cleaning and are copied.

Raw timestamp columns may retain nonpositive source values or sentinels. Inspect upstream quality rules and label/time consistency before calculating durations. Flag negative or inconsistent durations rather than forcing them to zero. Do not treat a true creation-time match alone as proof that the rest of the history is valid.

### G. Calculate overall coverage from Requests

Overall coverage needs the separate Requests (`batSignals`) source, including eligible requested posts without Notes. Define the feed-eligibility field, request dates, cutoff and observation window. The denominator is distinct eligible requested posts; the numerator is eligible requested posts with at least one qualifying Note in the defined window. Multiple Notes on one post count once for post coverage.

Aggregate qualifying Notes to valid `tweetId` values before LEFT JOINing to the complete eligible Requests cohort. Do not INNER JOIN away uncovered requests, and do not use the number of Notes as the denominator. A request without a matched supplied Note does not establish platform-wide absence of Notes.

Eight `tweetId` values in Euan's Notes file are empty strings where the previous input had NULL. They are preserved. Treat NULL/blank post IDs as unusable for post matching; do not match blank IDs to other blank IDs or invent IDs. Record such exclusions for post-level matching while retaining the Notes in the master table. See the saved input comparison for evidence.

### H. Use the correct files and preserve scope when sharing

Use `data/notes_integrated.parquet` for the current Notes cohort. The older `outputs/julia_integration_final/` run is retained for comparison. The current output has 3,137,735 Notes; a smaller chart or analysis total must be explained by its stated filters and eligibility rules.

The standalone Parquet output can be shared independently. Database source/detail views reference the local Notes file and extracted Ratings/Status files by absolute path. Keep those paths available or recreate the views when moving the project. Do not load the entire wide table into pandas for a small preview; select columns, filter or aggregate in DuckDB first.

These supplied snapshots support observational comparisons. Differences across topics, languages or rating activity do not by themselves establish causes or represent the complete platform population.

## 5. Example: inspect and summarize the current table

Run from the repository root with DuckDB. This preview avoids loading the full table:

```python
import duckdb

con = duckdb.connect()
con.execute("SET TimeZone = 'UTC'")
path = "data/notes_integrated.parquet"

preview = con.execute("""
    SELECT noteId, summary_clean, rating_count, status_currentStatus
    FROM read_parquet(?)
    LIMIT 10
""", [path]).fetchall()
```

The following calculates a pooled helpfulness share for **all supplied Notes and all matched usable ratings with recognized labels**. It applies no topic or time-window eligibility rule:

```sql
SELECT
    COUNT(*) AS notes_total,
    COUNT(*) FILTER (WHERE valid_helpfulness_count > 0)
        AS notes_with_recognized_ratings,
    SUM(valid_helpfulness_count) AS ratings_denominator,
    SUM(helpful_count)::DOUBLE
        / NULLIF(SUM(valid_helpfulness_count), 0)
        AS pooled_helpfulness_share
FROM read_parquet(
    'data/notes_integrated.parquet'
);
```

When reporting a subset, apply the declared cohort filters before aggregation and report the resulting denominators. Neither example calculates overall coverage or a fixed-window response outcome.

## 6. Portable on-demand views for Task 4

The official handoff keeps the validated **one-Note-per-row** Parquet and the original nine rating shards separately. `load_task2.py` provides the tested JOIN definitions. Analysts use these definitions instead of rewriting key, missing-value or grain rules. A view stores SQL logic and executes only when queried; it does not create a giant joined Parquet.

```python
from load_task2 import connect

con = connect()  # default: verify release sizes and checksums first
con.execute("DESCRIBE notes_ratings_status").fetchall()  # schema inspection only
```

| View | Grain and scope |
| --- | --- |
| `notes` | One row per Note, 89 columns; all Notes, Status and full-input rating aggregates. Preferred for Task 3 and Note-level response analysis. |
| `ratings_source` | Individual ratings from all nine source shards, including IDs absent from the Notes cohort. |
| `ratings` | Individual source ratings matched to the supplied Notes, plus the verified key state. No date/window/label filter. |
| `notes_status` | One row per Note; 31 Euan fields plus 40 Status fields and 2 Status checks. Excludes repeated full-period rating aggregates. |
| `notes_ratings_status` | On-demand Notes LEFT JOIN individual Ratings; one row per matched rating or one NULL-rating placeholder per unrated Note. 121 columns. |

The on-demand detail view retains the same complete 121-column scope discussed for the optional detail export: 31 Euan fields, 40 Status copies, 2 Status checks, 41 rating copies and 7 row checks/derivatives. All copied rating fields have a `rating_` prefix. Only the rating `_raw_values` audit map is omitted from the expanded view; it remains available in `ratings_source`. The full-period `rating_count`, `helpful_count` and other Note-level rating totals are excluded from the expanded view to avoid accidental repeated sums.

| Added row-level field in the view | Definition |
| --- | --- |
| `rating_observed` | Actual rating matched: TRUE; unrated Note placeholder: FALSE. |
| `rating_key_state` | `usable` for the checksum-verified, globally validated release; `missing_key` for an observed blank key; `not_verified` when fingerprint verification is explicitly skipped. NULL for a placeholder. |
| `rating_key_usable` | TRUE only for verified usable keys. FALSE for a missing key or no rating. NULL for nonblank keys whose release has not been verified. |
| `rating_helpfulness_level_valid` | Recognized HELPFUL / SOMEWHAT_HELPFUL / NOT_HELPFUL label; FALSE for missing/unrecognized labels on actual ratings; NULL for a placeholder. |
| `rating_time_state` | `no_rating`, `missing`, `invalid_numeric`, `nonpositive`, `out_of_range`, or `valid_positive`. |
| `hours_since_note_creation` | Positive parseable rating milliseconds minus `epoch_ms(createdAt)`, divided by 3,600,000; NULL if unavailable. Negative differences remain negative. Independent of key usability. |
| `rating_before_note_flag` | Whether a usable positive rating timestamp precedes Note creation; NULL if no comparable time exists. |

Each `status_` source column is copied unchanged from the verified Note-level file. Each `rating_` source column is copied unchanged from the corresponding rating record. `status_observed` and `status_creation_time_matches` retain the definitions in the main field table above. The source field list and expected 121-column schema are saved in `view_schema.csv`.

By default, connect() validates the exact main-table SHA-256 and all nine rating CRCs before trusting the recorded zero missing/repeated rating-key results. Source changes require a new validation release. `verify=False` is only a preview option: key usability is deliberately NULL rather than silently assumed valid. It is not the setting for published analysis.

For Task 3, `connect(include_ratings=False)` supports a Notes-only subset of the package. Directly reading the main Parquet is also sufficient. No rating JOIN is needed to classify each Note once.

## 7. Analysis ownership and correct usage

- Julia (Task 2) supplies validated sources, grain/key rules, the tested reusable joins and integrity evidence. Jiamao (Task 4) defines cohorts, windows, cutoff, denominator and outcome validity. A query executing the supplied view is using Task 2 integration, not redefining it.
- Choose only the columns and cohort required by a query. Avoid collecting all rows of notes_ratings_status into pandas. DuckDB can project and filter Parquet during execution.
- In the expanded view, count Notes with COUNT(DISTINCT noteId); count actual ratings with rating_observed. A real rating with NULL helpfulness is different from an unrated placeholder.
- Place rating-window conditions inside conditional aggregates or a LEFT JOIN ON condition, not a table-wide WHERE that removes unrated Notes or Notes with all ratings outside the window. Define the mature Note cohort separately using a supported cutoff.
- For median time to first non-NMR, use notes or reduce the expanded view to one consistent Note/Status record per Note. Never weight a Note by its rating count or deduplicate with MEDIAN(DISTINCT duration).
- Rating HELPFUL opinions are different from official CURRENTLY_RATED_HELPFUL Status. The helpfulness denominator uses recognized eligible rating labels; missing labels are not negative ratings.
- Task 4 owns Requests eligibility and the Requests-to-Notes coverage join. The supplied Requests ZIP is copied without that join or metric validation. Keep requested posts with no Notes and count distinct eligible requested posts, not expanded rating rows.
- The former giant detail export was stopped by user choice. Its partial files are not a released dataset and are not included in this package. This release contains the complete, already validated Note-level dataset plus separate rating sources and on-demand views.

## 8. Evidence

- [Handoff results](RESULTS.md)
- [Original Note-level integration checks](evidence/join_validation.csv)
- [Original validation summary](evidence/validation_summary.json)
- [Portable package manifest](manifest.json)
- [Loader](load_task2.py)
- [Upload and team responsibilities](README.md)

No coverage, response-time median, topic classification, or window-specific helpfulness analysis was performed while preparing this handoff.
