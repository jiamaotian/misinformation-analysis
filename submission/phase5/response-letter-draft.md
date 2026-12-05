# DSO 576 - Final Project Response Letter

**DRAFT: complete the marked team details and live acceptance before exporting as response-letter.pdf.**

Project: **X Community Notes Explorer**

- GitHub repository: https://github.com/jiamaotian/misinformation-analysis
- Live app: https://misinformation-analysis-6f5zzljdq2yngdkuzbc7hv.streamlit.app/
- Final 5-8 minute demo: **[TEAM: INSERT FINAL VIDEO URL; VERIFY VIEWING PERMISSIONS AND DURATION]**
- Submitted by: **[TEAM: NAME]**
- Team members: **[TEAM: COMPLETE FULL-NAME ROSTER]**
- Final repository revision: **[TEAM: INSERT THE SUBMITTED COMMIT AFTER MERGING DOCUMENTATION]**

Dear Professor Yeganeh,

Thank you for clarifying that the deduction concerned analytical depth and dashboard usability rather than the earlier 1,000-Note limitation. We used your feedback to revise X Community Notes Explorer around a product manager's decision: which observed coverage gaps and topic outcomes deserve closer investigation? We retained coverage analysis and added topic comparisons that distinguish Note volume, rating activity, rating opinions, and first system-status outcomes.

The email provided to us is the complete feedback set for this response. The responses below follow its actionable points. Evidence links and file locations refer to the final repository; any pending item must be completed or accurately disclosed before submission.

## 1. Analytical depth

**Change.** The Notes tab compares nine substantive topics and includes findings that update with the selected topics and dates. It separates the share of Notes with usable ratings from the Helpful/Somewhat Helpful/Not Helpful mix of individual ratings, and from whether Notes receive a first Helpful or Not Helpful system status within seven days.

**Example and decision value.** With the full Notes date range, Health & Medicine has a higher share of Notes with usable ratings than Technology, Platforms & Media (90.8% versus 83.3%), but lower seven-day first-status completion (12.8% versus 22.6%). A product manager can identify this as a topic comparison to investigate, then examine Note age, rating mix, and status-history coverage before choosing a product intervention. The app makes these measures and denominators available together, rather than requiring manual joins and calculations across separate tables. It does not establish the cause of the difference.

**Verify.** Open Notes, keep the full date range, and select those two topics. Inspect the findings, status scatterplot, and usable-rating chart. Code: `dashboard-prototype.html`; independent arithmetic/handler checks: `scripts/verify_final_dashboard.mjs`.

## 2. Dashboard usability

**Change.** We use question-based chart headings, direct percentages, stable and more distinct topic colors, a labeled topic pie, reset controls, and explanations of the units and exclusions. Technology is orange. Pie labels reflect the selected topics rather than retaining full-dataset percentages. The two tabs have independent date filters.

**Reliability hardening.** We tested all feeds, every single-topic selection, a multi-topic selection, changed dates, invalid ranges, empty selections, and resets with the real scripts running in a simulated document. Empty/invalid Notes selections clear stale findings. These tests do not substitute for live visual acceptance.

**Verify.** Change feeds, choose a week, filter topics, change dates, and reset each tab. Single-topic pie selections should show 100.0%. **[TEAM: RECORD THE FINAL SIGNED-OUT LIVE CHECK AND ANY NARROW-SCREEN REPAIRS HERE.]**

## 3. Meaningful questions using topic analysis while retaining coverage

**Change.** We adopted topic classification as the analytical approach you suggested. Requests retains observed coverage and feed comparisons. Notes compares topic distribution, the availability of usable ratings, rating opinion shares, and status completion/waiting times.

**Scope.** The supplied data contain 3,137,735 Notes; 985,734 (31.4%) enter the substantive-topic comparison. The other 2,152,001 include non-English/unknown-language, unclear, not-needed, too-short/blank, and unclassified text. We state this prominently because the selected subset may not represent the complete dataset. Rating shares weight Notes with more ratings more heavily.

**Verify.** Notes scope summary and Data Scope and Validation. **[ANALYSIS OWNER: ADD HOW TOPICS WERE ASSIGNED, WHAT MANUAL/OTHER VALIDATION WAS DONE, AN EVIDENCE PATH, AND WHETHER FINAL TOPIC-MAP APPROVAL IS COMPLETE. DO NOT INVENT ACCURACY.]**

## 4. At least five plots with different metrics

