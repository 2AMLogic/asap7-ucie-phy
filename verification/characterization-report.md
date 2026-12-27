# Slice characterization report (T1 item 8)

One aggregated, current record of per-spec-row performance across conditions for
the `asap7-ucie-phy` block, with the committed evidence behind every verdict.
This is the artifact T1 item 8 ("Characterization report") grades: the machine
check is `klt signoff --attest 8 --inventory manifests/attest/item8.json --check
manifests/evidence/item8.json`, whose inventory cites exactly the records this
report links.

**Every figure below is a tool result against the predictive ASAP7 model.** No
part of this block is or can be fabricated: ASAP7 is a predictive PDK, there is
no silicon, no measurement and no tape-out, and nothing here is a link-rate or
interoperability claim. "UCIe-class" names the design target, not compliance
with any specification. Failing rows are recorded as failing, not smoothed.

## Where the numbers come from

| Record | Role | Basis, stated |
|---|---|---|
| [`sta/slice.sta.r12.report.json`](../sta/slice.sta.r12.report.json) | Fmax and power per corner, hold slack, setup slack | Pre-route `klt sta` sweep, `geometry_source: "netlist_estimate"`: no placement, no routing, zero wire parasitics. Every pre-route Fmax/power figure below is a **pre-route estimate**, not a post-route number. Clock constrained at 0.25 ns (the section 2 target parallel clock). r12 is the adopted record of the re-synthesized netlist (#20 / decision 0016: the 11 klt 0.10.0 `series-order-port-swap` `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters joined `constraints.dont_use`, 38 excluded in total); r5, r7, r8, r9, r10 and r11 stay as history. |
| [`sta/slice.sta.routed.r6.report.json`](../sta/slice.sta.routed.r6.report.json) | Post-route slack per corner | `klt sta` def-mode (r6: re-taken at the klt 0.10.12 pin over the regenerated SPEF, equal to r5 at every reported digit, #467) over the routed DEF with the klt 0.10.12 post-route SPEF, corners tt/ss/ff at the P&R's 0.5 ns constraint. Setup and hold 0 violations at every corner; `annotation_complete: true` (2,714 of 2,714 design nets annotated; 0 partially unannotated driver pins and 15 floating clock-load drivers reported). The 0.5 ns constraint is **not** the section 2 clock, so this does not close the rate row. |
| [`layout/pnr/slice.pnr.report.json`](../layout/pnr/slice.pnr.report.json) | Routed-slice area, post-route tt timing | OpenROAD place-and-route of the synthesized slice at the **tt** corner only, clock constrained at **0.5 ns** (2 GHz — not the section 2 target), regenerated at the klt 0.10.12 pin (#467). Its integrated post-route STA is single-corner and times the clocks propagated (klt 0.10.11 onward, klayout-tools#10681). |
| [`layout/pad_check_record.json`](../layout/pad_check_record.json) | Pad-centre vs bump-map comparison | `layout/check_pads.py` on the committed column: drawn 96/0 pad centres vs `layout/bump_map_target.csv`, tolerance 1 nm. A layout check, never a DRC claim (decision 0002). |
| [`evidence/item1.r20.json`](../evidence/item1.r20.json) | Design sources attested (RTL, cell netlists) | `klt signoff --attest 1` envelope: presence + content hashes + freshness of every inventoried source. |
| [`evidence/item2.r17.json`](../evidence/item2.r17.json) | Committed layout streams attested | `klt signoff --attest 2` set envelope (klt 0.10.12) over the six committed streams: `layout/lane_column.gds`, `layout/slice_routed.gds` and the four drawn cells; the assembled column's data-lane count, clock-lane index, bump pitch and pad count are recorded in its inventory [`attest/item2.r17.json`](../attest/item2.r17.json). |
| [`evidence/item4-lvs/*.report.json`](../evidence/item4-lvs/) | LVS records | `klt lvs` records: drawn cells and routed slice vs reference netlists. |
| [`verification/drc/*.envelope.json`](drc/README.md) | DRC records | Latest runs (r16, 2026-12-13, issue #27, on the pinned klt 0.10.0 packaged deck, 272-id expectation satisfied on all runs): the four tapped drawn cells grade **0 violations (`status: clean`)** (`r16` envelopes); `slice_routed.r15.envelope.json` binds the unchanged committed routed slice `d6e2ca5b...` (**406** violations across 4 rules, every marker serialized); and `lane_column.r16.envelope.json` binds the committed column `51a33909...` (**6,496** violations across 4 rules, summary-only — exactly 16 x the slice, 0 from drawn cells, 0 from the M1-M7 column supply routing). The 406-per-slice remainder (`V1.M1.EN.1` 266, `M1.S.4` 105, `M1.S.3` 34, `M1.S.2` 1) is upstream (`2AMLogic/klayout-tools#9122`, closed as docs). Prior records stay linked as history. |
| [`verification/functional-verification-16.report.json`](functional-verification-16.report.json) | Functional pass at 16 lanes | Pre-route cocotb bench, cited by item 5. Linked as context; not cited as an item-8 envelope (no freshness command exists for it — filed upstream). |

Power basis, carried by every power figure from the STA record
(`corners.<i>.power_basis`): `activity: null`, `activity_source:
"engine_default"`, `parasitics: "estimate_only"` — an **engine estimate at
default activity against estimated parasitics**, not an annotated power run.
Predictive-model estimate only.

## Per-corner metrics (digital partition)

Bound mechanically in [`manifests/attest/item8.json`](../manifests/attest/item8.json)
(`metrics[corner][metric] -> {envelope, field}`); the envelope re-reads these
fields on every re-attest, so a stale record fails the check rather than a
stale number being reprinted here.

| Metric | TT | SS | FF | Bound to | Basis |
|---|---|---|---|---|---|
| Fmax (MHz) | 4774.65 | 3058.47 | 6270.45 | `sta/slice.sta.r12.report.json` → `corners.<0/1/2>.fmax_mhz` | Pre-route estimate at the 0.25 ns target clock. The 16 GT/s target at 4:1 requires a 4 GHz parallel clock. **TT and FF meet 4 GHz pre-route. SS misses it**, with 157 setup violations (setup slack +0.04056 / −0.07696 / +0.09052 ns at TT / SS / FF). #20 / decision 0016 extended `constraints.dont_use` from 27 to 38 masters (adding klt 0.10.0's 11 `series-order-port-swap` `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters; 0 instances in the netlist). |
| Power (mW) | 0.8452 | 0.6681 | 1.082 | `corners.<0/1/2>.estimated_power_mw` | Engine estimate at default activity, estimated parasitics (see basis above). No power budget row exists in the spec; this is recorded, not graded. |
| Area (um^2) | 912.241 | 912.241 | 912.241 | `layout/pnr/slice.pnr.report.json` → `core_area_um2` | The **routed slice** (synthesized datapath, tt corner run; area is corner-independent). Corner-independent, so the same field binds all three corners (914.545 -> 912.241 um^2 under the decision 0016 38-excluded re-synthesis). |

Post-route context, from two committed records (neither is part of the
per-corner bindings): the P&R record's integrated tt STA — fmax **3826.02
MHz**, power 0.6279 mW basis, at the 0.5 ns constraint, 0 setup / 0 hold
violations (`timing_status: constrained`; the klt 0.10.0 report read 3895.33 MHz / 0.645 mW with ideal clocks —
[`sta/README.md`](../sta/README.md), #467); and the post-route corner sweep,
[`sta/slice.sta.routed.r6.report.json`](../sta/slice.sta.routed.r6.report.json)
— `klt sta` def-mode over the routed DEF with the klt 0.10.12 post-route SPEF:
**setup and hold 0 violations at every corner** (worst setup slack +0.23909 /
+0.09814 / +0.30241 ns at tt/ss/ff; hold +0.05195 / +0.07528 / +0.03478 ns), at
the same 0.5 ns (2 GHz) constraint — above the 1 GHz fallback parallel clock
but below the 4 GHz the 16 GT/s target needs, with the standing
clock-uncertainty caveat (klayout-tools#4240) and `annotation_complete: true`
(2,714 of 2,714 design nets annotated; 0 partially unannotated driver pins)
recorded in the report. The routed tt fmax (3832.79 MHz in the sweep) sits next
to the in-flow P&R figure (read_db checkpoint session vs read_def session —
recorded, not claimed identical).

Area caveat: the spec's `s4-area-budget` row budgets a **lane cell** (bump
pitch x two pitches = 45 x 90 um = 4050 um^2 at target). `core_area_um2` is
the routed slice's core area — a different quantity for a different artifact.
The `s4-area-budget` row below is judged against the lane-cell geometry; the
slice figure is recorded alongside, not substituted.

## Section 1 — Module slice

Spec: [`spec/ucie-phy.md` § 1](../spec/ucie-phy.md). Target: 16 data lanes +
1 forwarded-clock lane per direction, no spare lanes.

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s1-data-lanes` | 16 per direction | 16 data lanes; the assembled column holds 17 lane cells (16 data + 1 clock, `data_lanes: 16`, `lane_cells: 17`) and the RTL instantiates the same | **pass** | [item1.r20](../evidence/item1.r20.json), [item2.r17](../evidence/item2.r17.json) |
| `s1-clock-lanes` | 1 per direction | 1 forwarded-clock lane per column, at the centre (`clock_lane_index: 8` of 17) | **pass** | [item1.r20](../evidence/item1.r20.json), [item2.r17](../evidence/item2.r17.json) |
| `s1-spare-lanes` | none | none present — no spare/redundancy lane in the column or the RTL | **pass** | [item1.r20](../evidence/item1.r20.json), [item2.r17](../evidence/item2.r17.json) |

## Section 2 — Data rate and clock ratio

Spec: [`spec/ucie-phy.md` § 2](../spec/ucie-phy.md). A rate row is met when
**post-route** STA closes setup and hold at the parallel clock, at **every**
section 6 corner, with the section 4 serializer boundary. Full/half-rate
clocking rejected for the target (decision 0004).

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s2-rate-per-lane` | 16 GT/s (fallback 4) | Pre-route estimate at the 0.25 ns target clock **fails at ss** (tt and ff pass) on the decision 0016 38-excluded netlist (setup +0.04056 / −0.07696 / +0.09052 ns at tt/ss/ff; 0 / 157 / 0 violations). Post-route, the corner sweep ([`sta/slice.sta.routed.r6.report.json`](../sta/slice.sta.routed.r6.report.json)) closes setup and hold **0 violations at tt/ss/ff at the 0.5 ns (2 GHz) constraint** — above the 1 GHz fallback parallel clock but below the 4 GHz the target needs, with the standing clock-uncertainty caveat (klayout-tools#4240, unapplied) and `annotation_complete: true` (2,714 of 2,714 design nets, 0 partially unannotated driver pins) recorded in the report. The 16 GT/s target is not proven at any condition. | **fail** | [sta r12](../sta/slice.sta.r12.report.json), [routed sweep](../sta/slice.sta.routed.r6.report.json) |
| `s2-parallel-clock` | 4 GHz (fallback 1) | Committed as the 0.25 ns constraint in [`sta/slice.sta.json`](../sta/slice.sta.json). The highest parallel clock with post-route support remains 2 GHz — the routed corner sweep (r6) closes 0/0 at the 0.5 ns constraint at every corner — still below the 4 GHz target (and the uncertainty caveat stands). | **fail** | [sta r12](../sta/slice.sta.r12.report.json), [routed sweep](../sta/slice.sta.routed.r6.report.json) |
| `s2-serialization-ratio` | 4:1 (quarter-rate) | `rtl/lane_tx_ser.v` takes a 4-bit parallel word per clock and shifts two 2-bit streams to the drawn-cell boundary; `rtl/lane_rx_des.v` mirrors it; full/half-rate clocking rejected by decision 0004 | **pass** | [item1.r20](../evidence/item1.r20.json), [sta r12](../sta/slice.sta.r12.report.json) |

## Section 3 — Bump map

Spec: [`spec/ucie-phy.md` § 3](../spec/ucie-phy.md). Pad centres vs the committed
map are a layout-evidence check (decision 0002), never "DRC clean": the DRC
deck checks no PAD/bump rule (klayout-tools#3807).

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s3-bump-pitch` | 45 um | 45 um (`bump_pitch_um: 45`); drawn pad centres match the 45 um map 34/34 within 1 nm | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |
| `s3-bumps-per-lane` | 2 (one TX, one RX) | 34 pads over 17 lane cells = 2 per cell | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |
| `s3-bump-assignment` | one column, lane order = bump order, clock at centre | 34/34 matched, 0 missing/extra/misplaced; clock lane at column centre (index 8) | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |
| `s3-bump-representation` | drawn pad shape on ASAP7 `Pad` over V9/M9 + committed map file | Pads drawn on stream 96/0 (decision 0002 — the number the klt deck reads; pinned files disagree, klayout-tools#3807); map committed as [`layout/bump_map_target.csv`](../layout/bump_map_target.csv). **PAD-layer rules are not DRC-checked** — this row is layout evidence only. | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |

## Section 4 — Lane cell

Spec: [`spec/ucie-phy.md` § 4](../spec/ucie-phy.md). The boundary puts the
highest-rate logic in drawn cells timed through Liberty models, not synthesis.

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s4-cell-width` | 45 um (1 bump pitch) | 45 um — the column is a rigid row of cells at the 45 um bump pitch | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |
| `s4-cell-height` | 90 um (2 bump pitches) | 90 um — one cell spans two bump rows of the committed map | **pass** | [item2.r17](../evidence/item2.r17.json), [pad record](../layout/pad_check_record.json) |
| `s4-area-budget` | 4050 um^2 per lane | Lane cell = 45 x 90 um = 4050 um^2, exactly the target budget (the budget derives from the pitch rows). The routed **slice** core is 912.241 um^2 at 40.4728% utilization — recorded for completeness, a different basis (see caveat above), not substituted for the lane-cell figure. | **pass** | [item2.r17](../evidence/item2.r17.json), [P&R record](../layout/pnr/slice.pnr.report.json) |
| `s4-drawn-cells` | TX driver, RX front-end | Four drawn cells committed as GDS with reference netlists and drawn N+ well / P+ substrate taps: `tx_cell`, `rx_cell`, `tx_clk_cell`, `rx_clk_cell` — all `klt lvs` **match**, 0 errors, and all four `klt drc` **clean** (0 violations at klt 0.10.0, r16) | **pass** | [item1.r20](../evidence/item1.r20.json), [item2.r17](../evidence/item2.r17.json), [tx_cell LVS](../evidence/item4-lvs/tx_cell.r5.report.json) |
| `s4-serializer-boundary` | synthesized 4:1 ser/des; last 2:1 stage + output driver in the drawn TX cell; input stage + sampler in the drawn RX cell | Boundary-port table in [`rtl/README.md`](../rtl/README.md) (`lane_tx_ser.v` stops at the drawn-cell boundary; the RX path enters the drawn cell and the deserializer resumes inside); cell-level and routed-slice LVS both match | **pass** | [item1.r20](../evidence/item1.r20.json), [tx_cell LVS](../evidence/item4-lvs/tx_cell.r5.report.json), [slice LVS r23](../evidence/item4-lvs/slice_routed.r23.report.json), [sta r12](../sta/slice.sta.r12.report.json) |

## Section 7 — Signoff

Spec: [`spec/ucie-phy.md` § 7](../spec/ucie-phy.md). "Results are append-only
evidence; a failing run is recorded, not replaced."

| Row | Meaning | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s7-drc-clean` | `klt drc`, zero violations on the final GDS + expectations satisfied + unchecked-rule list stated | **Not clean**: the r16 runs (2026-12-13, issue #27, on the pinned klt 0.10.0 packaged deck, 272-id expectation satisfied) keep **0 violations (`clean`)** on all four tapped drawn cells (`r16` envelopes), pair with the unchanged r15 routed slice (`d6e2ca5b...`, **406** violations across 4 rules), and record **6,496** violations across 4 rules on the committed lane column (`51a33909...`, exactly 16 x the slice; 0 from drawn cells, 0 from the M1-M7 column supply routing) — nothing waived or filtered. The 406-per-slice remainder (`V1.M1.EN.1` 266, `M1.S.4` 105, `M1.S.3` 34, `M1.S.2` 1) is upstream (`2AMLogic/klayout-tools#9122`, closed as docs). Item 3 stays `unmet` / `no_evidence` on both partitions. Unchecked rules (`PAD.*`, 62 unmodeled rules) are disclosed in the envelopes and [`spec/asap7-bringup.md`](../spec/asap7-bringup.md). | **fail** | [r15 slice envelope](drc/slice_routed.r15.envelope.json), [r16 column envelope](drc/lane_column.r16.envelope.json), [r16 record](drc/lane_column.r16.drc.run-record.json), [item2.r17](../evidence/item2.r17.json) (current column attestation), [DRC records](drc/README.md) |
| `s7-lvs` | drawn cells **and** lane column match by `klt lvs`, zero errors | Drawn cells: `match`, 0 errors (all four, `tx_cell.r5` / `rx_cell.r4` / `tx_clk_cell.r4` / `rx_clk_cell.r4`, PMOS bulk verified from drawn n-well tap geometry with `finfet_bulk: {"nmos": "VSS"}`). Routed slice ([`slice_routed.r23.report.json`](../evidence/item4-lvs/slice_routed.r23.report.json), 2026-12-13, issue #20 / decision 0016, on the pinned klt 0.10.0 / klayout 0.30.12 toolchain): **`match`**, **0 errors** — 15,419/15,419 nets, 28,826/28,826 devices, 268/268 pins (266 signal pins anchored by name + `VDD` + `VSS`), `power_connectivity.status: match`, `body_verification.status: verified`, request byte-identical to r21 (`normalize_stacks: false`, `finfet_bulk: {"nmos": "VSS", "pmos": "VDD"}`), 269 warnings (0 `topology.stack_normalised` / `topology.known_limitation`; full list in [`spec/asap7-bringup.md`](../spec/asap7-bringup.md)). Achieved by extending `constraints.dont_use` to all 28 klt 0.10.0 `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters (38 total, decision 0016) and expanding `lane_rx_des` in `layout/pnr/regen.py`'s scratch staging netlist under a Yosys formal equivalence gate (`2AMLogic/klayout-tools#9892` stays open upstream); r13–r22 stay as history. Reference side pins the lambdapdk v0.2.17 CDL (`sha256: 3e3e2548...`, 209 cells); `klt lvs --check` marks the redacted source `unverifiable` (`2AMLogic/klayout-tools#9886`), so item 8 verifies the CDL bytes separately. T1 item 4 is **`met` for both partitions**. The r23 comparison uses top `slice`. Section 7 still requires LVS of the assembled `lane_column` against its reference to verify connections between instances. | **fail** | [tx_cell LVS](../evidence/item4-lvs/tx_cell.r5.report.json), [slice LVS r23](../evidence/item4-lvs/slice_routed.r23.report.json) |
| `s7-sta` | post-route setup and hold slack >= 0 at every corner, at the section 2 clock, section 5 constraints recorded | Pre-route corner sweep r12 (`netlist_estimate`, 0.25 ns section-2 clock): setup **fails at ss (tt, ff pass)** (+0.04056 / −0.07696 / +0.09052 ns; 0 / 157 / 0 violations, so ss fails); hold passes everywhere (+0.03431..+0.0742). Post-route ([`sta/slice.sta.routed.r6.report.json`](../sta/slice.sta.routed.r6.report.json)): setup and hold **0 violations at every corner** — but at the P&R's 0.5 ns constraint, **not the section 2 clock**, with `annotation_complete: true` (2,714 of 2,714 design nets, 0 partially unannotated driver pins) and clock uncertainty unapplied (klayout-tools#4240) recorded in the report; the rate row is judged at the section 2 clock and stays open. Digital item 7 is the SDF-annotated 16-lane loopback on the regenerated 1 ns routed SDF, `met` since #417 and re-taken at the pin by #467 ([run record](functional-verification-sdf.report.json), [delay account](README.md)). Clock uncertainty is not applied by `klt sta` (klayout-tools#4240), stated in [sta/README.md](../sta/README.md). | **fail** | [sta r12](../sta/slice.sta.r12.report.json), [routed sweep](../sta/slice.sta.routed.r6.report.json), [P&R record](../layout/pnr/slice.pnr.report.json) |
| `s7-bump-map` | drawn pad centres equal the committed map within one database unit | `status: "pass"`, 34/34 matched, tolerance 4 dbu (1 nm at the deck dbu), 0 missing / extra / misplaced | **pass** | [pad record](../layout/pad_check_record.json) |

**14 pass, 5 fail.** The five open rows cover data rate, parallel clock, DRC,
assembled-column LVS and STA. Issues #19, #72 and #417 track DRC and timing
work. T1 item 11 (power delivery, structural) is **`met` for both partitions**
(#27, [`verification/erc/README.md`](erc/README.md)).

## Stale records, stated plainly

- **DRC (records before r16)**: their violation counts describe geometry that is
  no longer committed (pre-r5 records predate the #149 pin-geometry
  re-assembly; r5–r7 measured the pre-swap streams the #228 step-1 cell swap
  replaced; r8–r11 measured the pre-#287 streams; r12–r13 measured the pre-#394
  streams; r14 measured the pre-#20/decision-0016 slice and column and
  pre-#27 untapped drawn cells; r15 measured the pre-#27 column, while its
  routed-slice envelope `slice_routed.r15.envelope.json` remains current because
  `layout/slice_routed.gds` did not change). The r16 checks (2026-12-13, #27)
  cover the four tapped drawn cells (each 0 violations `clean`) and the
  committed lane column (`51a33909...`, 6,496 violations across 4 rules,
  0 from drawn cells and 0 from M1-M7 supply routing), paired with the
  unchanged r15 routed slice (`d6e2ca5b...`, 406 violations across 4 rules).
  Item 3 remains open (#19). This is why `s7-drc-clean` cites the r15 slice
  envelope, the r16 drawn-cell and column records, and the current-layout
  attestation ([item2.r17](../evidence/item2.r17.json)) as its item-8 evidence,
  and links the earlier records as history only.
- **`sta/slice.sta.r6.report.json`**, **`r10`**, and **`r11`** are **not** the
  current STA record: they carried exploratory variants that were not adopted.
  The current pre-route record is r12 (the #20 / decision 0016 38-excluded
  re-synthesis record; r5, r7, r8 and r9 stay as history), and
  `python3 -I sta/regen.py --check-input` enforces exactly that match. The
  post-route record is `sta/slice.sta.routed.r6.report.json` over the committed
  routed DEF and the klt 0.10.12 SPEF (#467; r5, over the klt 0.10.0 SPEF of the same parasitics, stays as history).
- **Power** is an engine estimate at default activity against estimated
  parasitics, never an annotated run (see basis above).
- **`verification/functional-verification-16.report.json`** and the -8 report
  are cited by item 5 and linked above as context; they have no freshness
  command today, so they are not item-8 envelopes.

## Machine check

```
klt signoff --attest 8 --inventory manifests/attest/item8.json --check manifests/evidence/item8.json
klt signoff --manifest manifests/asap7-ucie-phy.json --check manifests/asap7-ucie-phy.signoff.json
```

The inventory (`kind: t1-attestation-inventory`, `t1_item: 8`) declares this
report, the 19 ratified rows of sections 1-4 and 7, the citation map above, a
freshness command per cited envelope, and the per-corner metric bindings. The
envelope (`kind: generic`) is minted by `--attest 8` and re-reads every cited
record on every check: a stale record fails the check rather than this report
quietly outliving its evidence.

Item 8 runs the native digest checks on all six current DRC envelopes (four
r16 clean tapped drawn cells, unchanged r15 slice, and r16 column) and compares
the r16 run summary with those envelopes. The routed STA check verifies the DEF,
SPEF, clock and three Liberty digests. The routed LVS check verifies the
pin-order CDL bytes under `PDK_ROOT` when set and reads them from the pinned
lambdapdk archive otherwise. CI fetches that archive once for both checks. Set
`LAMBDAPDK_ARCHIVE` to reuse an existing copy locally.
