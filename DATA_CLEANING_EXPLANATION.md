# Data Cleaning Logic and Why the Dashboard Shows About 1,000 Notes

## Dataset version

This explanation uses the **main branch at commit `73ee711e149fb5fca0953657598da8033e5ad1b1`**. Local `main` and `origin/main` pointed to the same commit when inspected. Prepared dataset counts were verified directly from the Parquet files in that commit. Response counts were recalculated using its analysis code.

The dashboard uses selected supplied shards. The separate multi-million-note `cleaned_v2/` dataset on the Julia-Chen working branch is outside this explanation's scope.

## Cleaning steps and rationale

### 1. Define the source scope

The Notes/Requests workflow processes all rows of the agreed `notes-00001.tsv` and `batSignals-00000.tsv`. The initial Ratings/Status workflow processes `ratings-00006.tsv` and `noteStatusHistory-00000.tsv`. Source manifests record hashes, scope, and counts.

| Source | Input rows | Cleaned rows |
| --- | ---: | ---: |
| Notes | 15,430 | 15,430 |
| Note Requests | 499,888 | 499,888 |
| Initial Ratings file | 27,038,662 | 27,038,662 |
| Status History | 3,343,818 | 3,343,818 |

These are selected files, not the complete Community Notes release. Large Ratings or Status counts do not imply that every record matches the supplied Notes shard. Inventorying or extracting other raw archives does not automatically include their notes in the dashboard.

### 2. Preserve source fields and remove only exact duplicates

Original fields are read as strings to preserve long identifiers, blank values, text, and literal labels. Typed derivatives and quality flags are added separately. Source cleaning removes only rows identical across all original fields; other concerns remain flagged for review.

Repeated `tweetId` values in Notes are legitimate because several notes may concern one post. Ratings use `(noteId, raterParticipantId)` as their candidate key because multiple contributors may rate a note.

The Notes run removed **zero exact duplicates** and found zero conflicting note IDs. All 15,430 supplied notes survived cleaning.

### 3. Check missing values, identifiers, and categories

The workflows profile missing fields, invalid identifiers, unexpected binary values, and categorical labels. They do not apply blanket missing-value deletion or invent replacement values.

For example, `believable`, `harmful`, and `validationDifficulty` are empty in every supplied Notes row, and `sourceLinks` is empty in 379,877 request rows. These fields remain available. No checked nonblank Notes binary indicator falls outside 0/1.

Ratings receive normalized helpfulness labels and a validity flag for `HELPFUL`, `SOMEWHAT_HELPFUL`, and `NOT_HELPFUL`. Missing or legacy levels are excluded from helpfulness denominators when applicable, rather than counted as negative opinions.

### 4. Convert timestamps and flag unusable values

Raw timestamps remain available alongside derived UTC dates and quality flags. Timestamp units are handled explicitly, including the minute-based final-scoring field in Status.

For Notes/Requests, nonpositive eligibility values produce missing derived dates and flags while retaining the original value. All observed nonpositive eligibility values in that run are `-1`; the cleaner does not assign an undocumented meaning to them.

Status processing checks first-status labels, event times, negative response intervals, and label/time consistency. Missing history is distinguished from a supported observation that a note remains in Needs More Ratings (NMR).

The dashboard applies **October 2, 2026, 23:59:59.999 UTC** as a shared provisional cutoff. Its policy records `cutoff_verified: false`: selecting that date does not establish source completeness or a common download snapshot. Records after the cutoff can remain stored while being ineligible for analysis.

### 5. Validate joins and build compact dashboard inputs

`prepare_dashboard.py` validates cleaned-file keys, reconciles Ratings/Status row counts and QC flags to saved reports, and matches those records to supplied Notes IDs.

- Status is left joined to Notes with one-to-one validation. Notes without matching Status remain stored.
- Ratings are retained for matching Notes IDs. Ambiguous repeated contributor/note pairs are quarantined rather than resolved by arbitrary first-row selection.
- Requests remain a separate post-level table. Unmatched requests remain available for coverage calculations.

There are **10,638 notes with matching Status** and **4,792 without**. The initial Ratings scan matched only 3,499 rating rows. Additional imports expanded the Ratings table:

| Stage | Net added rating rows | Running total |
| --- | ---: | ---: |
| Initial cleaned Ratings match | 3,499 | 3,499 |
| `ratings-00001.zip` | 0 | 3,499 |
| `ratings-00008.zip` | 104,210 | 107,709 |
| Additional `ratings-00006.zip` import | 3 | 107,712 |

Additional imports require matching note IDs, usable rating times at or after note creation and at or before the cutoff, and a nonblank contributor ID. They remove identical rating records and exclude conflicting contributor/note pairs. The final import removed 3,358 duplicate records before adding three net rows.

