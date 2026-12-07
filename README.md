# X Community Notes Explorer

- **Final response letter:** [Open the response letter in Google Docs](https://docs.google.com/document/d/1bEvQAaz0o16FNeCNyxFCtz80TKJPmh9Cy4atXgTOl64/edit?usp=sharing)
- **Final demo video:** [Watch the final group walkthrough](https://drive.google.com/file/d/1aVV8n0wjC6qjxzdpBlnH4Imt6SWn6jsa/view?usp=sharing)
- **Live app:** [X Community Notes Explorer](https://misinformation-analysis-6f5zzljdq2yngdkuzbc7hv.streamlit.app/)
- **GitHub repository:** [misinformation-analysis](https://github.com/jiamaotian/misinformation-analysis)

The dashboard helps a Community Notes product manager identify observed coverage gaps and topic differences worth investigating in supplied X Community Notes data. It brings coverage, topic volume, rating activity, rating opinions, and first system-status outcomes into two linked analytical views. Results support investigation; they do not establish why a difference exists, whether a post needs a Note, or which intervention would work.

## Main features

### Requests: where are the observed coverage gaps?

- Choose Standard, Small, Large, or XL feed and a range of post-eligibility dates.
- Review observed seven-day coverage, eligible posts, and posts without a new observed Note.
- Select a week in the coverage chart to inspect its daily detail and compare all four feeds for that week.
- Reset Requests to its default view independently of the Notes tab.

### Notes: how do topics differ in ratings and outcomes?

- Filter Note creation dates and select one or more of nine substantive topics.
- Compare seven-day first-status completion and median waiting time in the topic scatterplot.
- Inspect topic distribution in a pie chart with direct percentage labels, a count/percentage legend, and distinct topic colors. Technology, Platforms & Media is orange. A single selected topic accounts for 100% of that selection.
- Compare the share of Notes receiving usable ratings and the Helpful / Somewhat Helpful / Not Helpful shares of individual ratings. Rating percentages are displayed directly.
- Read findings that update with the selected topics and dates, clear topic selections, or reset Notes.
- Expand **Data Scope and Validation** for plain-language definitions, exclusions, and interpretation limits.

### Five distinct analytical questions

| Question | Plot |
| --- | --- |
| How does observed seven-day coverage change over time? | Weekly coverage trend, with daily detail for the selected week |
| How do topics differ in status completion and waiting time? | Topic scatterplot |
| How are Notes distributed across topics? | Labeled topic pie |
| Which topics receive usable ratings? | Share of Notes with at least one usable rating |
| How do rating opinions differ by topic? | Helpful / Somewhat Helpful / Not Helpful rating shares |

The daily coverage chart is a drill-down of the weekly measure, not an additional unique analytical metric.

## Default views and data scope

| Measure | Default result |
| --- | --- |
| Standard coverage, September 7-30, 2026 | **3,398 / 6,372 = 53.3%** |
| Eligible Standard posts with no new Note observed | **2,974** |
| Standard posts with incomplete seven-day follow-up | **3,004**, outside the coverage denominator |
| Classified Notes across the full Notes date range | **985,734** |
| Classified Notes with usable ratings | **846,885** |
| First system status within seven days | **145,774 / 863,998 = 16.9%** |

The supplied scope contains **3,137,735 Notes**. Topic comparisons include **985,734 Notes across nine topics**, or **31.4%** of that scope. The remaining **2,152,001** are outside the substantive-topic comparison, including non-English/unknown-language, unclear, not-needed, too-short/blank, and unclassified text. This subset may not represent all Community Notes.

Requests contains **697,681 post-and-feed records** and matches against all supplied Notes. A post can appear in more than one feed, so adding feed totals double-counts some posts.

The default Notes range is **January 28, 2021-September 30, 2026**. Requests filters post-eligibility dates; Notes filters Note creation dates. All dates use UTC, and the two tabs' filters are independent.

### Interpretation and limitations

- Coverage means at least one new Note in the supplied data appeared within seven days of eligibility in the selected feed. No observed Note does not prove that a post needed a Note or that none exists elsewhere.
- Seven-day outcomes require full follow-up. System-status rates also exclude Notes with missing or unusable status history. Excluded cases are shown separately.
- First system status can be Helpful or Not Helpful. It is distinct from an individual contributor's rating and does not establish when a Note was publicly displayed.
- Median waiting time includes only Notes reaching a first status within seven days, not all Notes.
- Rating percentages count individual opinions; Notes with more ratings have more influence. Ratings are cumulative snapshot totals, so filtering creation dates does not equalize rating exposure.
- The analysis uses **September 30, 2026 at 04:01 UTC** as the coverage cutoff and **03:59 UTC** as the status cutoff. Exact Notes/Ratings snapshot completion times and final topic-map approval remain unconfirmed in the supplied analysis documentation.
- The dashboard describes associations in the supplied records and does not establish causal effects.

## Run locally

Use Python 3.12. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run main.py
```

Open http://localhost:8501. Root `main.py` embeds the root `dashboard-prototype.html` and `dashboard_browser_data.js`; both assets must remain beside it. The included display data are sufficient to launch the app. The private analysis handoff and earlier Parquet preparation pipeline are not required at runtime.

## Deployment

The existing Streamlit Community Cloud deployment uses branch **main**, entry point **main.py**, and Python 3.12. Changes to these root dashboard assets are used by that deployment.

Poying's original final dashboard, English demo guide, rebuild script, and source-reconciliation script are available on [clean-poying under Final Analysis](https://github.com/jiamaotian/misinformation-analysis/tree/clean-poying/Final%20Analysis). That branch's entry point is `Final Analysis/main.py`; the current main-branch deployment uses the root entry point described above.

Rebuilding display data requires the private analysis handoff outputs under `data/dashboard_handoff/final-analysis/outputs/` and the final-analysis builder. Do not use the earlier dashboard preparation commands to reproduce the final display bundle.

## Verification and submission materials

The response letter and final video are linked at the top of this README. The required Brightspace deliverable is a PDF response letter; export the final Google Doc as `response-letter.pdf`. Keep the repository, app, and video accessible through finals week.

The PORTS review skill, reusable final-dashboard verifier, and supporting review evidence are in [draft PR #9](https://github.com/jiamaotian/misinformation-analysis/pull/9), which has not yet been merged into main. Its seven check groups independently aggregate the display bundle and execute the dashboard scripts with a simulated document. Negative-control fixtures confirm that wrong displayed coverage and inconsistent rating totals are detected. These checks do not establish original-source reconciliation, live visual quality, anonymous access, or availability.

Before final sign-off, test both tabs, all feeds, topic/date filters, resets, invalid/empty selections, scrolling, and percentage-label readability on the deployed app while signed out. Confirm viewer permissions on the response letter and video. The submission links were supplied by the team; their contents and sharing settings have not been independently verified in this update.

Earlier controls, data counts, and preparation details are retained in [the historical README](https://github.com/jiamaotian/misinformation-analysis/blob/2369d1b/README.md). They describe the earlier dashboard, not the final root app.
