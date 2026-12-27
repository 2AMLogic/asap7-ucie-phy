# Roadmap

A UCIe-class die-to-die PHY lane column at micro-bump pitch on ASAP7, a predictive PDK: layout, DRC,
LVS and timing evidence only, never fabricated. The ratified target is 16 lanes at 16 GT/s equivalent
per lane ([`spec/ucie-phy.md`](spec/ucie-phy.md)). Tracker #3 stays open until `klt signoff` awards
T1 (sim-validated) to the mixed-signal block. Each of the 22 rows needs recorded evidence for `met`
or an accepted `not_applicable` disposition, as on `6.digital`. Declared gaps document outstanding
work. The gaps on `5.analog` and `6.analog` both grade `unmet / no_evidence`. Tool limitations are
filed against klayout-tools (README, "Built agent-native").

Status as of 2026-12-27, `main` @ `a859adc` with the klt 0.10.12 pin bump of #417 and its regeneration
follow-up #467. Every figure below
is a tool result against a predictive model. `WORK_PLAN.md` is the generated label view of the tracker; this file says what comes next. The
evidence of record is `manifests/asap7-ucie-phy.signoff.json` and the records it cites.

## Where it stands

The verdict of record is `manifests/asap7-ucie-phy.signoff.json` (`klt signoff`, klayout-tools 0.10.12,
the pin in `.github/klt-version`): **15 of 22 T1 rows met, 1 not applicable, tier `null`**. The block is
mixed-signal, so each of the 11 T1 items is graded twice (analog = the four drawn TX/RX cells,
digital = `slice` and its submodules). Tracker: #3.

| T1 item | Analog | Digital | Evidence or owner |
|---|---|---|---|
| 1 Design sources | met | met | `evidence/item1.r20.json` |
| 2 Layout | met | met | `evidence/item2.r17.json` |
| 3 DRC clean | unmet | unmet | #19; `verification/drc/README.md` |
| 4 LVS clean | met | met | `evidence/item4-lvs/tx_cell.r5.report.json`, `slice_routed.r23.report.json` |
| 5 Corner verification | unmet | unmet (`check_failed`) | #306 (analog); `sta/README.md`, proposal #436 (digital) |
| 6 Monte Carlo | unmet | not applicable | #306; decisions 0006, 0008, 0013 |
| 7 Post-layout verification | unmet | met | #306 (analog); `verification/functional-verification-sdf.report.json` (digital) |
| 8 Characterization report | met | met | `manifests/evidence/item8.json` |
| 9 Testbenches shipped | met | met | `manifests/evidence/item9.r2.json` |
| 10 Repo hygiene | met | met | `manifests/t1-item10.envelope.json` |
| 11 Power delivery | met | met | `verification/erc/*.r3.report.json` |

