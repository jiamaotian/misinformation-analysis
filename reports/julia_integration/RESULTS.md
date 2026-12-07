# Julia: task 2 integration results

**Current run: Euan's completed Notes text-cleaning output.** Notes come exclusively from `Cleaned_data_final/notes_text_clean.parquet`, which replaces the five original Notes ZIP members. Ratings and Status come from the same nine distinct Ratings shards and Status snapshot in `Cleaned_data_final/`. No old Notes rows are appended. No date, topic, duplicate-text or `use_for_topics` filter is applied.

Run UTC: `2026-12-04T03:32:55.641344+00:00`. DuckDB: `1.5.6`.

Current output: `outputs/julia_integration_euan_notes/`. The previous ZIP-Notes output remains in `outputs/julia_integration_final/`, and its report is preserved under [previous_zip_notes](previous_zip_notes/RESULTS.md).

| Check / scope | Rows or keys |
| --- | ---: |
| Supplied cleaned Notes | 3,137,735 |
| Output Notes | 3,137,735 |
| Distinct output noteId | 3,137,735 |
| Notes with Status | 2,897,146 |
| Notes without Status (retained) | 240,589 |
| Notes with Ratings | 2,819,736 |
| Notes without Ratings (retained) | 317,999 |
| All supplied Ratings | 235,530,477 |
| Ratings matched to Notes | 212,762,691 |
| Ratings without supplied Notes | 22,767,786 |
| Status without supplied Notes | 446,672 |
| Repeated rating contributor/note key groups | 0 |
| Ratings excluded for missing/repeated keys | 0 |
| Matched Status creation-time mismatches | 0 |
| Retained Notes with use_for_topics = TRUE | 1,505,086 |
| Retained Notes with use_for_topics = FALSE | 1,632,649 |

**Validation: 14 / 14 full-data gates passed; nine adversarial unit tests passed.** A fresh read-only connection independently reopened the database and verified the output row/ID counts, retained topic flags, selected Notes source, and usable Ratings view. The Notes input SHA-256 was verified again after the run.

All 31 columns in Euan's Notes file passed an exact multiset comparison against the output. The integrated table has 89 columns: those 31 source columns plus 58 fields from integration. `summary_raw`, `summary_clean`, `topic_text`, URL/language information, duplicate-text flags and quality flags remain unchanged. Use `summary_clean` for cleaned text or `topic_text` for topic preparation; the old Notes aliases `summary` and `createdAtMillis` are not recreated.

Notes without matches retain NULL Status fields, NULL rating times and undefined shares. Zero observed rating counts describe the supplied snapshot. `use_for_topics=False` does not remove a Note from the master integration table.

## Comparison with the previous Notes input

The Note ID set is unchanged: no added or removed IDs, and all creation timestamps agree after comparing `epoch_ms(createdAt)` with the previous `createdAtMillis`. Eight `tweetId` values changed from NULL to an empty string in Euan's source file. Those source values are preserved; joining on `noteId` keeps the Rating/Status match counts unchanged. See [notes_input_comparison.json](notes_input_comparison.json).

The Status timestamp consistency check now compares `status_createdAtMillis` with `epoch_ms(createdAt)`. This comparison uses the timestamp instant and does not overwrite or add a Notes timestamp column.

One renamed download, `ratings/ratings-00006.parquet(1)` in archive `...-004.zip`, has the same SHA-256 as the canonical `ratings-00006.parquet` in `...-002.zip` and is excluded once. The five original Notes ZIP members are marked `replaced_by_selected_notes_file` in [archive_inventory.json](archive_inventory.json). The selected standalone Notes file and its SHA-256 are recorded in [source_manifest.json](source_manifest.json).

Matched and unmatched counts reconcile exactly to both source tables. Unmatched Ratings and Status remain in extracted source data and separate Parquet outputs; they do not add rows to Notes.

## Fields added by the JOIN and calculation methods

Compared with the cleaned Notes table, the integrated table adds **58 fields**: 40 fields carried over from Status, 13 Ratings aggregate fields, and 5 match checks or derived indicators. All 31 fields supplied by Euan, including `createdAt`, `summary_raw`, `summary_clean`, `topic_text`, `lang`, and `use_for_topics`, retain their source values and are not added by this JOIN. Columns absent from the new Notes schema are not reconstructed from the older ZIP Notes.

The pipeline performs `Notes LEFT JOIN Status ON noteId`, followed by a LEFT JOIN on `noteId` to Ratings aggregated to one row per Note. Status must have a unique `noteId` to prevent row multiplication. Related source timestamp fields and their `_utc` counterparts are grouped in the table below for readability; each remains a separate output column.

A **usable rating** has non-NULL, nonblank `noteId` and `raterParticipantId`, with its `(noteId, raterParticipantId)` pair appearing exactly once across all rating shards. All rows in repeated-key groups are excluded. This definition checks keys only; it does not establish timestamp validity or eligibility for an analysis window. This release contained no ratings with missing or repeated keys.

| Added field(s) | Source | Calculation or transfer method | Missing values and interpretation |
| --- | --- | --- | --- |
| `status_noteId` | Status | Match on the Notes `noteId` and carry over the Status `noteId`. | NULL when unmatched; identifies whether a Status record matched. |
| `status_noteAuthorParticipantId` | Status | Copy `noteAuthorParticipantId` directly. | Preserve missing values; the original Notes author field remains unchanged. |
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

**Reconciliation identities:** `source_rating_count = rating_count + excluded_rating_count`; `excluded_rating_count = repeated_key_rating_count + missing_key_rating_count`; `rating_count = valid_helpfulness_count + missing_helpfulness_count + unknown_helpfulness_count`. These are per-Note counts, not Requests-based coverage denominators or response metrics restricted to an analysis window. For pooled rating helpfulness, use `SUM(helpful_count) / SUM(valid_helpfulness_count)` and handle a zero denominator. Averaging individual Note shares weights Notes equally and measures a different quantity.

## Deliverables

- Main table: `outputs/julia_integration_euan_notes/notes_integrated.parquet` (one row per Note).
- Database/detail views: `outputs/julia_integration_euan_notes/integration.duckdb`.
- Full unpaired ID/aggregate lists and rating summaries: the same output directory.
- [Validation gates](join_validation.csv), [summary](validation_summary.json), [input comparison](notes_input_comparison.json), [selected-source manifest](source_manifest.json), and [archive inventory](archive_inventory.json).
- [Reproduction, data dictionary and teammate handoff](../../JOINS_AND_INTEGRATION.md).

## Scope and downstream analysis

Euan's supplied Notes text cleaning is complete for this input and is not repeated here. This run verifies integration and preservation of that file; it does not independently certify upstream cleaning choices or platform-wide completeness. Downstream topic analysis must explicitly define how it uses `use_for_topics`. Response analyses still require valid Status history and observation windows. Jiamao must calculate overall coverage separately using Requests, including requested posts without Notes; the Notes table cannot provide that denominator.
