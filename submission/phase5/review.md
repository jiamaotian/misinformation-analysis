# Review using the newly added PORTS skill

## Actual use

The skill at `.agents/skills/community-notes-review/SKILL.md` was written and read during preparation of the final submission. It was then used to review the current dashboard, calculate expectations independently from its display bundle, create/run a reusable verifier, and audit documentation against the deployed entry point. It was not present during the earlier dashboard edits and is not being represented as having directed them retroactively.

## Finding accepted and repaired

**Observed:** Root `main.py` embeds the final HTML and browser data bundle. The root README still described the earlier app: 7/14/28-day windows, 15,430 Notes, a different cutoff, Parquet runtime inputs, and controls that no longer exist in the final app. A grader following it could reasonably think the live app was incorrect or fail to reproduce it.

**Expected:** Documentation should describe the actual root entry point, runtime assets, five analytical questions, seven-day outcomes, final counts, and known limitations.

**Accepted suggestion:** Replace the root README with current instructions and preserve the old description as explicitly historical documentation. The repair is in `README.md`; prior text remains in `docs/legacy-dashboard-readme.md`.

## Advice changed by the user

During the earlier dashboard revision, the agent recommended replacing the topic pie with sorted bars for easier comparison. Peyton instead requested the topic pie with direct percentages, then more distinct colors. The final implementation preserves that decision: percentages on slices or nearby callouts, a count/percentage legend, an orange Technology topic, and readable text contrast. Commits `7c1db8b` and `b2b9b4f` show these changes. The new PORTS review preserved this user preference and checked single-topic/multi-topic behavior rather than replacing it again. This chart-design decision predates the skill's creation.

## Verification completed

The dependency-free `scripts/verify_final_dashboard.mjs` exports `verify()` and can be run with Node.js. It was executed through the available Node runtime because the terminal did not expose a `node` executable. All seven groups in `verification.json` passed:

1. Scope totals agree with the final bundle baselines.
2. Every daily group reconciles; rating categories sum to valid ratings; completion counts agree with stored waiting-time values.
3. Defaults independently aggregate to 3,398 / 6,372 = 53.3%, and the Notes/rating/status denominators agree with the recorded baseline.
4. Both tabs and their default cards match independently calculated values in a simulated document.
5. All four feeds, a changed Request range, invalid Request dates, and reset behave as expected.
6. All nine single-topic views, a two-topic view, and changed Note dates recalculate the summaries.
7. Empty/invalid Note selections remove stale findings, and reset restores defaults.

Two negative controls changed only temporary copies. An intentionally false displayed coverage and an inconsistent Helpful-rating total were both detected. These demonstrate that the checks fail for wrong results; they are not claims that those specific corruptions were production bugs.

The previously deployed missing-asset defect is visible in history: `10d28ea` added `dashboard-prototype.html` and `dashboard_browser_data.js` beside root `main.py`. That repair predates this skill; the new verifier exercises the supplied final assets.

## Limits and outstanding checks

- No original row-level handoff was available in this workspace. The verifier checks independent arithmetic against the display data; it does not independently establish raw-source correctness or classifier accuracy.
- Simulated-document tests do not prove layout, keyboard accessibility, live availability, signed-out access, or which revision Streamlit currently serves.
- The prior browser connection was unavailable. A human must complete and record the live acceptance table before final sign-off.
- The final demo video and full team-contribution roster have not been confirmed.

## Team sign-off needed

Confirm the analysis method/source validation, review the README repair, finish live acceptance, fill contributions, and insert the final video link before exporting and uploading `response-letter.pdf`.