The 2026-11-13 verdict at `f861ca2` had 9 of 22 rows met. By the 2026-12-08 pin update
(`bf2b65f`), characterization on both partitions (#24) brought the count to 11. Digital LVS (#20)
and structural power delivery on both partitions (#27) brought it to 14; the klt 0.10.12 pin and
the passing SDF-annotated loopback (#417) brought it to 15. Six rows remain unmet.

- **DRC (item 3).** The four drawn cells are `clean` at r16 (klt 0.10.0, the full 272-category
  packaged deck, nothing waived or filtered). The column is `violations`: 6,496 across 4 rules
  (`V1.M1.EN.1` 4,256, `M1.S.4` 1,680, `M1.S.3` 544, `M1.S.2` 16), each exactly 16 times the routed
  slice's count, so all of it is router output on the slice
  ([`verification/drc/README.md`](verification/drc/README.md), r16). `PAD` (96/0) is unchecked by the
  deck. No DRC record is cited by the manifest, so both partitions grade `no_evidence`.
- **Timing (item 5, digital).** The verdict grades `5.digital` as `unmet / check_failed` and names
  [pre-route r5](sta/slice.sta.r5.report.json) in `detail.failed_citations`. The current engineering
  run, [pre-route r12](sta/slice.sta.r12.report.json), gives setup slack of +0.041 ns at TT,
  −0.077 ns at SS (157 violations) and +0.091 ns at FF at the 0.25 ns target clock. Issue #72 closed
  after two RTL trials (r10 and r11, both −0.069 ns at SS). Routed r6 had zero setup and hold
  violations at all three corners at 0.5 ns (r5's figures, re-taken at the pin by #467), with clock uncertainty
  omitted (klayout-tools#4240). The 16 GT/s rate claim requires post-route setup and hold closure at 0.25 ns
  across TT/SS/FF with the specified clock uncertainty (spec §§2, 5–7). [Routed r6 report](sta/slice.sta.routed.r6.report.json)
- **Analog rows (items 5, 6, 7 analog).** All four drawn cells have logic-level BSIM-CMG runs at
  TT/SS/FF (decision 0010; `sim/*.batch.report.json`), which carry no delay or rate claim. The rows a
  corner matrix would be graded against are decision 0013 (a1-a10), still `proposed` on `main`. The
  operator ruled on 2026-12-06 to ratify it (#306, option a); the ratification PR #404 is open,
  conflicting with `main`, and awaits the approvals described below.
- **Post-layout (item 7, digital).** Met at klt 0.10.12: the 16-lane loopback on the routed netlist
  with the 1 ns routed SDF passes all three scenarios, and all 13,675 non-zero cell delays reach the
  simulator ([`verification/README.md`](verification/README.md),
  [`verification/functional-verification-sdf.report.json`](verification/functional-verification-sdf.report.json)).
  Two faults had kept it failing: klt 0.10.0's internal-bus interconnect lookup (fixed upstream,
  klayout-tools#9890) and a bench that drove inputs on the capture edge, which the clock tree's
  insertion delay turned into a one-cycle-early capture (`verification/test_slice.py` now drives on
  the falling edge). Item 7 analog is unchanged (#306).
- **Routed artifacts at the pin (#467, done).** The routed SDF, SPEF and P&R report are regenerated at
  klt 0.10.12 and `layout/pnr/regen.py --check` exits 0; the routed DEF, netlist and GDS are byte-identical to
  the 0.10.0 stream's. The SDF change is the propagated clock (klayout-tools#10681), measured with one
  engine and one DEF, SPEF and Liberty per corner ([`sta/README.md`](sta/README.md),
  [`evidence/sdf-clock-mode.r1.json`](evidence/sdf-clock-mode.r1.json)): 163 `CLK -> QN` arcs of the
  `clk`-domain flops move by 8.5 to 9.1 ps at typ and their timing checks by up to 13.2 ps; the standalone
  `klt sta` records (ideal clocks) are unchanged, so routed STA r6 and the target-clock record r2 equal their
  predecessors at every digit. The item 7 loopback is re-taken on the new SDF and passes with every non-zero
  cell delay reaching the simulator; the verdict stays 15 of 22.

## Now

Nothing in the tracker carries the ready label today. The SDF-annotated functional evidence
(#417) landed at klt 0.10.12, and #467 regenerated the routed SDF, SPEF and P&R report at the pin and
re-took the records that bind them. Proposals filed on 2026-12-21 are named below where they apply:
#435 (DRC), #436 (timing), #437 (README) and #438 (a record-gate cleanup timed to land with or
after this pin bump). They await promotion and are not approved work. Everything else is held on an
operator decision or a missing repair (see "Blocked and waiting").

1. **Land the decision 0013 ratification (#404, part of #306).** On `9ab8d4e`, the EE key
   requested changes and the market key recorded `adequate-for-catalog`. Rebase onto the current
   verdict (15 met), implement the operator’s disposition of a6 (open question 2), resolve the
   applicable EE findings, and re-attest the item-10 envelope. The EE review calls for rechecking
   the a6 mismatch request and the grader’s handling of `6.digital` at klt 0.10.0, and for
   accounting for skew and duty error in the clock budgets. Before landing, obtain EE-key approval
   and, where required, market-key approval on the resulting head, as the December 6 ruling requires.
   [Operator ruling](https://github.com/2AMLogic/asap7-ucie-phy/issues/306#issuecomment-7473365183)
   · [EE review](https://github.com/2AMLogic/asap7-ucie-phy/pull/404#issuecomment-7491320967)
   · [Market review](https://github.com/2AMLogic/asap7-ucie-phy/pull/404#issuecomment-7491321822)
2. **Keep README status in line with the verdict (proposal #437).** The #417 pin bump rewrote
   the "Reproduce" comment on the SDF harness and the status paragraph's item 7 sentence
   ([`verification/README.md`](verification/README.md)). Proposal #437 also covers the status
   paragraph's and the maturity ladder's account of post-route STA; it awaits promotion. README is
   an inventoried file: re-attest the item-10 envelope in the same commit (`CLAUDE.md`).
   [Proposal #437](https://github.com/2AMLogic/asap7-ucie-phy/issues/437)

## Next

Unblocked by a named item above or by a tool release.

- **Propagated-clock timing at the target clock.** `klt sta` declares ideal clocks in both committed
  post-route records, as it did at 0.10.0, while the P&R report's in-flow sessions and the routed SDF now
  time propagated clocks (#467). At 0.5 ns the two modes differ by at most 5.2 ps of setup slack with no
  violation ([`sta/README.md`](sta/README.md)); a propagated-clock timing of the 0.25 ns target record is
  not measured. Decide whether the target-clock record should carry it before the 0.25 ns measurement is
  cited for anything.
- **Analog evidence campaigns (#306), after #404 merges.** Item 5 analog: cite the a1-a5 and a7-a10
  runs at the ratified tuples and measure the fallback-rate clock rows. Item 7 analog: the four-cell
  `klt pex` campaign at the same tuples. The a6 Monte Carlo campaign for item 6 analog depends on
  the a6 ruling and tool support for the assumed mismatch model. The recorded ASAP7 mismatch
  refusal is from klt 0.9.2. The 0.10.0 recheck belongs to #404. [Probe record](sim/README.md)
- **Claim DRC (#19).** Needs a routing fix for the remaining `V1.M1.EN.1` enclosure and `M1.S.*`
  spacing violations, then a regenerated column. Proposal #435 (awaiting promotion) would first
  measure the released V1 landing repair
  ([klayout-tools#9345](https://github.com/2AMLogic/klayout-tools/pull/9345), in the 0.10.9 wheel)
  on the routed slice in a scratch run. The remaining repair depends on that measurement, and
  adopting a changed layout is a follow-up to it. #19 keeps the final column evidence: done when
  `klt drc` at the pin reports `status: clean` on the final committed `layout/lane_column.gds`,
  both `3.analog` and `3.digital` cite that report, and the DRC README quotes its coverage fields.
  The clean r16 cell reports help localize the violations. Accepting cell-only evidence for
  `3.analog` would change the scope of #19. If the rerun still finds violations, record the failing
  report and file the remaining gap.
  [Issue #19](https://github.com/2AMLogic/asap7-ucie-phy/issues/19)
  · [Proposal #435](https://github.com/2AMLogic/asap7-ucie-phy/issues/435)

## Later

Direction, each with the question to answer first.

- **Timing closure at 16 GT/s (spec sections 2 and 7, item 5 digital).** The routed slice has
  post-route SPEF and SDF. Proposal #436 (awaiting promotion) would run routed STA at the 0.25 ns
  target clock across both clock domains, with the specified uncertainty, to identify the limiting
  paths. Further RTL work can be decided from its results, and closure is verified against the rate
  criterion above. Open question 1 concerns who owns closure after that measurement.
  [Proposal #436](https://github.com/2AMLogic/asap7-ucie-phy/issues/436)
- **The a3 design finding.** The TX mux-to-pad delay missed the 16 GT/s target at SS in the first
  measurement (34.69 ps against 31.25 ps); #297 closed with an r2 report under the target. It stays a
  design finding, not a waiver (#306); re-check it when the item 5 analog matrix is cited.
- **The bump interface.** The packaged deck does not check `PAD` (96/0); the pad-centre checker covers
  placement only. What, beyond centres, can be checked at the bump layer with the tools as they are?
  `CLAUDE.md` names this as the point of the block and where to expect and file friction.

## Blocked and waiting

- **#19 (item 3): a routing repair that depends on a measurement.** The issue records that its
  upstream blockers are closed (klayout-tools#9122 closed by documentation) and that, on
  2026-12-13, no open repair tracker existed for the V1 landing-pad and M1 tip-spacing residue.
  Proposal #435 would measure the released V1 landing repair on the routed slice. No tracker owns
  the repair of whatever residue that leaves. Open question 3.
- **#306 / #404 (items 5, 6, 7 analog): review on the ratification head.** The operator owns
  the disposition of a6. The review and approval steps for #404 are listed under “Now.”
- **#134 (two cocotb runners): an operator decision.** The operator chose to keep both runners and
  fix the pin drift; a narrower follow-up question about refreshing item 9 evidence awaits
  confirmation in an attended session.
- **Item 5 digital: proposal #436, awaiting promotion.** It covers the 0.25 ns routed measurement,
  not closure. See open question 1.

## Not planned

- Fabrication, measurement, or any silicon rung: ASAP7 is predictive.
- UCIe compliance or interoperability claims, the protocol and adapter layers, the clock source, the
  package, and analog link margin of a real channel (README, Scope).
- Relaxing the ratified spec, or waiving or filtering deck rules, to make a row pass (`CLAUDE.md`;
  #19's ruling: fix the design, not the spec).
- Any T2 or higher evidence (tracker #3, Out of Scope).
- Letting the 32 GT/s stretch drive architecture before the 16 GT/s target closes (`CLAUDE.md`).

## Open direction questions

1. Pre-route r12 still misses setup at SS by 0.077 ns and #72 is closed. Proposal #436 would
   measure routed timing at 0.25 ns across both clock domains, and further RTL work can be decided
   from its results. Which issue should own timing closure for `5.digital` after that measurement:
   #436 itself, or a new one opened from its results?
2. The EE-key review of #404 requested changes on row a6 (its limit against the record's own
   mismatch model, and ratification without Monte Carlo evidence). Does the 2026-12-06 ruling stand
   for a6 as proposed, is a6 amended, or is a6 held out of the status flip?
3. #19's remaining 6,496 column violations are router output (`V1.M1.EN.1`, `M1.S.*`). Proposal
   #435 would measure the released V1 landing repair on the routed slice, and #19 keeps the final
   column evidence. For the residue that measurement leaves, is the repair a new klayout-tools
   issue for the router, an in-repo routing or post-processing change, or something else?
