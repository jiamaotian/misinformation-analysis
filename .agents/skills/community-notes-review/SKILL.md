---
name: community-notes-review
description: Review the final Community Notes dashboard against instructor feedback, independently check displayed calculations, and document submission evidence. Use for final dashboard review, not general repository maintenance.
---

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
