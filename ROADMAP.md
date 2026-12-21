# Roadmap

A UCIe-class die-to-die PHY lane column at micro-bump pitch on ASAP7, a predictive PDK: layout, DRC,
LVS and timing evidence only, never fabricated. The deliverable is the T1 (sim-validated) grade from
`klt signoff` on the mixed-signal block, with every one of the 22 graded rows either met by a recorded
tool run or disclosed as a declared gap (tracker #3), at the ratified target of 16 lanes and 16 GT/s
equivalent ([`spec/ucie-phy.md`](spec/ucie-phy.md)). Along the way, each place klayout-tools falls
short is filed against the tool (README, "Built agent-native").

Status as of 2026-12-21, `main` @ `2a1c914`. Every figure below is a tool result against a predictive
model. `WORK_PLAN.md` is the generated label view of the tracker; this file says what comes next. The
evidence of record is `manifests/asap7-ucie-phy.signoff.json` and the records it cites.

## Where it stands

The verdict of record is `manifests/asap7-ucie-phy.signoff.json` (`klt signoff`, klayout-tools 0.10.0,
the pin in `.github/klt-version`): **14 of 22 T1 rows met, 1 not applicable, tier `null`**. The block is
mixed-signal, so each of the 11 T1 items is graded twice (analog = the four drawn TX/RX cells,
digital = `slice` and its submodules). Tracker: #3.

| T1 item | Analog | Digital | Evidence or owner |
|---|---|---|---|
| 1 Design sources | met | met | `evidence/item1.r20.json` |
| 2 Layout | met | met | `evidence/item2.r16.json` |
| 3 DRC clean | unmet | unmet | #19; `verification/drc/README.md` |
| 4 LVS clean | met | met | `evidence/item4-lvs/tx_cell.r5.report.json`, `slice_routed.r23.report.json` |
| 5 Corner verification | unmet | unmet (`check_failed`) | #306 (analog); `sta/README.md` (digital, no open issue) |
| 6 Monte Carlo | unmet | not applicable | #306; decisions 0006, 0008, 0013 |
| 7 Post-layout verification | unmet | unmet | #306 (analog); #417 (digital) |
| 8 Characterization report | met | met | `manifests/evidence/item8.json` |
| 9 Testbenches shipped | met | met | `manifests/evidence/item9.r2.json` |
| 10 Repo hygiene | met | met | `manifests/t1-item10.envelope.json` |
| 11 Power delivery | met | met | `verification/erc/*.r3.report.json` |

Since the last revision of this file (2026-11-13, 11 of 22), digital LVS (#20), the characterization
report (#24) and structural power delivery on both partitions (#27) were met. What the seven unmet
rows rest on today:

- **DRC (item 3).** The four drawn cells are `clean` at r16 (klt 0.10.0, the full 272-category
  packaged deck, nothing waived or filtered). The column is `violations`: 6,496 across 4 rules
  (`V1.M1.EN.1` 4,256, `M1.S.4` 1,680, `M1.S.3` 544, `M1.S.2` 16), each exactly 16 times the routed
  slice's count, so all of it is router output on the slice
  ([`verification/drc/README.md`](verification/drc/README.md), r16). `PAD` (96/0) is unchecked by the
  deck. No DRC record is cited by the manifest, so both partitions grade `no_evidence`.
- **Timing (item 5, digital).** Pre-route `klt sta` at the 0.25 ns target clock, RVT TT/SS/FF: tt
  +0.041, ss -0.077, ff +0.091 ns (r12, the adopted record; 157 setup violations at ss). Two further
  RTL levers were measured and not adopted (r10, r11: ss -0.069 ns). Post-route STA on the routed
  slice has 0 setup and 0 hold violations at all three corners (routed r5), but at the 0.5 ns
  place-and-route constraint, not the 0.25 ns target, and without clock uncertainty
  (klayout-tools#4240), so the rate row stays open ([`sta/README.md`](sta/README.md)). #72 closed on
  2026-12-10 with the row still unmet; no open issue owns it.
- **Analog rows (items 5, 6, 7 analog).** All four drawn cells have logic-level BSIM-CMG runs at
  TT/SS/FF (decision 0010; `sim/*.batch.report.json`), which carry no delay or rate claim. The rows a
  corner matrix would be graded against are decision 0013 (a1-a10), still `proposed` on `main`. The
  operator ruled on 2026-12-06 to ratify it (#306, option a); the ratification PR #404 is open,
  conflicting with `main`, and its EE-key review requested changes on the statistical row a6.
- **Post-layout (item 7, digital).** The 16-lane loopback reaches Icarus with the 1 ns routed SDF
  through the per-instance timing wrappers of #417, and all 13,675 non-zero cell delays reach the
  simulator ([`verification/README.md`](verification/README.md)). Four zero-delay interconnects on
  one internal bus bit still fail to bind and the three loopback scenarios fail; klt 0.10.0 records
  the refusal in `verification/functional-verification-sdf.report.json`.

## Now

Nothing in the tracker carries the ready label today: every open work issue is held on a tool release
or an operator decision (see "Blocked and waiting"). The startable work is therefore small and local.

1. **Land the decision 0013 ratification (#404, part of #306).** The PR predates the klt 0.10.0 pin
   and conflicts with `main`. Done when it is rebased onto the current verdict (14 met), the item-10
   envelope is re-attested, and the a6 review finding is either answered by an operator ruling or a6 is
   handled as that ruling directs. The a6 part waits on the operator (open question 2).
2. **Keep README status in line with the verdict.** The "Reproduce" comment on the SDF harness still
   says the run omits 8,045 non-zero conditional delays, which the wrappers of #417 resolved
   ([`verification/README.md`](verification/README.md)). README is an inventoried file: re-attest the
   item-10 envelope in the same commit (`CLAUDE.md`). No issue yet.

## Next

Unblocked by a named item above or by a tool release.

- **SDF-annotated functional evidence (#417).** The interconnect lookup fix merged upstream
  ([issue](https://github.com/2AMLogic/klayout-tools/issues/9888),
  [fix](https://github.com/2AMLogic/klayout-tools/pull/9890)); this repository waits for a published
  klt wheel containing it. Then bump `.github/klt-version`, re-run the harness, and repeat the
  [per-class accounting](verification/README.md) before citing `7.digital`: a nominal pass that still
  omits non-zero delays is not citable evidence. Record whether the three loopback failures and the
  Icarus `ifnone` warnings on the sequential models persist at the fixed pin before attributing them.
- **Analog evidence campaigns (#306), after #404 merges.** Item 5 analog: cite the a1-a5 and a7-a10
  runs at the ratified tuples and measure the fallback-rate clock rows. Item 7 analog: the four-cell
  `klt pex` campaign at the same tuples. Item 6 analog: the a6 Monte Carlo campaign, which also waits
  on the a6 ruling and on a klt pin that runs an ASAP7 mismatch campaign.
- **Claim DRC (#19).** Needs a routing fix for the remaining `V1.M1.EN.1` enclosure and `M1.S.*`
  spacing violations, then a regenerated column. Done when `klt drc` at the pin reports
  `status: clean` on the committed `layout/lane_column.gds` and the report is cited with its
  `coverage` fields quoted, not hidden behind "clean". If a re-run is still not clean, record the
  failing report and file the remaining gap rather than claiming clean (#19).

## Later

Direction, each with the question to answer first.

- **Timing closure at 16 GT/s (spec section 7; item 5 digital).** The routed slice now has
  post-route SPEF and SDF, and is clean at 0.5 ns. Can it close at the 0.25 ns target clock with
  clock uncertainty applied, and is post-route STA the record `5.digital` should cite? See open
  question 1.
- **The a3 design finding.** The TX mux-to-pad delay missed the 16 GT/s target at SS in the first
  measurement (34.69 ps against 31.25 ps); #297 closed with an r2 report under the target. It stays a
  design finding, not a waiver (#306); re-check it when the item 5 analog matrix is cited.
- **The bump interface.** The packaged deck does not check `PAD` (96/0); the pad-centre checker covers
  placement only. What, beyond centres, can be checked at the bump layer with the tools as they are?
  `CLAUDE.md` names this as the point of the block and where to expect and file friction.

## Blocked and waiting

- **#417 (item 7 digital): a klt release.** Held until a published wheel contains
  klayout-tools PR #9890. As of the 2026-12-18 recheck on the issue, none resolves.
- **#19 (item 3): a routing fix with no owner.** The issue records that its upstream blockers are
  closed (klayout-tools#9122 closed by documentation) and that no open repair tracker exists for the
  V1 landing-pad and M1 tip-spacing residue. Open question 3.
- **#306 / #404 (items 5, 6, 7 analog): review on the ratification head.** The EE-key review
  requested changes on a6; changing a ratified row's definition is not an agent decision.
- **#134 (two cocotb runners): an operator decision.** The operator chose to keep both runners and
  fix the pin drift; a narrower follow-up question about refreshing item 9 evidence awaits
  confirmation in an attended session.
- **Item 5 digital: no open issue.** See open question 1.

## Not planned

- Fabrication, measurement, or any silicon rung: ASAP7 is predictive.
- UCIe compliance or interoperability claims, the protocol and adapter layers, the clock source, the
  package, and analog link margin of a real channel (README, Scope).
- Relaxing the ratified spec, or waiving or filtering deck rules, to make a row pass (`CLAUDE.md`;
  #19's ruling: fix the design, not the spec).
- Any T2 or higher evidence (tracker #3, Out of Scope).
- Letting the 32 GT/s stretch drive architecture before the 16 GT/s target closes (`CLAUDE.md`).

## Open direction questions

1. `5.digital` is `unmet` (`check_failed`; pre-route ss -0.077 ns at r12) and #72 closed with two
   levers measured and not adopted. Which comes next: a further pre-route restructure, closing the
   row on post-route STA at the 0.25 ns target clock, or a spec change by decision record? Should a
   new issue own it?
2. The EE-key review of #404 requested changes on row a6 (its limit against the record's own
   mismatch model, and ratification without Monte Carlo evidence). Does the 2026-12-06 ruling stand
   for a6 as proposed, is a6 amended, or is a6 held out of the status flip?
3. #19's remaining 6,496 column violations are router output (`V1.M1.EN.1`, `M1.S.*`) and no open
   tracker owns the repair. Is the next step a new klayout-tools issue for the router, an in-repo
   routing or post-processing change, or something else?
4. The four drawn cells are DRC `clean` at r16, yet `3.analog` grades `no_evidence` because no DRC
   record is cited. Should the cell-level clean reports be cited for `3.analog` now, or does item 3
   wait for a clean assembled column on both partitions?
