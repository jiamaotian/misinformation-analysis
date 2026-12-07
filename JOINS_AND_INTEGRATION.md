# Julia — Notes, Ratings and Status integration

The official team delivery is [Task2_Handoff](Task2_Handoff/README.md). It includes
this completed Note-level integration and a portable loader for on-demand rating
detail joins. The giant physical detail export was stopped by user choice; its
partial files are not released.

This is task 2: retain every supplied Note, attach Status and summarize Ratings
without multiplying Notes rows. The current Notes input is **Euan's completed
`Cleaned_data_final/notes_text_clean.parquet`**. It replaces the five Notes ZIP
members. Ratings and Status still come from the ZIP files in `Cleaned_data_final/`.
Neither the older `cleaned_v2/` data nor the 15,430-note main-branch dashboard
subset is used.

The integration validates structure and accounting and preserves Euan's supplied
Notes cleaning output. It does not repeat text cleaning or independently certify
upstream cleaning decisions. A successful join does not establish snapshot
completeness or that all platform ratings or status observations were supplied.

The completed full-data run and its counts are recorded in
[integration results](reports/julia_integration/RESULTS.md), with small saved
validation evidence beside it. The large generated tables are kept locally.

## Run

From the repository in PowerShell, using the existing Python environment:

```powershell
& ..\.venv\Scripts\python.exe scripts/integrate_notes.py `
  --notes-file Cleaned_data_final/notes_text_clean.parquet `
  --output-dir outputs/julia_integration_euan_notes
```

The only Python dependency for this script is DuckDB (already in
`requirements.txt`). No pandas or extra timezone package is needed. All SQL
sessions use UTC. Existing timestamp fields and raw values are preserved.

With `--notes-file`, the script extracts only Ratings and Status Parquet members
into `outputs/julia_integration_inputs/` and reads the selected Notes file
directly. The Notes file's SHA-256 is saved in the manifest. Original Notes ZIP
members are marked `replaced_by_selected_notes_file` in the archive inventory;
they are not appended to the selected Notes table. Cached files are checked against archive CRC and
length; conflicting or repeated archive members stop the run. A renamed
`.parquet(1)` download is excluded only after matching an original member by
length, CRC and SHA-256. Its disposition appears in `archive_inventory.json`.
The exact member
list is saved to `source_manifest.json`. Only manifest-listed files are read,
so stray cached files cannot enter a rerun.

The command above writes to `outputs/julia_integration_euan_notes/`. This directory
must be new or empty; existing results are never overwritten. The earlier
ZIP-Notes run remains in `outputs/julia_integration_final/`. To use a revised
Notes file and a revised Ratings/Status ZIP release:

```powershell
& ..\.venv\Scripts\python.exe scripts/integrate_notes.py `
  --input-dir path/to/reviewed_zips `
  --notes-file path/to/reviewed_notes.parquet `
  --cache-dir outputs/julia_integration_inputs_reviewed `
  --output-dir outputs/julia_integration_reviewed
```

The ZIP directory must contain the intended `ratings/` and `noteStatusHistory/`
Parquet members. If `--notes-file` is omitted, the script uses the `notes/` ZIP
members instead and defaults to the historical output path
`outputs/julia_integration_final/`. It does not automatically discover a loose
Notes file. No automatic date cutoff, topic filter, `use_for_topics` filter or
sample is applied.

Euan's Notes schema supplies `createdAt` as a typed timestamp and includes
`summary_raw`, `summary_clean`, `topic_text`, language information, duplicate-text
flags and `use_for_topics`. All supplied fields and their types are preserved.
Duplicate-text flags do not trigger row deletion: separate Notes with identical
text remain separate Notes.
For the Status creation-time check, `epoch_ms(createdAt)` is compared to the
Status `createdAtMillis`; no replacement timestamp column is added to Notes.
The older `summary` and `createdAtMillis` Notes fields are not recreated as aliases.

## Join rules

1. Require nonblank, unique `noteId` in Notes and Status. Stop on duplicates;
   do not silently discard Notes or select an arbitrary Status record.
2. Preserve IDs as strings. Reject floating point ID columns, which may have
   already lost precision. Do not infer matches from text, authors, or dates.
3. Check `(noteId, raterParticipantId)` across **all** Ratings shards. Exclude
   missing-key records and **all records in repeated key groups** from usable
   rating metrics, retaining their source rows and recording exclusions.
   This conservative policy also excludes exact repeats; Euan can review them
   and provide a deduplicated release. No claim is made that repeats are fraud
   or that the last rating is authoritative.
4. Aggregate Ratings by `noteId` before two left joins from Notes. Ratings and
   Status for IDs absent from Notes remain in the sources and are separately
   reported. They do not create new Notes rows.
5. Keep all original Notes columns, including text and cleaning provenance.
   Prefix every attached Status column with `status_` to prevent collisions.

The supplied Status file is treated as one snapshot row per Note, with summary
history fields. It is not reconstructed as a complete transition event log.

For the 235-million-row release, rating keys are first routed into 64 temporary
Parquet partitions. Full ID pairs are grouped within each partition; hashes
only route rows and never establish key equality. This bounds memory without
sampling or omitting shards. Temporary key files are removed after successful
validation. All original Notes fields are also checked in 16 partitions.

