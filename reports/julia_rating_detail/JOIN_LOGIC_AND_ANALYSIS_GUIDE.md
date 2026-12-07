# Notes, Rating Detail and Status: JOIN and Analysis Guide

## 1. Purpose and row definition

This is a separate **rating-detail version** of Julia's integration, built for analysts who need to choose time windows without joining raw Ratings back to Notes again.

**Main file:** `notes_ratings__status_join.parquet`, in the same delivery folder as this guide and `RESULTS.md`.

The logical join is:

```text
All cleaned Notes
    LEFT JOIN all source rating records on noteId
    LEFT JOIN the unique Status snapshot on noteId
```

Every supplied Note is retained. A Note with R matched ratings produces R rows; a Note with no matched ratings produces exactly one row with NULL in every copied rating field. The physical builder reuses the verified unique Note/Status base, performs the Notes-led rating LEFT JOIN in partitions, and expands the Note text/Status values after sorting the smaller rating payload. This is the same logical result and avoids sorting huge repeated text values.

| noteId | rating_helpfulnessLevel | rating_observed |
| --- | --- | --- |
| A | HELPFUL | TRUE |
| A | HELPFUL | TRUE |
| B | NOT_HELPFUL | TRUE |
| C | NULL | FALSE |

This example has four rows, **three Notes and three ratings**. A real rating whose helpfulness label is NULL still has `rating_observed=TRUE`; it is different from C's placeholder.

## 2. Selected sources and policies

- Notes: Euan's `Cleaned_data_final/notes_text_clean.parquet`; all 31 fields, including cleaned text, `createdAt`, URL/language/quality fields and `use_for_topics`, are retained. The original five Notes ZIP members are not appended.
- Note/Status base: the completed `outputs/julia_integration_euan_notes/` run. Its 40 copied Status fields and 2 Status match checks are retained. Source fingerprints and the completed base validation are checked before building this version.
- Ratings: all nine distinct rating shards selected in that base's source manifest. The byte-identical renamed download `ratings-00006.parquet(1)` remains excluded once. The nested rating `_raw_values` audit map stays in the unchanged source files and is not copied into this analysis delivery; all other typed rating fields and provenance are retained. Every matched source rating is retained, including missing/unrecognized labels or unusable times; quality flags support later eligibility decisions.
- Unmatched source Ratings do not create new Notes. Their count remains in the validation report. No date, topic, language, `use_for_topics`, timestamp or helpfulness filter removes Notes or matched rating rows.
- Global `(noteId, raterParticipantId)` checks are inherited from the fingerprint-verified base. Missing/repeated keys are **flagged**, not removed from this detail version. Filter `rating_key_usable` when computing eligible rating metrics. This snapshot had zero missing-key ratings and zero repeated-key groups.
- Notes and Status must be unique on `noteId`. Repeated Note IDs in this output are intentional rating expansion, not duplicate source Notes. Distinct Notes with repeated text are retained.

The schema contains **121 columns: 31 original Notes fields plus 90 integration fields** (40 Status copies, 2 Status checks, 41 rating copies, 7 rating checks/derivatives). All rating source fields use the `rating_` prefix; Status source fields use `status_`. The old Note-level totals such as `rating_count` and `helpful_count` are deliberately absent; calculate counts from rating records to avoid adding repeated totals.

## 3. Added fields and calculations

Copied fields retain source types and values. Adding a prefix is not a new data-cleaning decision. A raw source timestamp may retain a sentinel even when its existing UTC derivative is NULL. The following table lists **every one of the 90 fields added to Euan's Notes schema**.

