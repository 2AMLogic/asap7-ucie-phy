# Work Plan

The Guide generates this backlog snapshot from GitHub labels. See the [roadmap](ROADMAP.md) for project priorities.
Edit only outside the markers.

<!-- guide:plan-body:start -->
_Generated: 2026-12-07T21:40:58Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#274**: T1 item 7 (digital): re-take the SDF-annotated run on the current routed slice, then bump the klt pin to the first release carrying klayout-tools#6075

## Important

`loom:important`; taken before unlabelled work.

- **#19**: T1 item 3 (DRC clean): klt drc report on the assembled lane-column GDS with ASAP7 deck coverage gaps disclosed *(held)*
- **#20**: T1 item 4 (LVS clean): klt lvs match for the drawn TX/RX cells and the routed datapath against item-1 netlists *(held)*
- **#72**: T1 item 5 (corner verification, digital): close CDC FIFO setup timing per the decision 0007 ruling and re-run klt sta at tt/ss/ff
- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7
- **#394**: layout: on klt >= 0.10.0, enclose every drawn V1 in M1 (gen_cells_gds.py) and re-route the slice through the r8 chain - the two in-repo halves left before the item-3 clean run (#19) *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#72**: T1 item 5 (corner verification, digital): close CDC FIFO setup timing per the decision 0007 ruling and re-run klt sta at tt/ss/ff
- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7
- **#401**: Retire the WORK_PLAN _Generated: stamp guard (3 files, 565 lines): the installed Guide writes and strips the stamp itself

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#405**: feat(rtl): add rx_cdc_empty_flag behind FLAGMOD, record r10 STA

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

_None._

## Proposed

Issues carrying `loom:curated`.

- **#3**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#20**: T1 item 4 (LVS clean): klt lvs match for the drawn TX/RX cells and the routed datapath against item-1 netlists *(curated)* *(held)*
- **#72**: T1 item 5 (corner verification, digital): close CDC FIFO setup timing per the decision 0007 ruling and re-run klt sta at tt/ss/ff *(curated)*
- **#274**: T1 item 7 (digital): re-take the SDF-annotated run on the current routed slice, then bump the klt pin to the first release carrying klayout-tools#6075 *(curated)*
- **#306**: Operator ratification of proposed decision 0013 (analog spec rows) and the contingent analog evidence for T1 items 5, 6, 7 *(curated)*
- **#394**: layout: on klt >= 0.10.0, enclose every drawn V1 in M1 (gen_cells_gds.py) and re-route the slice through the r8 chain - the two in-repo halves left before the item-3 clean run (#19) *(curated)* *(held)*
- **#401**: Retire the WORK_PLAN _Generated: stamp guard (3 files, 565 lines): the installed Guide writes and strips the stamp itself *(curated)*
- **#403**: Record gate fails on any deletion-only commit range: --diff-filter=ACMR excludes D, so the empty-range guard fires *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#134**: Consolidate the two cocotb runners in verification/ (run.sh + runner.py duplicate functional_verification.sh) *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 5 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 2 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 0 |
| Curated | 8 |
| Architect / Hermit proposals | 1 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
