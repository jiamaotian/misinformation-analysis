# X Community Notes Explorer

- **Live app:** https://misinformation-analysis-6f5zzljdq2yngdkuzbc7hv.streamlit.app/
- **Repository:** https://github.com/jiamaotian/misinformation-analysis
- **Final demo video:** pending team confirmation. The earlier walkthrough is historical and has not been verified as a demo of this version.

The dashboard helps a Community Notes product manager decide which observed coverage gaps and topic differences deserve investigation. It describes supplied X Community Notes data; it does not establish whether a post needs a Note, what caused a topic difference, or what intervention would work.

## Run and deploy

```bash
python -m pip install -r requirements.txt
python -m streamlit run main.py
```

The existing Streamlit deployment uses branch `main` and root `main.py`. It embeds the root `dashboard-prototype.html` and `dashboard_browser_data.js`. Both assets must stay beside `main.py`. The included display bundle is sufficient to launch the app; the private analysis handoff is not required at runtime.

Poying's original final dashboard and rebuild tools are on `clean-poying` under `Final Analysis/`. Rebuilding from private handoff tables is different from running the deployed app. Do not run the legacy preparation pipeline to reproduce the current bundle.

## Five analytical questions

| Question | Final chart |
| --- | --- |
| How does seven-day observed coverage change over time? | Weekly coverage, with daily detail for a selected week |
| How do topics differ in first-status completion and waiting time? | Topic scatterplot |
| How are Notes distributed across topics? | Pie with direct percentage labels and a count legend |
| Which topics receive usable ratings? | Share of Notes with at least one usable rating |
| How do rating opinions differ by topic? | Helpful / Somewhat Helpful / Not Helpful rating shares |

The daily coverage plot is a drill-down of the weekly measure, not a sixth distinct analytical metric. Findings update with topic and date selections. Topic colors are stable across filters.

## Defaults and interpretation

- Requests defaults to Standard, September 7-30, 2026: **3,398 / 6,372 = 53.3%** observed coverage. Another **3,004** posts lack full follow-up. The number with no observed new Note is **2,974**.
- Notes defaults to the full supplied topic-comparison range: **985,734** classified Notes; **846,885** with usable ratings; **145,774 / 863,998 = 16.9%** with a first system status within seven days.
- The complete supplied scope is **3,137,735** Notes. Topic comparisons cover **31.4%**; the excluded **2,152,001** include non-English/unknown-language, unclear, not-needed, too-short/blank, and unclassified text. The subset may not represent all Community Notes.
- Posts can appear in multiple feeds. Adding feed totals double-counts some posts.
- Ratings count individual contributor opinions. Notes with many ratings have more influence on rating shares. A system Helpful or Not Helpful status is a separate outcome.
- Seven-day results need full follow-up; the status rate also needs usable status history. Median waiting time describes Notes completed within seven days, not all Notes or time until public display.
- Ratings are cumulative snapshot totals. Filtering Note creation dates does not equalize the time each Note had to receive ratings.
- The coverage cutoff is September 30, 2026 at 04:01 UTC; status cutoff is 03:59 UTC. Exact Notes/Ratings snapshot completion times and final topic-map approval remain unconfirmed.

The in-app **Data Scope and Validation** section explains these limits in plain language. Requests and Notes date filters are independent and use UTC.

## Verification

Node.js is needed only for development checks, not to run the Streamlit app:

```bash
node scripts/verify_final_dashboard.mjs
```

The dependency-free verifier independently aggregates the display bundle and executes the actual dashboard scripts with a simulated document. It checks default results, all feeds, date filters, single/multiple topics, invalid/empty selections, and resets. This is not a real-browser test and does not prove anonymous access, availability, visual quality, or reconciliation with original row-level sources.

Current evidence and remaining checks are in `submission/phase5/`. The PORTS review skill is `.agents/skills/community-notes-review/SKILL.md`.

## Final submission

One teammate submits `response-letter.pdf` to Brightspace. It must contain the accessible repository, public live app, viewable 5-8 minute demo, feedback responses, the actual PORTS instructions and usage, accepted/changed agent advice, and a verifiable contribution from every teammate. Keep all three links reachable through finals week.

`submission/phase5/response-letter-draft.md` is a working draft, not a ready-to-upload PDF. Team contributions, the final video, live acceptance, and outstanding data confirmations must be completed before final sign-off.

The earlier Phase 3 documentation is preserved in `docs/legacy-dashboard-readme.md`; it does not describe the current deployment.