| Added field | Source or calculation | Missing values and interpretation |
| --- | --- | --- |
| `status_noteId` | Copy Status `noteId` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_noteAuthorParticipantId` | Copy Status `noteAuthorParticipantId` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_createdAtMillis` | Copy Status `createdAtMillis` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_timestampMillisOfFirstNonNMRStatus` | Copy Status `timestampMillisOfFirstNonNMRStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_firstNonNMRStatus` | Copy Status `firstNonNMRStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMillisOfCurrentStatus` | Copy Status `timestampMillisOfCurrentStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_currentStatus` | Copy Status `currentStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMillisOfLatestNonNMRStatus` | Copy Status `timestampMillisOfLatestNonNMRStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_mostRecentNonNMRStatus` | Copy Status `mostRecentNonNMRStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMillisOfStatusLock` | Copy Status `timestampMillisOfStatusLock` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_lockedStatus` | Copy Status `lockedStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMillisOfRetroLock` | Copy Status `timestampMillisOfRetroLock` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_currentCoreStatus` | Copy Status `currentCoreStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_currentExpansionStatus` | Copy Status `currentExpansionStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_currentGroupStatus` | Copy Status `currentGroupStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_currentDecidedBy` | Copy Status `currentDecidedBy` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_currentModelingGroup` | Copy Status `currentModelingGroup` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMillisOfMostRecentStatusChange` | Copy Status `timestampMillisOfMostRecentStatusChange` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_timestampMillisOfNmrDueToMinStableCrhTime` | Copy Status `timestampMillisOfNmrDueToMinStableCrhTime` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_currentMultiGroupStatus` | Copy Status `currentMultiGroupStatus` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_currentModelingMultiGroup` | Copy Status `currentModelingMultiGroup` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status_timestampMinuteOfFinalScoringOutput` | Copy Status `timestampMinuteOfFinalScoringOutput` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Units are minutes, not milliseconds. |
| `status_timestampMillisOfFirstNmrDueToMinStableCrhTime` | Copy Status `timestampMillisOfFirstNmrDueToMinStableCrhTime` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_timestampMillisAbovePcrhThreshold` | Copy Status `timestampMillisAbovePcrhThreshold` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Numeric units are milliseconds; retained source sentinels are not repaired. |
| `status_createdAtMillis_utc` | Copy Status `createdAtMillis_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfFirstNonNMRStatus_utc` | Copy Status `timestampMillisOfFirstNonNMRStatus_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfCurrentStatus_utc` | Copy Status `timestampMillisOfCurrentStatus_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfLatestNonNMRStatus_utc` | Copy Status `timestampMillisOfLatestNonNMRStatus_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfStatusLock_utc` | Copy Status `timestampMillisOfStatusLock_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfRetroLock_utc` | Copy Status `timestampMillisOfRetroLock_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfMostRecentStatusChange_utc` | Copy Status `timestampMillisOfMostRecentStatusChange_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfNmrDueToMinStableCrhTime_utc` | Copy Status `timestampMillisOfNmrDueToMinStableCrhTime_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisOfFirstNmrDueToMinStableCrhTime_utc` | Copy Status `timestampMillisOfFirstNmrDueToMinStableCrhTime_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_timestampMillisAbovePcrhThreshold_utc` | Copy Status `timestampMillisAbovePcrhThreshold_utc` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Existing UTC derivative, not recalculated. |
| `status_pcrh_state` | Copy Status `pcrh_state` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. |
| `status__source_file` | Copy Status `_source_file` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Upstream source/cleaning provenance. |
| `status__source_member` | Copy Status `_source_member` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Upstream source/cleaning provenance. |
| `status__source_row` | Copy Status `_source_row` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Upstream source/cleaning provenance. |
| `status__raw_values` | Copy Status `_raw_values` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Upstream source/cleaning provenance. |
| `status__changed_mask` | Copy Status `_changed_mask` unchanged from the verified Note/Status base. | NULL if unmatched or missing in source; no imputation. Upstream source/cleaning provenance. |
| `status_observed` | Status record matched the Note (`status_noteId IS NOT NULL`). | FALSE without Status; repeated on each rating row. |
| `status_creation_time_matches` | Compare Status `createdAtMillis` with `epoch_ms(createdAt)`. | TRUE/FALSE when comparable; NULL when Status or either time is missing. |
| `rating_noteId` | Copy the matched rating's `noteId` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Equals Note `noteId` on actual matched ratings. |
| `rating_raterParticipantId` | Copy the matched rating's `raterParticipantId` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_createdAtMillis` | Copy the matched rating's `createdAtMillis` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Unix epoch milliseconds; use the time-quality flags before analysis. |
| `rating_version` | Copy the matched rating's `version` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_agree` | Copy the matched rating's `agree` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_disagree` | Copy the matched rating's `disagree` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpful` | Copy the matched rating's `helpful` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpful` | Copy the matched rating's `notHelpful` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulnessLevel` | Copy the matched rating's `helpfulnessLevel` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Recognized labels: HELPFUL, SOMEWHAT_HELPFUL, NOT_HELPFUL; do not infer a label when missing. |
| `rating_helpfulOther` | Copy the matched rating's `helpfulOther` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulInformative` | Copy the matched rating's `helpfulInformative` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulClear` | Copy the matched rating's `helpfulClear` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulEmpathetic` | Copy the matched rating's `helpfulEmpathetic` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulGoodSources` | Copy the matched rating's `helpfulGoodSources` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulUniqueContext` | Copy the matched rating's `helpfulUniqueContext` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulAddressesClaim` | Copy the matched rating's `helpfulAddressesClaim` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulImportantContext` | Copy the matched rating's `helpfulImportantContext` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_helpfulUnbiasedLanguage` | Copy the matched rating's `helpfulUnbiasedLanguage` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulOther` | Copy the matched rating's `notHelpfulOther` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulIncorrect` | Copy the matched rating's `notHelpfulIncorrect` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulSourcesMissingOrUnreliable` | Copy the matched rating's `notHelpfulSourcesMissingOrUnreliable` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulOpinionSpeculationOrBias` | Copy the matched rating's `notHelpfulOpinionSpeculationOrBias` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulMissingKeyPoints` | Copy the matched rating's `notHelpfulMissingKeyPoints` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulOutdated` | Copy the matched rating's `notHelpfulOutdated` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulHardToUnderstand` | Copy the matched rating's `notHelpfulHardToUnderstand` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulArgumentativeOrBiased` | Copy the matched rating's `notHelpfulArgumentativeOrBiased` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulOffTopic` | Copy the matched rating's `notHelpfulOffTopic` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulSpamHarassmentOrAbuse` | Copy the matched rating's `notHelpfulSpamHarassmentOrAbuse` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulIrrelevantSources` | Copy the matched rating's `notHelpfulIrrelevantSources` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulOpinionSpeculation` | Copy the matched rating's `notHelpfulOpinionSpeculation` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_notHelpfulNoteNotNeeded` | Copy the matched rating's `notHelpfulNoteNotNeeded` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Source reason/legacy flag; does not replace helpfulnessLevel. |
| `rating_ratedOnTweetId` | Copy the matched rating's `ratedOnTweetId` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_ratingSourceBucketed` | Copy the matched rating's `ratingSourceBucketed` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_suggestion` | Copy the matched rating's `suggestion` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_suggestionId` | Copy the matched rating's `suggestionId` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating_createdAtMillis_utc` | Copy the matched rating's `createdAtMillis_utc` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Existing timestamp supplied by upstream cleaning. |
| `rating_suggestion_trimmed` | Copy the matched rating's `suggestion_trimmed` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. |
| `rating__source_file` | Copy the matched rating's `_source_file` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Upstream rating source/cleaning provenance. |
| `rating__source_member` | Copy the matched rating's `_source_member` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Upstream rating source/cleaning provenance. |
| `rating__source_row` | Copy the matched rating's `_source_row` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Upstream rating source/cleaning provenance. |
| `rating__changed_mask` | Copy the matched rating's `_changed_mask` unchanged. | NULL for an unrated Note placeholder; preserve missing source values in actual ratings. Upstream rating source/cleaning provenance. |
| `rating_observed` | TRUE for an actual matched rating; FALSE for an unrated Note placeholder. | FALSE for a placeholder. Test rating_observed to distinguish no rating from an excluded actual rating. |
| `rating_key_state` | Source key check: usable, missing_key, or repeated_key; NULL for a placeholder. | NULL when there is no actual rating; other undefined comparisons also remain NULL. |
| `rating_key_usable` | TRUE only when rating_key_state is usable; FALSE for excluded keys or a placeholder. | FALSE for a placeholder. Test rating_observed to distinguish no rating from an excluded actual rating. |
| `rating_helpfulness_level_valid` | Recognized HELPFUL / SOMEWHAT_HELPFUL / NOT_HELPFUL label; FALSE for other actual labels, NULL for a placeholder. | NULL when there is no actual rating; other undefined comparisons also remain NULL. |
| `rating_time_state` | no_rating, missing, invalid_numeric, nonpositive, out_of_range, or valid_positive; this does not validate the analysis window. | The explicit value no_rating identifies a placeholder; all other states describe actual ratings. |
| `hours_since_note_creation` | For a positive parseable rating timestamp with nonmissing Note creation: `(rating_createdAtMillis - epoch_ms(createdAt)) / 3600000.0`. Independent of rating-key usability; negative differences remain negative. | NULL when there is no actual rating; other undefined comparisons also remain NULL. |
| `rating_before_note_flag` | Whether a usable positive rating time precedes Note creation; NULL when the comparison is unavailable. | NULL when there is no actual rating; other undefined comparisons also remain NULL. |

