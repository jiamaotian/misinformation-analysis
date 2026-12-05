# Phase 5 submission readiness

## Submission contract

The assignment requires **one response-letter.pdf**, uploaded by **one team member** to Brightspace Hand In Work. It contains:

1. A repository link the instructor can open.
2. A deployed app link that opens without signing in.
3. A viewable **5-8 minute** video of the **live app** supporting a real user decision.
4. Responses to every feedback item in order, with changes and verification locations or evidence-backed reasons for unimplemented required items.
5. The review skill/agent name and GitHub location; the actual instructions with Purpose, Outputs, Rules, Tools, and Sources identifiable; how it was used; advice accepted and changed/rejected; and the resulting improvement.
6. One verifiable contribution for **every teammate**.

Keep the repository, app, and video links reachable through finals week. The PDF lists **December 4, 2026 at 11 p.m. Pacific**; the current session date is December 5. The team must confirm any extension or late-submission arrangements. Do not infer an extension.

## Eight grading criteria

| Criterion | Existing evidence | Remaining work |
| --- | --- | --- |
| Decision value | Product manager use case; observed coverage gaps; topic rating/status comparisons; draft decision-focused demo. | Show a defensible investigation choice and explain the benefit over manually reviewing raw tables. Avoid claims about which intervention will work. |
| Usability | Plain-language scope, labels, direct percentages, topic colors, resets. | First-time-user and narrow-screen review of the live app. |
| Reliability | Simulated handlers for both tabs, all feeds, date/topic selections, invalid/empty cases, and resets. | Signed-out live test; confirm deployed revision and check continued availability. |
| Result correctness | Independent bundle arithmetic; recorded 53.3% and 985,734 baselines; per-group reconciliations. | Original-handoff reconciliation evidence from the analysis owner. Do not equate bundle checks with independent source-data validation. |
| Tests and hardening | Reusable regression script; seven passing groups; two intentionally corrupted fixtures caught. | Put the script/evidence on the submitted GitHub branch and retain results. Confirm critical paths in the live browser. |
| Refinement | Email action list, revised app, PORTS skill, review record. | Team reviews the response wording and merges the submission documentation. |
| Presentation | Seven-minute demo outline prepared. | Record final live app, confirm duration and link permissions, and insert the URL. Earlier README video was not verified as current. |
| Individual contribution | Peyton's dashboard work is supported by commits; analysis/deployment roles are known in outline. | Team confirms full roster, full names, one concrete feature each, and commit/file evidence. Do not omit members or guess contributions. |

## Live acceptance record - fill only after testing

| Test | Expected | Result / evidence |
| --- | --- | --- |
| Signed-out app URL | Loads without a login prompt or error. | Pending |
| Requests default | Standard; Sep 7-30, 2026; 53.3%; 6,372 eligible; 2,974 no new Note; 3,004 incomplete follow-up. | Pending |
| All feeds and week selection | Cards/charts/table update; compare-feed populations are not added together. | Pending |
| Notes default | 985,734 selected Notes; 846,885 with usable ratings; 16.9% seven-day status. | Pending |
| Topic and date filters | Findings, pie, rating shares, and summaries reflect the selection; pie labels remain readable. | Pending |
| Invalid/empty selections | Helpful messages, no crash, no stale findings. | Pending |
| Resets | Restore the corresponding tab's defaults; other tab remains independent. | Pending |
| Scope panel | Plain-language explanations; no raw code or JSON. | Pending |
| Narrow browser and scrolling | No clipped content or overlapping labels; all controls/results reachable. | Pending |
| Final links | Repo and video open with intended viewer permissions; video runs 5-8 minutes and shows this app version. | Pending |

## Working files

- `response-letter-draft.md`: draft responses and complete PORTS instructions, with unresolved team details clearly marked.
- `feedback-action-list.md`: requirement-to-change mapping and ownership.
- `demo-script.md`: 7-minute decision-focused recording outline.
- `review.md`: what the newly documented skill actually did and what it did not establish.
- `verification.json`: recorded seven-group verification and two negative controls, tied to input hashes.
- `../../scripts/verify_final_dashboard.mjs`: rerunnable development checks.

No Brightspace upload, email, or team message has been sent by this workflow.
