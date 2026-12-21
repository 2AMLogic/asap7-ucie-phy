# Work Plan

The Guide generates this backlog snapshot from GitHub labels. See the [roadmap](ROADMAP.md) for project priorities.
Edit only outside the markers.

<!-- guide:plan-body:start -->
_Generated: 2026-12-21T21:15:14Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#19**: T1 item 3 (DRC clean): klt drc report on the assembled lane-column GDS with ASAP7 deck coverage gaps disclosed *(held)*
- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7
- **#417**: Deliver delay-complete T1 item 7 digital SDF evidence *(held)*
- **#435**: Measure the released V1 landing repair on the routed slice

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#435**: Measure the released V1 landing repair on the routed slice

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7
- **#436**: Measure routed timing at the 4 GHz target across both clock domains
- **#437**: Correct the README account of routed STA and SDF loopback coverage

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#439**: docs: correct README account of routed STA and SDF loopback — closes #437

## Proposed

Issues carrying `loom:curated`.

- **#3**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#19**: T1 item 3 (DRC clean): klt drc report on the assembled lane-column GDS with ASAP7 deck coverage gaps disclosed *(curated)* *(held)*
- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7 *(curated)*
- **#417**: Deliver delay-complete T1 item 7 digital SDF evidence *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#134**: Consolidate the two cocotb runners in verification/ (run.sh + runner.py duplicate functional_verification.sh) *(hermit)* *(held)*
- **#438**: Retire the decision-0012 deck exception from the record gate once the klt pin has klt drc --portable-paths *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 0 |
| Important | 4 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 1 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 1 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 1 |
| Curated | 4 |
| Architect / Hermit proposals | 2 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