## 4. Choosing the correct denominator

| Question | Correct unit and handling |
| --- | --- |
| How many Notes? | `COUNT(DISTINCT noteId)`, not COUNT(*). |
| How many actual ratings? | `COUNT(*) FILTER (WHERE rating_observed)`. Placeholder rows are not ratings. |
| How many usable ratings? | Require `rating_observed AND rating_key_usable`; apply time/window eligibility separately. |
| How many recognized helpfulness ratings? | Also require `rating_helpfulness_level_valid`. Missing labels are not NOT_HELPFUL. |
| Pooled helpfulness share? | HELPFUL rating count divided by recognized rating count, with the same cohort/window rules for both. SOMEWHAT_HELPFUL enters the denominator only. A zero denominator produces NULL. |
| Mean per-Note helpfulness share? | First aggregate ratings by noteId, calculate each defined Note share, then average. This weights Notes equally and is different from the pooled rating share. Report the number of Notes with defined shares. |
| Median Note response time? | Select the required Note/Status columns and collapse to one record per noteId before calculating durations/median. Highly rated Notes must not receive extra weight. |
| Overall coverage? | Use the complete eligible Requests cohort as the denominator, including requests without Notes. This delivery alone cannot provide that denominator. |

Never sum Note-level text lengths, flags or response times over the rating-expanded rows to estimate Note-level totals. Do not use `MEDIAN(DISTINCT response_time)` to deduplicate Notes: different Notes may have identical response times. Deduplicate by Note ID and the consistent Note/Status fields first.