| Analytical question | Plot and unit |
| --- | --- |
| How does observed seven-day coverage change over time? | Weekly share of eligible posts with a new observed Note. Daily coverage is supporting drill-down, not an additional unique metric. |
| How do topics differ in completion and waiting time? | Scatterplot: seven-day first-status rate versus median hours among completed Notes. |
| How are Notes distributed across topics? | Topic pie: shares and counts of selected classified Notes. |
| Which topics receive usable ratings? | Bars: share of each topic's Notes with at least one usable rating. |
| How do rating opinions differ across topics? | Stacked bars and direct percentages: Helpful, Somewhat Helpful, and Not Helpful shares of valid ratings. |

**Verify.** Requests contains the coverage plots; Notes contains the other four analytical views. The metrics and populations differ; we do not count a repeated coverage metric as another unique plot.

## 5. Clear data scope and limitations instead of raw code or JSON

**Change.** The expandable Data Scope and Validation panel uses plain-language headings and explanations. It distinguishes posts within feeds, individual Notes, individual ratings, and system statuses. It explains overlapping feeds, topic exclusions, full seven-day follow-up, missing status history, and the completed-only median. It also explains that ratings are cumulative snapshot totals, so filtering creation dates does not equalize rating exposure.

We disclose provisional topic mapping and unconfirmed exact snapshot completion times. The analysis uses September 30, 2026 at 04:01 UTC as the coverage cutoff and 03:59 UTC as the status cutoff. Those choices do not independently prove source completeness. No observed Note is not proof that a post needed a Note or that no Note exists elsewhere. A first status is not the time a Note was publicly displayed.

**Verify.** Open Data Scope and Validation on the live app. It should contain explanatory prose and bullets, not raw code or JSON.

## 6. Feedback acknowledgement and optional review

We understand the distinction between increasing sample size and improving the dashboard. Our response focuses on the user decision, analytical comparisons, and usability. **[TEAM: CONFIRM WHETHER A REPLY OR OPTIONAL ZOOM REVIEW OCCURRED; DO NOT CLAIM A MEETING THAT DID NOT HAPPEN.]**

## Skill/agent added and actual use

**Name:** Community Notes Review.

**Repository location:** `.agents/skills/community-notes-review/SKILL.md`.

We formalized this skill during final-submission hardening and used its PORTS instructions to review the current dashboard, create and run reusable verification, and compare the README with the actual deployment. The skill was not present during the earlier dashboard revisions; we do not claim it directed those earlier changes.

**Suggestion accepted.** The review found that the root README still described the earlier dashboard, different input files, a different cutoff, and controls absent from the final app. We accepted the recommendation to replace it with accurate final-app instructions and preserve the earlier text as historical documentation in `docs/legacy-dashboard-readme.md`. This fixes a reproducibility/usability problem outside the recorded demo.

**Advice changed.** Earlier, the agent recommended sorted bars instead of a topic pie. Peyton requested a pie with percentages directly on the chart and more distinct colors. We changed the design accordingly, and the newly added skill preserved that choice while checking the filtered and single-topic pie behavior. Commits `7c1db8b` and `b2b9b4f` show the labeled pie and revised colors. This design choice predates the skill's creation and is described separately from its new review work.

The actual PORTS instructions used are included in the appendix below, not merely linked.

## Checks, failures, and repairs

`scripts/verify_final_dashboard.mjs` runs seven groups of checks. `submission/phase5/verification.json` records the passing checks and hashes of the tested HTML/data. They independently recompute bundle arithmetic and execute actual dashboard scripts with a simulated document. Main baselines include:

- Standard, September 7-30, 2026: 3,398 / 6,372 = 53.3%; 2,974 eligible posts without a new observed Note; 3,004 with incomplete follow-up.
- Notes: 985,734 classified; 846,885 with usable ratings; 145,774 / 863,998 = 16.9% with a first status within seven days.
- Every daily rating-category group sums to its valid-rating denominator; completed waiting-time entries agree with completion counts.
- Both tabs, all feeds, single/multiple topics, changed dates, invalid/empty selections, and resets agree with independently calculated expectations.

Negative controls on temporary copies confirmed that the verifier catches an intentionally false coverage display and inconsistent rating-category totals. These temporary corruptions were test fixtures, not claims of production failures.