## Outputs and field meanings

| Output | Grain and purpose |
| --- | --- |
| `notes_integrated.parquet` | Exactly one row per supplied Note; topic classification and note-level comparisons |
| `ratings_by_note.parquet` | One row per source rating note ID, including unmatched IDs and a possible NULL-key group |
| `repeated_rating_keys.parquet` | Repeated contributor/note pairs and their source row counts, for Euan's review |
| `notes_without_status.parquet` | IDs of preserved Notes without matching Status |
| `notes_without_ratings.parquet` | IDs of preserved Notes without any matching source rating |
| `status_without_notes.parquet` | Status IDs absent from supplied Notes |
| `ratings_without_notes.parquet` | Rating aggregates for IDs absent from supplied Notes |
| `integration.duckdb` | Output views, source views and a `ratings_usable` detail view for later window calculations |
| `join_validation.csv` | Explicit pass/fail row, key, preservation and accounting checks |
| `validation_summary.json` | Counts, scope, exclusions and completion status |
| `source_manifest.json` | Exact archive/member inventory with CRCs |
| `archive_inventory.json` | All archive members, scope exclusions and SHA-256-verified duplicate download exclusions |

The DuckDB source/detail views refer to extracted input files by absolute path.
Keep the cache in place to use those views, or rerun after relocating. The
standalone Parquet outputs can be shared without the cache.

| Field in Notes output | Definition |
| --- | --- |
| `status_observed` | A Status record matched this Note |
| `ratings_observed` | At least one source rating matched, including excluded ratings |
| `usable_ratings_observed` | At least one rating remains after key exclusions |
| `source_rating_count` | All matched source rating rows |
| `rating_count` | Matched rows with nonblank keys and a unique contributor/note pair |
| `excluded_rating_count` | Source count minus usable count |
| `repeated_key_rating_count`, `missing_key_rating_count` | Mutually exclusive reasons for excluding a rating |
| `helpful_count`, `somewhat_helpful_count`, `not_helpful_count` | Exact recognized helpfulness labels among usable ratings |
| `valid_helpfulness_count` | Sum of the three recognized label counts |
| `missing_helpfulness_count`, `unknown_helpfulness_count` | Usable ratings whose levels are blank/NULL or unrecognized |
| `observed_helpfulness_share` | `helpful_count / valid_helpfulness_count`; NULL when denominator is zero |
| `first_rating_at_ms`, `last_rating_at_ms` | Earliest/latest positive parseable time among usable ratings; NULL if absent |
| `status_creation_time_matches` | Compare Status `createdAtMillis` to `epoch_ms(createdAt)` for Euan's Notes, or to Notes `createdAtMillis` for the older schema; NULL if either value/Status is absent |

Missing Status fields, rating times and undefined shares remain NULL. A count of
zero means **zero observed rows in this supplied snapshot** and is supported by
the join; it does not imply no real-world activity. Missing helpfulness is never
converted into NOT_HELPFUL. No labels are inferred from legacy boolean columns.

## Handoff to teammates

- **Euan:** the completed Notes file is now the selected source; retain its
  cleaning provenance and review key exclusions and unmatched counts if needed. A false
  `status_creation_time_matches` is flagged, not silently corrected.
- **Yoojin:** use Euan's `topic_text` or `summary_clean` in the integrated table.
  The upstream `use_for_topics` flag is preserved but does not filter integration.
  Apply an explicit classification eligibility policy and retain all Notes in
  the master table, including Notes without ratings or Status.
- **Jiamao:** use `rating_count` for usable rating activity and
  `valid_helpfulness_count` for the rating helpfulness denominator. For pooled
  helpfulness, divide summed helpful counts by summed valid counts; averaging
  per-note shares gives a different, equally weighted Note metric. Use the
  `ratings_usable` detail view for time-window metrics, with explicit timestamp
  eligibility and windows. This view includes orphan ratings: first join it to
  the selected Notes cohort by `noteId`. The aggregate table applies no time-validity or
  observation-window restriction. Do not infer a response outcome merely from
  a Status match; validate history, matching creation times, event labels,
  durations and observation maturity in task 4.
- **Jiamao / Kaitlyn:** overall coverage needs the separate `batSignals` Requests
  data, including posts without Notes. A Notes table cannot supply that
  denominator. These archives remain unchanged; this task does not calculate
  overall coverage or restrict Requests to matched Notes.
- **Peyton:** use an output only after `_INCOMPLETE` is absent and
  `validation_summary.json` says `pass`. Re-run integration after the final
  validated release and before deployment.

## Verification

```powershell
& ..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Adversarial fixtures cover multiple Notes on one post, multiple ratings per
Note, conflicting repeated rating keys, missing keys/levels, legacy labels,
orphan records, Notes with no matches, and refusal to join duplicate Notes or
Status keys. Full-run gates additionally compare all original Notes fields
with `EXCEPT ALL`, verify both directions of the Notes ID set, and reconcile
rating categories and matched/unmatched source counts.