Ratings labels (`HELPFUL`, `SOMEWHAT_HELPFUL`, `NOT_HELPFUL`) describe contributor opinions. Status labels (`CURRENTLY_RATED_HELPFUL`, `CURRENTLY_RATED_NOT_HELPFUL`, `NEEDS_MORE_RATINGS`) describe official snapshot Status. They are different measures.

## 5. Time-window analysis without repeating the raw JOIN

All required Note creation and rating event times are already attached. Notes use the typed UTC-comparable timestamp `createdAt`; the numeric rating time is `rating_createdAtMillis`. `hours_since_note_creation` can be used to define elapsed windows, but it does not by itself establish key eligibility or complete follow-up.

For W days, use an explicitly declared interval such as **0 <= elapsed hours < 24 * W**. Require an actual rating, usable keys, valid positive rating time and any helpfulness-label eligibility. For a fixed full-follow-up window, include Notes only when `createdAt + W days <= verified observation cutoff`. The JOIN does not establish that cutoff; do not use the maximum stored timestamp as proof of source completeness.

**Keep rating-time conditions inside conditional aggregates**, rather than applying them to the entire table's WHERE clause. A WHERE condition on rating times removes unrated Notes and Notes whose only ratings are outside the window. Filtering Note creation dates or maturity in WHERE is appropriate because it defines the Note cohort.

The parameterized DuckDB example below produces **one row per eligible Note**, including zero-count Notes. Bind `$detail_path`, `$cohort_start_utc`, `$cohort_end_utc` and `$cutoff_utc` explicitly; end dates are exclusive. The seven-day elapsed window is half-open `[0,168)` hours. This code is an analysis template, not a declaration of a verified cutoff.

```sql
WITH cohort AS (
    SELECT * FROM read_parquet($detail_path)
    WHERE createdAt >= CAST($cohort_start_utc AS TIMESTAMPTZ)
      AND createdAt < CAST($cohort_end_utc AS TIMESTAMPTZ)
      AND createdAt + INTERVAL '7 days' <= CAST($cutoff_utc AS TIMESTAMPTZ)
)
SELECT
    noteId,
    COUNT(*) FILTER (
        WHERE rating_observed AND rating_key_usable
          AND rating_time_state = 'valid_positive'
          AND hours_since_note_creation >= 0 AND hours_since_note_creation < 168
    ) AS rating_count_7d,
    COUNT(*) FILTER (
        WHERE rating_observed AND rating_key_usable
          AND rating_time_state = 'valid_positive'
          AND hours_since_note_creation >= 0 AND hours_since_note_creation < 168
          AND rating_helpfulness_level_valid
    ) AS valid_helpfulness_count_7d,
    COUNT(*) FILTER (
        WHERE rating_observed AND rating_key_usable
          AND rating_time_state = 'valid_positive'
          AND hours_since_note_creation >= 0 AND hours_since_note_creation < 168
          AND rating_helpfulnessLevel = 'HELPFUL'
    ) AS helpful_count_7d
FROM cohort
GROUP BY noteId;
```