An earlier real deployment defect was missing HTML/data beside root `main.py`; commit `10d28ea` repaired it. The new final review also repaired the stale README. The regression checks protect displayed results, but no original row-level handoff was available for independent source reconciliation in this session. **[ANALYSIS OWNER: LINK ORIGINAL-HANDOFF RECONCILIATION EVIDENCE AND EXPLAIN ANY DIFFERENCES.]**

**[TEAM: INSERT ACTUAL LIVE ACCEPTANCE DATE, TESTER, DEPLOYED REVISION/OTHER EVIDENCE, AND RESULTS. SIGNED-OUT ACCESS, LAYOUT, AND CONTINUED AVAILABILITY HAVE NOT YET BEEN VERIFIED IN THIS WORKFLOW.]**

## Individual contributions

This table is incomplete until every teammate is included and confirms one concrete, verifiable contribution.

| Teammate | Contribution | Evidence |
| --- | --- | --- |
| Peyton [confirm full name] | Integrated final assets into the existing deployment and refined findings, scope explanations, direct chart percentages, topic colors, and final verification/documentation. | Commits `10d28ea`, `1909463`, `7c1db8b`, `b2b9b4f`, `2369d1b`; final submission-documentation commit to add. |
| Poying [confirm full name] | [CONFIRM exact analysis/data/topic-classification contribution.] | `clean-poying/Final Analysis/` is the source of the supplied final dashboard and display data; add specific commit/file evidence and confirm ownership. |
| Jiamao [confirm full name] | [CONFIRM original deployment/repository contribution and a concrete owned feature.] | Add deployment or commit/file evidence. |
| [EVERY OTHER TEAMMATE] | [ADD ONE VERIFIABLE FEATURE EACH.] | [ADD COMMIT/FILE EVIDENCE.] |

We will keep the submitted repository, live app, and demo links reachable through the end of finals week.

Sincerely,

**[TEAM NAME / MEMBERS]**

## Appendix: actual PORTS instructions used

# Community Notes Review - PORTS

## Purpose

Help a Community Notes product manager compare observed coverage, topic rating opinions, and first-status outcomes without confusing their populations or denominators. Find a verifiable usability, reliability, or correctness problem relevant to the Phase 3 feedback.

## Outputs

Produce a review with the exact date/feed/topic selection, observed and independently expected results, evidence locations, a proposed repair, and verification status. Record one suggestion the team accepts and one it changes or rejects. Mark missing evidence and live-browser checks as pending rather than passed.

## Rules

- Inspect the deployed app when browser access is available. A simulated document check establishes code behavior, not visual quality, availability, or anonymous access.
- Recalculate numerators and denominators from the supplied display bundle. If the original handoff is available, also reconcile with its source tables. Without that handoff, do not claim independent source-data validation.
- Keep posts within feeds, individual Notes, and individual ratings separate. Feeds overlap. Topic comparisons cover a subset of supplied Notes. Rating opinions and first Helpful/Not Helpful system status are different outcomes.
- A seven-day outcome needs full follow-up; status outcomes also need usable history. Medians include completed Notes only. Missing outcomes must not silently become zero.
- Findings must follow date/topic selections. Check invalid, empty, single-topic, and multi-topic selections, resets, and the 53.3% / 985,734 defaults.
- Preserve the team's chosen labeled pie and stable topic colors. Do not add another plot merely to increase the count. Suggest changes supported by the feedback or a demonstrated defect.
- Do not invent feedback, teammate contributions, classifier accuracy, video review, or passed checks. Document current work as current work, not as a skill used in earlier sessions.

## Tools

Use Git for read-only history and diffs; Python or Node.js for independent arithmetic and regression checks; and available browser tools for live acceptance. Run `node scripts/verify_final_dashboard.mjs` from the repository root. Report tool limitations. This skill grants no permission to submit to Brightspace, send messages, or change sharing permissions.

## Sources

- `dashboard-prototype.html`, `dashboard_browser_data.js`, and root `main.py` are the deployed dashboard sources.
- Original analysis handoff, when provided: `data/dashboard_handoff/final-analysis/outputs/`.
- Phase 3 feedback provided by the team, recorded in `submission/phase5/feedback-action-list.md`. Peyton confirmed that the pasted instructor email is the complete feedback set to use; do not invent additional peer comments.
- Phase 5 assignment instructions supplied by the team; requirements are summarized in `submission/phase5/readiness.md`.

Read the current app and relevant evidence first, run the checks, and then record findings. Keep source-data validation, simulated interface checks, and live acceptance distinct.
