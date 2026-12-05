# Community Notes Explorer Final Demo and Acceptance Guide

This guide covers the local dashboard connected to the analysis team's `final-round-v1` handoff. Start the demo with the project question and use the dashboard to show how a Product Manager can choose what to investigate.

## 1. Opening and data flow

**Suggested opening.** “Our user is a Community Notes Product Manager. They need to identify which eligible posts had no new Note observed within seven days and understand how Notes across topics differ in ratings and time to first system status. The Requests and Notes tabs help the PM decide which coverage gaps and topics to investigate first.”

The workflow is feed eligibility → possible new Note → ratings → possible first Helpful or Not Helpful system status. The data show observed events and support investigation. They do not establish why someone wrote a Note, when it was publicly displayed, or whether adding contributors would improve outcomes.

Requests counts **posts within each Feed** and matches against all **3,137,735 supplied Notes**. Notes counts **individual Notes** and compares **985,734 Notes across nine substantive v1 topics**. Date filters and denominators are independent between tabs.

## 2. Before the demo

1. In the team repository, keep the handoff files at their original relative paths. Install the dependencies from `requirements.txt` and run `python -m streamlit run main.py` from the repository root. The included display bundle is sufficient to launch the app. To rebuild it from the analysis handoff, run `python build_dashboard_browser_data.py`.
2. Confirm that the header reads **Validated handoff · Final round v1**. Reset both tabs and compare the default numbers below.
3. Use a wide desktop window. Both pages scroll vertically, and the Explore topics list also scrolls within its panel.
4. For the final recording, use the **deployed app**. Test the public URL while signed out first, then use that same URL in the demo. Open **Data Scope and Validation** on screen when explaining the data.

## 3. Requests tab

| Control or result | Meaning and denominator | What to show |
| --- | --- | --- |
| **From / To** | Inclusive UTC dates when posts became eligible in the selected Feed. | Change the dates to update the summary cards, weekly chart, daily chart, and Feed comparison. A reversed or out-of-range selection displays a warning. |
| **Feed** | Standard, Small, Large, and XL are separate eligibility lists. Standard is the default. A post can appear in several feeds. | Switch to XL. The cards and line charts update for XL, while Compare feeds still shows all four feeds. |
| **7-day follow-up** | Each post is observed for a fixed seven days starting at its own eligibility timestamp. Only posts with the full follow-up by the cutoff enter the denominator. | Explain that the date range selects posts and the seven-day rule determines whether each post can be evaluated. |
| **Observed coverage** | Eligible posts with at least one new supplied Note within seven days divided by eligible posts with full follow-up. Each post counts once per Feed. | The default Standard range, September 7–30, 2026, shows **3,398 / 6,372 = 53.3%**. |
| **Eligible posts** | The denominator for observed coverage. Cases with incomplete follow-up appear separately. | The default has **6,372** eligible posts and **3,004** awaiting full follow-up. |
| **No new Note observed** | Eligible posts minus posts with an observed qualifying new Note. This is a gap in the supplied data. | The default has **2,974**. The data alone cannot determine whether those posts needed a Note. |
| **Weekly observed coverage** | Monday–Sunday UTC eligibility weeks. Calculate each rate from the week's summed numerator and denominator. | Hover for counts and select a week to update the daily chart and Feed comparison. **Partial week** indicates that the selected range does not include the full calendar week. |
| **Daily coverage** | Seven calendar positions in the selected week. Each post still has its own seven-day window. Out-of-range dates are blank. Days with no mature denominator show **N/A**. | Select September 14 and hover over September 18. Standard shows **243 / 436 = 55.7%**. |
| **Compare feeds** | Each Feed's eligible count, counts with and without a new Note, coverage rate, and incomplete follow-up count, for the selected week. | Compare feeds side by side. Their populations overlap, so adding rows would double-count some posts. |
| **Reset Requests** | Restores Standard, September 7–30, and the default week selection. | Change the Feed or dates, then reset and confirm the default cards. |

**Demo example.** Select the week of September 14. Standard shows **1,461 / 2,872 = 50.9%**. Compare Small (**1,461 / 2,868**), Large (**6,436 / 16,647**), and XL (**10,352 / 47,060**), then inspect the daily chart. A PM could investigate where the number of uncovered posts is substantial, while accounting for different Feed populations.

**Edge case.** The week beginning September 28 has no Standard denominator with full follow-up, so it shows **N/A**. The Requests cutoff is September 30, 2026 at 04:01 UTC.

## 4. Notes tab