For each Note, calculate `helpful_count_7d::DOUBLE / NULLIF(valid_helpfulness_count_7d,0)`. For a pooled cohort share, divide summed helpful counts by summed valid counts. Do not average per-Note shares and describe the result as pooled rating helpfulness. There is no need to join raw Ratings to Notes again.

## 6. Median time to first non-NMR

Start with one record per Note, using only the fields needed for this metric. **Do not require a rating**: an unrated Note may still have usable Status history. For example, the following projection can be read directly from this detail file:

```sql
SELECT DISTINCT
    noteId, createdAt, status_observed, status_creation_time_matches,
    status_firstNonNMRStatus,
    status_timestampMillisOfFirstNonNMRStatus
FROM read_parquet($detail_path);
```

Then require matched Status, a true creation-time consistency flag, a recognized first non-NMR label, and a valid event time no earlier than Note creation. Duration in hours is:

```text
(status_timestampMillisOfFirstNonNMRStatus - epoch_ms(createdAt)) / 3600000.0
```

For a W-day outcome, also define the Note creation cohort, a verified cutoff and complete follow-up. Restrict completed events to the declared window. Report a median among completed valid transitions as a **completed-event median**, with its event count. Separately report supported nontransitions, missing/unusable histories and exclusions; NULL histories are not automatically NMR or zero-hour outcomes. A transition after W days is not a completion within W days.

Status is a snapshot with summary history fields, not a complete event log. `status_observed` or a true creation-time match alone does not certify the rest of the history. The existing one-Note-per-row dataset remains a smaller alternative for this metric, but this detail delivery contains the needed fields.

## 7. Other analysis and handoff notes

- **Topics:** `topic_text` and `summary_clean` are supplied text inputs; `classification` is not a new semantic topic label. `use_for_topics` and quality/language flags are retained, not applied as filters. State whether a topic analysis uses them; do not silently apply that restriction to all-note response or overall coverage. Classify once per distinct Note and retain unclassified Notes. A later topic JOIN may repeat a label across rating rows intentionally; ensure at most one single-topic result per Note or define a multi-topic attribution policy.
- **Missing values:** actual ratings may have NULL helpfulness or timestamps, so count ratings with `rating_observed`, not COUNT(rating_helpfulnessLevel). An unrated Note has all 41 copied rating fields NULL, `rating_observed=FALSE`, `rating_key_usable=FALSE`, and `rating_time_state='no_rating'`.
- **Timestamps:** use UTC consistently. Status `timestampMillis...` fields are milliseconds; `status_timestampMinuteOfFinalScoringOutput` is minutes. Preserve raw sentinels and flag invalid/negative durations rather than forcing them to zero. Key usability, time validity, and outcome eligibility are separate checks.
- **Coverage:** keep the complete Requests/batSignals cohort, define the eligibility feed and window, reduce matching Notes to distinct requested posts, and LEFT JOIN back to Requests. Rating-expanded rows must not multiply post counts. NULL/blank tweetId values are unusable for post matching, not invented post IDs. Eight source Notes have blank tweetId where the previous input had NULL; those values remain unchanged.
- **Source scope:** ratings for Note IDs absent from the selected Notes do not enter this file. Missing matches do not establish platform-wide absence. Topic differences are observational, not causal effects.
- **File size:** use DuckDB or another columnar query engine to read only required columns and filter/aggregate before collecting results. Do not load the full 200-million-row, 121-column file into pandas. Parquet is self-contained and can be shared without local source paths.
- **Version:** this delivery is rating-grain. Do not apply the old one-row-per-Note assumption or old aggregate-field formulas to it. Use RESULTS.md and its validation files to identify this run.

## 8. Reading the delivery

```python
import duckdb

con = duckdb.connect()
con.execute("SET TimeZone = 'UTC'")
path = "notes_ratings__status_join.parquet"  # same folder as this guide

preview = con.execute("""
    SELECT noteId, summary_clean, rating_observed,
           rating_helpfulnessLevel, hours_since_note_creation
    FROM read_parquet(?)
    LIMIT 10
""", [path]).fetchall()
```

Read `RESULTS.md` for source/output counts and completed validation. When sharing, upload this guide, RESULTS.md and the main Parquet together. The accompanying JSON/CSV evidence is useful for audit and reproducibility but is not required to read the Parquet. Only use a build after `_INCOMPLETE` is absent and `validation_summary.json` reports `pass`.
