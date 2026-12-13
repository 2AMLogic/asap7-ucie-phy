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
| [`sta/slice.sta.r9.report.json`](../sta/slice.sta.r9.report.json) | Fmax and power per corner, hold slack, setup slack | Pre-route `klt sta` sweep, `geometry_source: "netlist_estimate"`: no placement, no routing, zero wire parasitics. Every pre-route Fmax/power figure below is a **pre-route estimate**, not a post-route number. Clock constrained at 0.25 ns (the section 2 target parallel clock). r9 is the adopted record of the re-synthesized netlist (#287 / decision 0014: the 17 `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters joined `constraints.dont_use`); r5, r7 and r8 stay as history. |
| [`sta/slice.sta.routed.r4.report.json`](../sta/slice.sta.routed.r4.report.json) | Post-route slack per corner | `klt sta` def-mode over the routed DEF with the klt 0.10.0 post-route SPEF, corners tt/ss/ff at the P&R's 0.5 ns constraint. Setup and hold 0 violations at every corner; `annotation_complete: true` (2,711 of 2,711 design nets annotated; 64 partially unannotated driver pins and 15 floating clock-load drivers reported). The 0.5 ns constraint is **not** the section 2 clock, so this does not close the rate row. |
| [`layout/pnr/slice.pnr.report.json`](../layout/pnr/slice.pnr.report.json) | Routed-slice area, post-route tt timing | OpenROAD place-and-route of the synthesized slice at the **tt** corner only, clock constrained at **0.5 ns** (2 GHz — not the section 2 target). Its integrated post-route STA is single-corner. |
| [`layout/pad_check_record.json`](../layout/pad_check_record.json) | Pad-centre vs bump-map comparison | `layout/check_pads.py` on the committed column: drawn 96/0 pad centres vs `layout/bump_map_target.csv`, tolerance 1 nm. A layout check, never a DRC claim (decision 0002). |
| [`evidence/item1.r19.json`](../evidence/item1.r19.json) | Design sources attested (RTL, cell netlists) | `klt signoff --attest 1` envelope: presence + content hashes + freshness of every inventoried source. |
| [`evidence/item2.r14.json`](../evidence/item2.r14.json) | Committed layout streams attested | `klt signoff --attest 2` envelope over `layout/lane_column.gds` and its inputs; the assembled column's data-lane count, clock-lane index, bump pitch and pad count are recorded in its inventory [`attest/item2.r14.json`](../attest/item2.r14.json). |
| [`evidence/item4-lvs/*.report.json`](../evidence/item4-lvs/) | LVS records | `klt lvs` records: drawn cells and routed slice vs reference netlists. |
| [`verification/drc/*.envelope.json`](drc/README.md) | DRC records | Latest runs (r14, 2026-12-13, issue #394, on the pinned klt 0.10.0 packaged deck, 272-id expectation satisfied on all six runs): all four drawn cells grade **0 violations (`status: clean`)** after extending each channel M1 vertical 2 nm past V1; `slice_routed.r14.envelope.json` binds the committed routed slice `e1735f76...` (**422** violations across 5 rules, every marker serialized); and `lane_column.r14.envelope.json` binds the committed column `adc1eb86...` (**6,752** violations across 5 rules, summary-only — exactly 16 x the slice, 0 from drawn cells, 0 from assembly). Down from 130,405 / 8 rules in r13 and 14,288 / 8 rules in r12; the 422-per-slice remainder (`V1.M1.EN.1` 269, `M1.S.4` 104, `M1.S.3` 47, `M1.S.2` 1, `M1.S.5` 1) is upstream (`2AMLogic/klayout-tools#9122`, closed as docs). Prior records stay linked as history. |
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
| Fmax (MHz) | 4535.92 | 2882.67 | 6049.89 | `sta/slice.sta.r9.report.json` → `corners.<0/1/2>.fmax_mhz` | Pre-route estimate at the 0.25 ns target clock. Judged against the section 2 rate row: target 16 GT/s at 4:1 needs a 4 GHz parallel clock — **not met at any corner** by the estimate (setup +0.02954 / −0.0969 / +0.08471 ns, 0 / 156 / 0 violations). Equal to r8's and r5's (+0.030 / −0.097 / +0.085) at the reported digits: #287 / decision 0014 added the 17 `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters to `constraints.dont_use` (27 excluded in total, zero instances in the netlist; the 186 `AOI21x1` re-mapped to `AOI21xp5`/`AOI21xp33`), moving cells off the critical path. This is a measured dependence, not an established mechanism. |
| Power (mW) | 0.8452 | 0.6682 | 1.082 | `corners.<0/1/2>.estimated_power_mw` | Engine estimate at default activity, estimated parasitics (see basis above). No power budget row exists in the spec; this is recorded, not graded. |
| Area (um^2) | 914.545 | 914.545 | 914.545 | `layout/pnr/slice.pnr.report.json` → `core_area_um2` | The **routed slice** (synthesized datapath, tt corner run; area is corner-independent). Corner-independent, so the same field binds all three corners. 2.5 % smaller than r8-era's 937.786 (the #287 re-synthesis: the `AOI21x1` -> `AOI21xp5` re-mapping with 27 masters excluded). |

Post-route context, from two committed records (neither is part of the
per-corner bindings): the P&R record's integrated tt STA — fmax **3923.93
MHz**, power 0.6567 mW basis, at the 0.5 ns constraint, 0 setup / 0 hold
violations (`timing_status: constrained`); and the post-route corner sweep,
[`sta/slice.sta.routed.r4.report.json`](../sta/slice.sta.routed.r4.report.json)
— `klt sta` def-mode over the routed DEF with the klt 0.10.0 post-route SPEF:
**setup and hold 0 violations at every corner** (worst setup slack +0.24001 /
+0.09432 / +0.30436 ns at tt/ss/ff; hold +0.05157 / +0.07469 / +0.03454 ns), at
the same 0.5 ns (2 GHz) constraint — above the 1 GHz fallback parallel clock
but below the 4 GHz the 16 GT/s target needs, with the standing
clock-uncertainty caveat (klayout-tools#4240) and `annotation_complete: true`
(2,711 of 2,711 design nets annotated) recorded in the report. The routed tt
fmax (3846.25 MHz in the sweep) sits next to the in-flow P&R figure (read_db
checkpoint session vs read_def session — recorded, not claimed identical).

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
| `s1-data-lanes` | 16 per direction | 16 data lanes; the assembled column holds 17 lane cells (16 data + 1 clock, `data_lanes: 16`, `lane_cells: 17`) and the RTL instantiates the same | **pass** | [item1.r19](../evidence/item1.r19.json), [item2.r14](../evidence/item2.r14.json) |
| `s1-clock-lanes` | 1 per direction | 1 forwarded-clock lane per column, at the centre (`clock_lane_index: 8` of 17) | **pass** | [item1.r19](../evidence/item1.r19.json), [item2.r14](../evidence/item2.r14.json) |
| `s1-spare-lanes` | none | none present — no spare/redundancy lane in the column or the RTL | **pass** | [item1.r19](../evidence/item1.r19.json), [item2.r14](../evidence/item2.r14.json) |

## Section 2 — Data rate and clock ratio

Spec: [`spec/ucie-phy.md` § 2](../spec/ucie-phy.md). A rate row is met when
**post-route** STA closes setup and hold at the parallel clock, at **every**
section 6 corner, with the section 4 serializer boundary. Full/half-rate
clocking rejected for the target (decision 0004).

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s2-rate-per-lane` | 16 GT/s (fallback 4) | Pre-route estimate at the 0.25 ns target clock **fails at ss** (tt and ff pass) after the #253 re-synthesis with a non-excluded `driving_cell` (setup +0.02954 / −0.0969 / +0.08471 ns at tt/ss/ff; 0 / 156 / 0 violations). Post-route, the corner sweep ([`sta/slice.sta.routed.r4.report.json`](../sta/slice.sta.routed.r4.report.json)) closes setup and hold **0 violations at tt/ss/ff at the 0.5 ns (2 GHz) constraint** — above the 1 GHz fallback parallel clock but below the 4 GHz the target needs, with the standing clock-uncertainty caveat (klayout-tools#4240, unapplied) and `annotation_complete: true` (2,711 of 2,711 design nets) recorded in the report. The 16 GT/s target is not proven at any condition. | **fail** | [sta r9](../sta/slice.sta.r9.report.json), [routed sweep](../sta/slice.sta.routed.r4.report.json) |
| `s2-parallel-clock` | 4 GHz (fallback 1) | Committed as the 0.25 ns constraint in [`sta/slice.sta.json`](../sta/slice.sta.json). The highest parallel clock with post-route support remains 2 GHz — the routed corner sweep (r4) closes 0/0 at the 0.5 ns constraint at every corner — still below the 4 GHz target (and the uncertainty caveat stands). | **fail** | [sta r9](../sta/slice.sta.r9.report.json), [routed sweep](../sta/slice.sta.routed.r4.report.json) |
| `s2-serialization-ratio` | 4:1 (quarter-rate) | `rtl/lane_tx_ser.v` takes a 4-bit parallel word per clock and shifts two 2-bit streams to the drawn-cell boundary; `rtl/lane_rx_des.v` mirrors it; full/half-rate clocking rejected by decision 0004 | **pass** | [item1.r19](../evidence/item1.r19.json), [sta r9](../sta/slice.sta.r9.report.json) |

## Section 3 — Bump map

Spec: [`spec/ucie-phy.md` § 3](../spec/ucie-phy.md). Pad centres vs the committed
map are a layout-evidence check (decision 0002), never "DRC clean": the DRC
deck checks no PAD/bump rule (klayout-tools#3807).

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s3-bump-pitch` | 45 um | 45 um (`bump_pitch_um: 45`); drawn pad centres match the 45 um map 34/34 within 1 nm | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |
| `s3-bumps-per-lane` | 2 (one TX, one RX) | 34 pads over 17 lane cells = 2 per cell | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |
| `s3-bump-assignment` | one column, lane order = bump order, clock at centre | 34/34 matched, 0 missing/extra/misplaced; clock lane at column centre (index 8) | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |
| `s3-bump-representation` | drawn pad shape on ASAP7 `Pad` over V9/M9 + committed map file | Pads drawn on stream 96/0 (decision 0002 — the number the klt deck reads; pinned files disagree, klayout-tools#3807); map committed as [`layout/bump_map_target.csv`](../layout/bump_map_target.csv). **PAD-layer rules are not DRC-checked** — this row is layout evidence only. | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |

## Section 4 — Lane cell

Spec: [`spec/ucie-phy.md` § 4](../spec/ucie-phy.md). The boundary puts the
highest-rate logic in drawn cells timed through Liberty models, not synthesis.

| Row | Target | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s4-cell-width` | 45 um (1 bump pitch) | 45 um — the column is a rigid row of cells at the 45 um bump pitch | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |
| `s4-cell-height` | 90 um (2 bump pitches) | 90 um — one cell spans two bump rows of the committed map | **pass** | [item2.r14](../evidence/item2.r14.json), [pad record](../layout/pad_check_record.json) |
| `s4-area-budget` | 4050 um^2 per lane | Lane cell = 45 x 90 um = 4050 um^2, exactly the target budget (the budget derives from the pitch rows). The routed **slice** core is 914.545 um^2 at 40.2799% utilization — recorded for completeness, a different basis (see caveat above), not substituted for the lane-cell figure. | **pass** | [item2.r14](../evidence/item2.r14.json), [P&R record](../layout/pnr/slice.pnr.report.json) |
| `s4-drawn-cells` | TX driver, RX front-end | Four drawn cells committed as GDS with reference netlists: `tx_cell`, `rx_cell`, `tx_clk_cell`, `rx_clk_cell` — all `klt lvs` **match**, 0 errors, and all four `klt drc` **clean** (0 violations at klt 0.10.0) | **pass** | [item1.r19](../evidence/item1.r19.json), [item2.r14](../evidence/item2.r14.json), [tx_cell LVS](../evidence/item4-lvs/tx_cell.r4.report.json) |
| `s4-serializer-boundary` | synthesized 4:1 ser/des; last 2:1 stage + output driver in the drawn TX cell; input stage + sampler in the drawn RX cell | Boundary-port table in [`rtl/README.md`](../rtl/README.md) (`lane_tx_ser.v` stops at the drawn-cell boundary; the RX path enters the drawn cell and the deserializer resumes inside); cell-level LVS matches | **pass** | [item1.r19](../evidence/item1.r19.json), [tx_cell LVS](../evidence/item4-lvs/tx_cell.r4.report.json), [slice LVS r21](../evidence/item4-lvs/slice_routed.r21.report.json), [sta r9](../sta/slice.sta.r9.report.json) |

## Section 7 — Signoff

Spec: [`spec/ucie-phy.md` § 7](../spec/ucie-phy.md). "Results are append-only
evidence; a failing run is recorded, not replaced."

| Row | Meaning | Recorded | Verdict | Evidence |
|---|---|---|---|---|
| `s7-drc-clean` | `klt drc`, zero violations on the final GDS + expectations satisfied + unchecked-rule list stated | **Not clean**: the r14 runs (2026-12-13, issue #394, on the pinned klt 0.10.0 packaged deck, 272-id expectation satisfied) record **0 violations (`clean`)** on all four drawn cells, **422** violations across 5 rules on the committed routed slice (`e1735f76...`), and **6,752** violations across 5 rules on the committed lane column (`adc1eb86...`, exactly 16 x the slice; 0 from drawn cells, 0 from assembly) — nothing waived or filtered. Down from 130,405 / 8 rules in r13 and 14,288 / 8 rules in r12: `V4.M4.EN.1`, `V4.M5.EN.2`, `M3.S.2`, `M5.W.3`, and all 2,853 drawn-cell `V1.M1.EN.1` violations are cleared; the 422-per-slice remainder (`V1.M1.EN.1` 269, `M1.S.4` 104, `M1.S.3` 47, `M1.S.2` 1, `M1.S.5` 1) is upstream (`2AMLogic/klayout-tools#9122`, closed as docs). Item 3 stays `unmet` / `no_evidence` on both partitions. Unchecked rules (`PAD.*`, 62 unmodeled rules) are disclosed in the envelopes and [`spec/asap7-bringup.md`](../spec/asap7-bringup.md). | **fail** | [r14 slice envelope](drc/slice_routed.r14.envelope.json), [r14 column envelope](drc/lane_column.r14.envelope.json), [r14 record](drc/lane_column.r14.drc.run-record.json), [item2.r14](../evidence/item2.r14.json) (current column attestation), [DRC records](drc/README.md) |
| `s7-lvs` | drawn cells **and** lane column match by `klt lvs`, zero errors | Drawn cells: `match`, 0 errors (all four, re-taken as `tx_cell.r4` / `rx_cell.r3` / `tx_clk_cell.r3` / `rx_clk_cell.r3`). Routed slice ([`slice_routed.r21.report.json`](../evidence/item4-lvs/slice_routed.r21.report.json), re-taken 2026-12-13 on the klt 0.10.0 re-routed stream, issue #394): **`mismatch`**, 6,020 errors — device counts layout 28,784 == reference 28,784, surplus 0; r13–r20 stay as history. Root cause attributed in r22 ([`slice_routed.r22.portalias.json`](../evidence/item4-lvs/slice_routed.r22.portalias.json), [`spec/asap7-bringup.md`](../spec/asap7-bringup.md)): klayout-tools#7182 well-tap extraction is fixed in klt 0.10.0 (0 anonymous well islands), and the 6,020-error residue is 64 port-to-net bindings (`rx_a`/`rx_b` -> `des_word`) dropped by OpenROAD `write_verilog` in `layout/slice_routed.v` (6,007 errors; filed generically as `2AMLogic/klayout-tools#9892`) plus 3 series-order-port-swap instances (`AO21x1` x1, `OAI31xp33` x2; 13 errors). Reference side of r21: `provenance.pin_order_sources[0]` pins the lambdapdk v0.2.17 CDL (`sha256: 3e3e2548...`, 209 cells); `klt lvs --check` marks the redacted source `unverifiable` even when the CDL is present (`2AMLogic/klayout-tools#9886`), so item 8 verifies the CDL bytes separately. Item 4: analog `met`, digital `unmet` / `check_failed`. | **fail** | [tx_cell LVS](../evidence/item4-lvs/tx_cell.r4.report.json), [slice LVS r21](../evidence/item4-lvs/slice_routed.r21.report.json) |
| `s7-sta` | post-route setup and hold slack >= 0 at every corner, at the section 2 clock, section 5 constraints recorded | Pre-route corner sweep r9 (`netlist_estimate`, 0.25 ns section-2 clock): setup **fails at ss (tt, ff pass)** (+0.02954 / −0.0969 / +0.08471 ns; 0 / 156 / 0 violations, so ss fails); hold passes everywhere (+0.03431..+0.0742). Post-route ([`sta/slice.sta.routed.r4.report.json`](../sta/slice.sta.routed.r4.report.json)): setup and hold **0 violations at every corner** — but at the P&R's 0.5 ns constraint, **not the section 2 clock**, with `annotation_complete: true` (2,711 of 2,711 design nets) and clock uncertainty unapplied (klayout-tools#4240) recorded in the report; the rate row is judged at the section 2 clock and stays open. The 1 ns SDF re-run in #274 reached Icarus and produced four interconnect binding errors. Digital item 7 remains `unmet` / `no_evidence`. [Run record](functional-verification-sdf.report.json). Clock uncertainty is not applied by `klt sta` (klayout-tools#4240), stated in [sta/README.md](../sta/README.md). | **fail** | [sta r9](../sta/slice.sta.r9.report.json), [routed sweep](../sta/slice.sta.routed.r4.report.json), [P&R record](../layout/pnr/slice.pnr.report.json) |
| `s7-bump-map` | drawn pad centres equal the committed map within one database unit | `status: "pass"`, 34/34 matched, tolerance 4 dbu (1 nm at the deck dbu), 0 missing / extra / misplaced | **pass** | [pad record](../layout/pad_check_record.json) |

**Score: 12 pass, 7 fail.** The failing rows — rate/parallel-clock closure,
DRC, LVS (digital), STA — are the open work tracked as T1 items 3, 4, 5 and 7
(issues #19, #20, #27, #72). This report records them; it does not fix them.

## Stale records, stated plainly

- **DRC (records before r14)**: their violation counts describe geometry that is
  no longer committed (pre-r5 records predate the #149 pin-geometry
  re-assembly; r5–r7 measured the pre-swap streams the #228 step-1 cell swap
  replaced; r8–r11 measured the pre-#287 streams; r12–r13 measured the pre-#394
  streams before the drawn-cell V1 enclosure fix and the klt 0.10.0 slice
  re-route). The r14 checks (2026-12-13, #394) cover all four drawn cells
  (clean, 0 violations), the committed routed slice (`e1735f76...`, 422
  violations), and the committed lane column (`adc1eb86...`, 6,752 violations).
  Item 3 remains open (#19).
  This is why `s7-drc-clean` cites the r14 records together with the
  current-layout attestation ([item2.r14](../evidence/item2.r14.json)) as its
  item-8 evidence, and links the earlier records as history only.
- **`sta/slice.sta.r6.report.json`** is **not** the current STA record: it
  carried the RPIPE=1 read-pipeline variant that was not adopted. The current
  pre-route record is r9 (the #287 / decision 0014 re-synthesis record; r5,
  r7 and r8 stay as history), and
  `python3 -I sta/regen.py --check-input` enforces exactly that match. The
  post-route record is `sta/slice.sta.routed.r4.report.json` over the committed
  routed DEF and klt 0.10.0 SPEF.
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

Item 8 runs the native digest checks on all six r14 DRC envelopes and compares
the r14 run summary with those envelopes. The routed STA check verifies the
DEF, SPEF, clock and three Liberty digests. The routed LVS check verifies the
pin-order CDL bytes under `PDK_ROOT` when set and reads them from the pinned
lambdapdk archive otherwise. CI fetches that archive once for both checks.
Set `LAMBDAPDK_ARCHIVE` to reuse an existing copy locally.