| Control or result | Meaning and denominator | What to show |
| --- | --- | --- |
| **From / To** | Inclusive Note creation dates in UTC. The default spans January 28, 2021–September 30, 2026. | Narrow the range to September 7–30, 2026 and confirm the cards and charts update. |
| **Topics** | Choose one or more of the nine substantive v1 topics. An empty selection displays all nine. | Select two topics. The scatter highlights them, and the pie and rating charts focus on the selection. |
| **Clear selection / Reset Notes** | Clear selection restores all topics with the current dates. Reset also restores the full date range. | Try both controls. The Requests filters are independent. |
| **Scope summary** | Shows the selected Note count, all substantive-topic Notes in the period, and Notes without a substantive topic. | At the default, **985,734** have a substantive topic and **2,152,001** do not, totaling **3,137,735**. |
| **Notes in selected topics** | Counts each Note once in the date and topic selection. | The default is **985,734**. With several topics selected, the card gives their combined count. |
| **Notes with usable ratings** | Notes with at least one usable rating divided by all Notes in the same selection. | The default is **846,885 / 985,734 = 85.9%**. Notes without a usable rating remain in the denominator. |
| **First status within 7 days** | Notes that first received Helpful or Not Helpful system status within seven days divided by Notes with full follow-up and usable status history. | The default is **145,774 / 863,998 = 16.9%**. Another **121,736** Notes fall outside the evaluable denominator. |
| **Which topics may need attention?** | Each dot is a topic. The x-axis shows seven-day first-status completion and the y-axis shows median hours among Notes that completed within seven days. Dot size represents Note volume. Shading marks lower completion and longer waits relative to all classified Notes in the same dates. | Hover for precise counts, rates, and median hours. Select dots to compare topics. Use the list when dots are close together. |
| **Explore topics** | A scrollable list ordered by seven-day completion, with rates and median hours for each topic. Its summary reflects the selected topics. | Select one or several topics by name and observe the linked charts. |
| **How are Notes distributed by topic?** | Each topic's Note count divided by the total Note count across the selected topics. | Compare the pie and its numerical legend. A single selected topic accounts for 100% of the selection. |
| **Which topics have usable ratings?** | Share of each topic's Notes with at least one usable rating. | Hover for the number of Notes with and without a usable rating. |
| **How do rating categories differ?** | Helpful, Somewhat Helpful, and Not Helpful shares of valid ratings. The total at right counts valid ratings. Ratings accumulate across the supplied snapshot. | Compare the colored segments and hover for counts. A rating category records a rating opinion. The system status is a separate outcome, and broad agreement is not measured. |

**Demo example.** Compare **Health & Medicine** with **Technology, Platforms & Media** in the full date range.

| Topic | Notes | First status within 7 days | Median among completed Notes | Notes with usable ratings |
| --- | ---: | ---: | ---: | ---: |
| Health & Medicine | 71,224 | 8,570 / 66,976 (12.8%) | 6.4 hours | 90.8% |
| Technology, Platforms & Media | 193,409 | 36,861 / 162,798 (22.6%) | 6.1 hours | 83.3% |

Health & Medicine has lower completion even though a larger share has a usable rating. A PM could investigate the topic's mix of Notes and status-history coverage before deciding where to put additional effort.

The nine topics cover about **31.4%** of supplied Notes. The remainder includes 1,003,264 non-English or unknown-language Notes, 746,699 Other / Unclear, 334,822 Note not needed, 67,115 too short or blank, and 101 Unclassified. Final approval of the v1 topic mapping remains open.

## 5. Data Scope and Validation

Open the panel and cover these three points.

1. The Requests data contain **697,681 post × Feed records**. Requests matching uses all **3,137,735 supplied Notes**. The Notes topic comparison uses **985,734 classified Notes**.
2. On September 30, 2026, the Requests cutoff was **04:01 UTC** and the conservative Status cutoff was **03:59 UTC**. Cases without full follow-up are excluded from seven-day rates. Notes with unusable status history are also excluded from the first-status denominator. Median time uses completed Notes only.
3. Ratings are cumulative snapshot opinions. Exact completion times for the Notes and Ratings snapshots were not supplied. The dashboard supports investigation and does not establish causal effects.

The current demo covers fixed seven-day follow-up, Feed comparison, date and topic filters, chart interactions, and the scope panel. Features outside this version include alternative follow-up windows, a Notes Feed filter, first-day rating activity, raw-row exports, individual Request clicks, time to public display, a deduplicated cross-Feed total, and a formal topic priority score.

## 6. Acceptance and evidence

| Check | Expected result | Recorded status and evidence |
| --- | --- | --- |
| Analysis handoff | All 34 checks pass | Passed according to `source_manifest.json` and `dashboard_validation.md`. |
| Requests grain and totals | 697,681 unique post × Feed rows | Passed. All daily Feed groups matched the display data in `verify_final_dashboard.py`. |
| Notes grain and metrics | 985,734 unique classified Notes across nine topics | Passed. Daily topic counts, rating totals, status numerators and denominators, and topic medians matched in `verify_final_dashboard.py`. |
| Notes scope | 3,137,735 total and 2,152,001 without a substantive topic | Passed against the daily scope data. |
| Default cards | Requests 53.3%. Notes 985,734 total, 846,885 with usable ratings, 145,774 / 863,998 with first status in seven days | Passed in local calculation checks. |
| Filter calculations | Feed, date, and topic selections update the relevant results | Local calculation checks passed, including XL and a two-topic example. |
| Local app startup | Loads the dashboard without app errors | Passed in Streamlit AppTest. |
| Visual and live acceptance | Both tabs render cleanly. Labels, hover details, scrolling, filters, and resets work. The deployed URL opens while signed out and matches local results. | **Pending.** Verify in the browser and record the URL and results before submitting. |
| Snapshot metadata and topic approval | Exact Notes and Ratings snapshot completion times and final v1 topic approval | **Pending team confirmation.** |

During questions, name the selected Feed or topic, dates, unit, numerator, denominator, and exclusions. Describe the observation and what the PM would investigate next.