### 6. Separate stored data from analysis eligibility

The committed dashboard tables contain:

| File under `outputs/dashboard/` | Rows | Unit/scope |
| --- | ---: | --- |
| `notes.parquet` | **15,430** | Distinct notes; all collaborative and non-media |
| `requests.parquet` | **499,888** | Distinct requested-post IDs |
| `ratings.parquet` | **107,712** | Ratings matched to 5,370 supplied notes |

The `datasets.ratings` section in `validation.json` describes the initial scan. Subsequent imports are documented under `additional_ratings`; the current prepared file establishes the final rating count.

**Coverage:** Select requests with a positive, parseable eligibility timestamp for the chosen feed, within the selected dates, and with a complete 7-, 14-, or 28-day window before the cutoff. Count a request once if a supplied note appears on the same post from eligibility through the inclusive window end. No observed note in this subset does not establish platform-wide absence.

**Response:** Select notes by creation date, classification, and type. Require a complete observation window, matching Status with the same creation timestamp, and consistent usable history. Supported histories include a valid first Helpful/Not Helpful transition or an explicitly supported still-NMR state. Missing/unusable histories are excluded from the response denominator; eligible notes without ratings remain included. A transition after the selected window counts as no transition within that window. The median uses only completed transitions.

**Date controls:** Supported Response endpoints come from mature notes with usable Status and at least one supplied matched rating. The default range covers the final 28 calendar dates ending on the latest supported date. All eligible notes inside the resulting interval can enter the denominator, including notes without ratings.

**Ratings metrics:** First-day activity counts usable ratings within 24 hours of note creation. Helpfulness uses recognized rating levels within the observation window. These denominators differ from the number of stored notes.

## Why are there only about 1,000 notes in your data?

**The main-branch dataset contains 15,430 notes. Dashboard totals on the order of 1,000–2,000 are filtered analysis cohorts, not the full cleaned Notes file.**

Two stages explain the smaller totals: the dashboard begins with one agreed Notes shard, and the response view then restricts dates, observation maturity, and usable matched Status history. User-selected classifications and dates can reduce the count further.

Recalculating the default Response selections from main, including all classifications and note types, gives:

| Window | Default creation dates, UTC (inclusive) | Notes in selected dates | Missing Status excluded | Eligible notes | Completed first-status events |
| --- | --- | ---: | ---: | ---: | ---: |
| 7 days (initial default) | Aug 29–Sep 25, 2026 | 2,395 | 520 | **1,875** | 94 |
| 14 days | Aug 22–Sep 18, 2026 | 2,153 | 456 | **1,697** | 85 |
| 28 days | Aug 8–Sep 4, 2026 | 2,058 | 412 | **1,646** | 88 |

For these specific selections, no selected notes are immature and no matched histories are unusable; the within-range exclusions are missing Status matches. Other selections can have different exclusions.

Peyton's workflow also documents an optional `PREVIEW_ROWS = 1000` for quick inspection. However, the saved final manifest records `preview_rows: null`, and the cleaning report records all 15,430 notes. The committed dataset is therefore not a 1,000-row preview. Separately, the scatter plot caps display at 2,000 completed notes without changing aggregate calculations.

An exact displayed count of 1,000 requires its particular filter state to explain. The verified initial default is **1,875 eligible notes**.

### Suggested presentation answer

> Our main-branch dataset contains 15,430 notes from one supplied Notes shard, and all rows were retained during cleaning. The dashboard shows a smaller analysis cohort because it applies a selected date range, requires a complete observation window, and excludes notes without usable matching status history. For example, the default seven-day Response view includes 1,875 eligible notes. The roughly one-to-two-thousand-note total therefore reflects input scope and analysis filters, rather than notes lost during cleaning. These results describe the supplied subset, not all Community Notes.

## Evidence inspected on main

These paths refer to commit `73ee711`, and may differ from files on the current working branch. Inspect any source with `git show main:<path>`.

- `phase2-peyton/FINDINGS.md`, `evidence/cleaning_report.csv`, and `evidence/manifest.json` under that workflow: scope, retained rows, and full-file configuration.
- `phase2-peyton/clean_notes_requests.py` and `yoojin_phase 2/clean_ratings_status.py`: source-cleaning rules.
- `prepare_dashboard.py`, `add_dashboard_ratings.py`, and `outputs/dashboard/validation.json`: integration checks, join gaps, and rating imports.
- `outputs/dashboard/notes.parquet`, `ratings.parquet`, and `requests.parquet`: directly checked prepared counts.
- `window_analysis.py`, `dashboard_windows.py`, and `phase2-euan/coverage_analysis.py`: calculation rules, dates, and default filters.
- `dashboard_policy.json` and `SNAPSHOT_STATUS.md`: provisional cutoff and snapshot limitations.
