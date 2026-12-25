# 0013: cell-level analog spec rows for the four drawn cells

Status: accepted for rows a1-a5 and a7-a10; row a6 remains **proposed**. Date: 2026-11-20
(proposed, issue #277). Ratified: 2026-12-06 (issue #306), split on 2026-12-25 (PR #404).
Part of: #276. Supersedes: decision 0008. Decision 0006 stands for the digital partition.

Nine rows are ratified as proposed, every limit unchanged, with the FF-anomaly amendment carried
from PR #281's review (§ Ratification record). Two operator rulings make up the act. The first, in
#306 (attended `/fleet:decide` round `20261206-r27`, question `r27-q18-ratifications`, option a),
ratified a1-a10. The second, on PR #404 on 2026-12-25, narrows it and governs where the two differ:
"Split the ratification: a1 to a5 and a7 to a10 go forward, and a6 stays proposed until its Monte
Carlo run." **`a6-rx-sampler-offset-sigma` is not a ratified row**: its limit, definition and
mismatch model below are a proposal that binds nothing. Ratification of the nine applies at a head
carrying current EE-key approval, and market-key approval where the procedure requires it, and the
operator's approval of that head is required before it merges. The a3 miss at SS recorded in
§ Recorded measurements stays a recorded design finding (#297), not a waiver: no limit moved.

## Context

T1 items 5, 6 and 7 grade `unmet / no_evidence` on the analog partition. When this record was proposed
the cause was the spec: it had no analog performance row (decisions 0006, 0008), so there was no
target for a PVT matrix, a Monte Carlo campaign or a schematic-versus-extracted delta. The operator
ruling on 2AMLogic/klayout-tools#4183 names the discharge path: add the missing rows through a
decision the operator ratifies, then supply the evidence. This record is the first half; the evidence
campaigns are the second (#306). Circuit simulation was no longer the blocker when the rows were
proposed: decision 0010 supersedes the ngspice 42 failure of decision 0003, and `sim/` holds
logic-level TT/SS/FF runs of all four cells on ngspice 47.

This record defines the rows and binds their PVT tuples, loads, stimulus, limits and bench paths. The
measurements live in `sim/` (`sim/README.md` indexes them), not here: #278 measured the data-cell
rows and probed `klt yield`; #279 measured the clock-cell rows, probed `klt pex` and filed the
ratification request (#306).

## Rows

Row IDs are final for the consumers: #278 measures a1-a6, #279 measures a7-a10. Limits are set from
the ratified section 2 rate rows and the committed bump map, never from a measured value. Decision
0010's TT reports do hold level readings (`vpad_ph0` = 0.7 V in `sim/tx_cell.batch.report.json`,
`vrxa0_hold1` = 0.7 V in `sim/rx_cell.batch.report.json`): functional pass/fail assertions at
0.7 V / 25 C flat, on the historical benches. They are not measurements of a1-a10 under the
definitions below (§6 tuples, the conventions B1-B3, the worst-case edge rules), and the limits here
were set independently of them. The same holds for the measurements taken after this record was
proposed (#278, #279; § Recorded measurements): no limit was set from one, and ratification moved
none. Fractions of the budget that the ratified inputs do not determine are stated in the assumption
ledger.

### Data cells (measured by #278)

| ID | Cell | Quantity (unit) | Measurement definition | Stimulus / load | PVT | Limit |
|---|---|---|---|---|---|---|
| `a1-tx-pad-levels` | `tx_cell` | pad high and low level (V) | steady-state `v(pad)` after the selected input settles; selected input at 0 and at 1, all four mux selections walked | data/select inputs full-swing 0/VDD, linear 10 ps ramps (B1); 2 fF on `pad` to VSS (L1); polarity per B2: pad = NOT selected input | §6 tuples | high ≥ 0.9·VDD, low ≤ 0.1·VDD |
| `a2-tx-pad-transition` | `tx_cell` | pad rise/fall time, 20-80% (ps) | 20%-80% time of `v(pad)` for each rising and each falling `pad` edge produced by a selected-input step (selected input falling → pad rising, rising → pad falling), on each of the four mux selections; the limit bounds the worst of the eight | same as a1 | §6 tuples | ≤ 15.625 ps (target) / 62.5 ps (fallback) |
| `a3-tx-mux-to-pad-delay` | `tx_cell` | input-to-pad delay (ps) | 50% crossing of the driving input edge to the 50% crossing of the resulting `v(pad)` edge, one measurement per path and edge pair: each data input, selected, steps rising (pad falls) and falling (pad rises); each of `sel1` and `sel2` rising and falling, with the other select held and the newly selected input at the level that makes `pad` rise in one measurement and fall in the other, the old selected input at the opposite level. The limit bounds the worst of all measurements, rising and falling pad edges both | same as a1 | §6 tuples | ≤ 31.25 ps (target) / 125 ps (fallback) |
| `a4-rx-sampler-levels` | `rx_cell` | sampler output level (V) | `v(rx_a[0])`, `v(rx_a[1])`, `v(rx_b[0])`, `v(rx_b[1])` read at one fixed sample instant t_s (B3) for each phase, with `pad` held at 0 and at 1 through t_s; a level that reaches its window only after t_s fails | `pad` driven full-swing 0/VDD, 20 ps transition (L2); `ph[k]` pulses and t_s per B3; 2 fF on each of the four outputs to VSS (L5) | §6 tuples | high ≥ 0.9·VDD, low ≤ 0.1·VDD |
| `a5-rx-input-threshold` | `rx_cell` | input-stage trip point (V) | DC sweep of `v(pad)`; trip = `v(pad)` at which the input-stage output (internal net `i2` of `design/netlist/rx_cell.sp`) crosses VDD/2, mismatch-free | `pad` DC source; sampler quiescent | §6 tuples | VDD/2 ± 0.1·VDD |
| `a6-rx-sampler-offset-sigma` (**proposed, not ratified**) | `rx_cell` | input-referred sampler offset, 3σ (V) | **statistical**. Per draw, `ph[0]` held high (sampler transparent), `pad` swept: offset = `v(pad)` at which `rx_a[0]` crosses VDD/2, minus the a5 trip. The limit bounds 3·std of the offset distribution over draws, not a corner reading | L5 loads and the a4 output mapping; `pad` is a DC source, not the a4 transient (B3's pulsed sampling plan does not apply); per-draw mismatch per M1 | §6 tuples; ≥ 100 draws per tuple, recorded seed, nominal control | 3σ ≤ 0.1·VDD |

### Clock cells (measured by #279)

| ID | Cell | Quantity (unit) | Measurement definition | Stimulus / load | PVT | Limit |
|---|---|---|---|---|---|---|
| `a7-txclk-duty` | `tx_clk_cell` | pad duty-cycle error (ps) | high time of `v(pad)` (50% VDD rising crossing to the next 50% VDD falling crossing) minus T/2, averaged over ≥ 10 periods, `fwd_en` high | `clk` at the forwarded-clock rate, 50% duty, 20 ps transition (L3); 2 fF on `pad` (L4) | §6 tuples | within ± 12.5 ps (target) / ± 50 ps (fallback) |
| `a8-txclk-delay` | `tx_clk_cell` | clk-to-pad delay (ps) | 50% VDD crossing of `v(clk)` to the 50% VDD crossing of `v(pad)`, measured separately for the rising and for the falling edge; the limit bounds the worse of the two | same as a7 | §6 tuples | ≤ 62.5 ps (target) / 250 ps (fallback) |
| `a9-rxclk-duty` | `rx_clk_cell` | forwarded duty-cycle error (ps) | high time of `v(rx_clk)` (50% VDD rising crossing to the next 50% VDD falling crossing) minus T/2 minus the high time of `v(pad)` measured the same way minus T/2 (the source's own duty error), averaged over ≥ 10 periods | `pad` driven as a7 drives `clk` (L3); 2 fF on `rx_clk` to VSS (L6) | §6 tuples | within ± 12.5 ps (target) / ± 50 ps (fallback) |
| `a10-rxclk-delay` | `rx_clk_cell` | pad-to-rx_clk delay (ps) | 50% VDD crossing of `v(pad)` to the 50% VDD crossing of `v(rx_clk)`, measured separately for the rising and for the falling edge; the limit bounds the worse of the two | same as a9 | §6 tuples | ≤ 62.5 ps (target) / 250 ps (fallback) |

**PVT binding.** Every row binds the section 6 corner tuples — TT 0.70 V / 25 °C, SS 0.63 V /
100 °C, FF 0.77 V / 0 °C (the ratified Liberty headers) — on the decision 0010 model cards
(`7nm_{TT,SS,FF}_160803.pm`, lambdapdk v0.2.17). The rows bind the section 6 tuples, not decision
0010's flat 0.7 V / 25 °C, so the analog matrix and the digital STA corner set agree; 0010's runs
remain the historical functional baseline. The statistical row binds all three tuples because its
evidence must be combined with, not instead of, the process corners (tier item-6 discipline).
`spec/ucie-phy.md` §6 also records that the FF `SIMPLE` Liberty file itself declares 0.70 V / 25 °C
rather than the FF header tuple: a recorded anomaly that the FF analog runs are where it would bite,
so a bench author working only from this record must read that note before an FF run.

**Bench paths** (names distinct from the historical reports; `sim/README.md` is the index):
`design/sim/<cell>.rows.tb.sp` with one request per bound tuple, `design/sim/<cell>.rows.<tuple>.sim.json`,
reporting to `sim/<cell>.rows.<tuple>.batch.report.json` under the envelope
`sim/<cell>.rows.batch.report.json`, for `tx_cell` and `rx_cell` (#278) and for `tx_clk_cell` and
`rx_clk_cell` (#279). The records of record are the re-taken r2 sets,
`sim/<cell>.rows.r2.<tuple>.batch.report.json` for `tx_cell` (#297), `rx_cell` and the two clock
cells; the baseline `sim/<cell>.rows.<tuple>.batch.report.json` reports stay as the historical
comparison.

## Budget trace and assumption ledger

Section 2 fixes: 16 GT/s → 62.5 ps per transfer (UI), 4 GHz parallel → 250 ps cycle, 4:1 →
4 × 62.5 ps = 250 ps, consistent; fallback 4 GT/s → 250 ps UI, 1 GHz → 1000 ps, 4 × 250 ps.

| Allocation | Target | Fallback | Source |
|---|---|---|---|
| UI | 62.5 ps | 250 ps | ratified §2 |
| Parallel cycle | 250 ps | 1000 ps | ratified §2 |
| Forwarded-clock period T | 250 ps (4 GHz) | 1000 ps (1 GHz) | assumption C1 |
| TX pad transition (a2) | 0.25·UI = 15.625 ps | 62.5 ps | UI × assumption F1 |
| TX cell delay (a3) | 0.5·UI = 31.25 ps | 125 ps | UI × assumption F2 |
| Clock-cell delay (a8, a10) | 0.25·T = 62.5 ps | 250 ps | T × assumption F3 |
| Duty error (a7, a9) | 5% of T = 12.5 ps | 50 ps | §5's 5%-of-period figure, reused as F4 |
| Level windows (a1, a4) | 0.9·VDD / 0.1·VDD | same | decision 0010's levels (F5) |
| RX trip window (a5) | VDD/2 ± 0.1·VDD | same | assumption F6 |
| Offset statistic (a6) | 3σ ≤ 0.1·VDD | same | assumption F7 |

- **C1 (forwarded-clock rate).** The spec names the forwarded-clock lane (§1) but not its rate. The
  drawn 4-phase sampler (`rx_cell` `ph[0..3]`) takes one sample per phase per period, so at
  16 GT/s the forwarded clock runs at the parallel rate, 4 GHz. The proposal asked ratification to
  state the rate in §2; the ruling did not, so C1 stands as a labelled assumption ratified with this
  record and binding the clock rows here, not in the spec tables.
- **F1-F3 (fractions).** Quarter-UI transition, half-UI cell delay, quarter-period clock-cell
  delay. The fractions are engineering allocations, not spec numbers; the limits they yield are what
  this record ratifies, and each leaves the remainder of its budget to the synthesized path and the
  sampling window.
- **F4 (duty).** §5 fixes 5 percent of the period (12.5 ps at 4 GHz) as the parallel clock's setup
  uncertainty; the same figure is reused as the forwarded clock's duty budget. Reuse, not
  derivation.
- **F5 (levels).** Decision 0010's functional assertion levels, already the accepted logic-level
  criterion.
- **F6/F7 (windows).** A symmetric front end should trip near mid-supply and resolve small inputs;
  10 percent of VDD bounds both the nominal trip window and the 3σ offset. Assumptions.

What the ratified rows do not bound:

- **Data-to-clock skew.** No row bounds TX data-to-forwarded-clock skew, the quantity that sets the
  sampling window. a3 and a8 each bound an absolute delay; together they do not bound the difference
  to anything tighter than the two limits allow.
- **Joint duty error.** a7 and a9 each take the 12.5 ps (fallback 50 ps) figure for one cell, so the
  two cells in series may together carry 25 ps (100 ps). No joint bound is ratified.

Loads, voltages, stimulus and conventions the ratified inputs do not determine:

- **B1 (TX stimulus ramps).** Every ideal TX data and select source is a piecewise-linear step with
  a 10 ps 0-100% ramp, the edge time of the historical bench `design/sim/tx_cell.tb.sp`. Edge time
  is part of the row: a slower ramp changes the measured pad slew and delay, so a bench may not
  substitute one. The other three data inputs carry the complement of the selected input.
- **B2 (TX polarity).** `tx_cell` inverts: three inversions follow the 4:1 pass-gate mux, so the
  expected `pad` level is NOT the selected input (a1: selected 0 → pad ≥ 0.9·VDD, selected 1 →
  pad ≤ 0.1·VDD), as in the historical bench.
- **B3 (RX sampling plan).** Each `ph[k]` is a pulse with 10 ps ramps, high (latch transparent) for
  one UI (62.5 ps target / 250 ps fallback) and closing on its falling edge; the four phases are
  exercised one at a time. `pad` settles at its level at least 2 UI before the active `ph[k]` falling
  edge and holds through t_s. The sample instant t_s is the 50% VDD crossing of that falling edge plus
  one UI. Outputs map to phases as in `design/gen_cells.py` (d0..d3 → `rx_a[0]`, `rx_b[0]`,
  `rx_a[1]`, `rx_b[1]`), not by port order. a6 does not use the pulse plan: its definition holds
  `ph[0]` high, and from B3 it takes only the output mapping.

- **L1 (TX data bench load).** 2 fF on `pad` to VSS — decision 0010's TX bench load, kept. One TX
  bump per lane cell (§3; the bump maps `layout/bump_map_{target,fallback}.csv` carry
  `lane,signal,x_um,y_um` and fix the geometry, not a capacitance).
- **L2 (RX data stimulus).** Ideal source on `pad`, full swing 0/VDD, 20 ps transition. §5's 20 ps
  input-transition limit is the core-side precedent, not a ratified bump-side input.
- **L3 (clock stimulus).** Ideal source at the forwarded-clock rate (C1), 50% duty, 20 ps
  transition, at `clk` (a7-a8) or `pad` (a9-a10).
- **L4 (TX clock bench load).** 2 fF on `pad`, mirroring L1 for the clock bump.
- **L5 (RX sampler output load).** 2 fF to VSS on each of `rx_a[0..1]` and `rx_b[0..1]`, the load
  of the historical bench `design/sim/rx_cell.tb.sp`, kept as an assumption: no ratified input fixes
  the core-side capacitance a sampler output drives.
- **L6 (RX clock output load).** 2 fF to VSS on `rx_clk`, the load of
  `design/sim/rx_clk_cell.tb.sp`, kept on the same basis.
- **M1 (assumed mismatch model for a6).** ASAP7 ships no mismatch models. Assumed: independent
  per-transistor Gaussian Vt offset, σ_Vth = A_VT/√(W·L) with A_VT = 2 mV·µm, on every device of
  `rx_cell`; all else at the §6 tuple. The label "assumed" is part of the row. Upstream
  2AMLogic/klayout-tools#5486 (`klt sim` monte_carlo mismatch curated to two PDK families) blocks
  the campaign for ASAP7 at the repository pin; see § Recorded measurements. Sample count ≥ 100 per
  tuple, recorded seed, deterministic nominal control.

## Ratification record

**The split.** a6 is held out of the ratification until its Monte Carlo run exists. It stays in the
table above, marked proposed, with F7 and M1 unchanged. The EE-key review of PR #404 (head
`9ab8d4e`) found the proposed limit inconsistent with M1 as applied to the input inverter, and the
defined quantity to be the whole chain's trip shift rather than the sampler's offset. Neither is
settled here; both are to be settled before a6 is proposed for ratification again.

**Amendments (from PR #281's review).** Two, both wording; no limit, tuple or definition moved.

1. **a6 stimulus** (applies to the proposed row). The first stimulus column read "same as a4
   (including L5 and B3)", while the measurement definition governs: `ph[0]` held high (sampler
   transparent) with `pad` a DC sweep. The column now reads "L5 loads and the a4 output mapping;
   `pad` is a DC source, not the a4 transient", so a bench author does not import B3's pulsed
   sampling plan and its clock feedthrough into the offset distribution.
2. **FF header anomaly pointer.** The PVT binding above binds the ratified Liberty headers (TT
   0.70/25, SS 0.63/100, FF 0.77/0) and now also points at the anomaly `spec/ucie-phy.md` §6 records:
   the FF `SIMPLE` file itself declares 0.70 V / 25 °C. The FF analog runs are where it would bite a
   bench author working only from this record.

**Preamble.** Ratification amends this sentence of the `spec/ucie-phy.md` preamble:

> Every row is a layout, DRC, LVS or timing target checked by a tool run against the pinned ASAP7
> source (`asap7-bringup.md`).

Replacement, applied verbatim:

> Every row is a layout, DRC, LVS, timing or cell-level circuit-simulation target checked by a tool
> run against the pinned ASAP7 source (`asap7-bringup.md`). The analog rows are cell-level simulated
> targets against a predictive model; no row is a channel, eye, jitter or link-margin claim.

**Decisions 0006 and 0008.** 0006 withdraws on "a new statistical row". None is ratified while a6
is proposed, so 0006 stands: no ratified spec row is statistical. Its claim now covers the nine
ratified analog rows as well, each a deterministic reading at a bound tuple. 0008 withdraws on "A
future ratified decision may add analog performance rows", which this record does, so 0008 is
superseded. Its grade does not change: an analog partition always needs Monte Carlo evidence, none
exists, and `6.analog` stays `unmet / no_evidence`.

**The digital item 6 declaration.** The manifest's `6.digital` `not_applicable` entry is **kept**.
The first ruling withdrew it because a ratified a6 made the not-applicable scan refuse spec-wide
(2AMLogic/klayout-tools#6938); with a6 proposed, that cause is gone. Ratifying a6 reopens the
question, at whatever klt pin is current then.

For that later decision, the probe taken while this record was proposed, at klt 0.9.2: on a
disposable copy of the repository, adding `a6-rx-sampler-offset-sigma` to
`manifests/spec-rows.json` and the statement, with hashes refreshed, flipped `6.digital` to `unmet`,
reason `not_applicable_statistical_row`. It has not been repeated at a later pin.

**Bound-record refresh.** `manifests/spec-rows.json` goes from 26 to 35 rows (a1-a5 and a7-a10; a6
is not listed; source re-pinned to the amended spec commit). `manifests/item6-na-statement.json`
gains the same nine rows with their class and reason. The block manifest's two content hashes and
the verdict of record are refreshed after both.

**Gap declarations.** `manifests/item5-analog-gap.json` and `manifests/item6-analog-gap.json` stay
out of the manifest of record: no analog evidence is cited yet, and the verdict of record keeps
grading items 5, 6 and 7 analog `unmet / no_evidence` until the evidence campaigns (#306) land.

## Recorded measurements

Taken while this record was proposed, on the decision-0010 batch flow (ngspice 47 via `klt sim`, OSDI
BSIM-CMG) at the three bound tuples; every figure is a tool result against a predictive model. The
limits did not move for any of them. Reports and job ids are indexed in `sim/README.md`. Reports of
record: the re-taken `sim/<cell>.rows.r2.<tuple>.batch.report.json` for `tx_clk_cell` and
`rx_clk_cell` (their `netlist_closure` hashes the current `design/sim/{tx,rx}_clk_cell.osdi.sp`;
`measurements` are byte-identical to the baseline reports, which stay as the historical comparison
and pin the earlier netlist bytes), the re-taken `sim/tx_cell.rows.r2.<tuple>.batch.report.json`
for `tx_cell` (§ The a3 miss at SS), and the re-taken `sim/rx_cell.rows.r2.<tuple>.batch.report.json`
for `rx_cell` (§ The a4 sample instant).

Worst reading per row and tuple (levels: lowest high, highest low; delays: the worst edge or path;
duty: the average deviation), rounded as in `sim/README.md`:

| Row | Cell | TT | SS | FF | Target limit | Verdict |
|---|---|---|---|---|---|---|
| `a1-tx-pad-levels` | `tx_cell` | hi 0.700 V / lo 0.11 µV | hi 0.630 V / lo 3.7 µV | hi 0.770 V / lo 0.03 µV | hi ≥ 0.9·VDD, lo ≤ 0.1·VDD | pass |
| `a2-tx-pad-transition` | `tx_cell` | 4.14 ps | 6.56 ps | 2.94 ps | ≤ 15.625 ps | pass |
| `a3-tx-mux-to-pad-delay` | `tx_cell` | 21.99 ps | 30.84 ps | 17.01 ps | ≤ 31.25 ps | pass (r2) |
| `a4-rx-sampler-levels` | `rx_cell` | hi 0.69999 V / lo 0.15 µV | hi 0.62910 V / lo 20 µV | hi 0.77000 V / lo 29 nV | hi ≥ 0.9·VDD, lo ≤ 0.1·VDD | pass at target rate (r2); fallback not measured |
| `a5-rx-input-threshold` | `rx_cell` | 0.3475 V | 0.3225 V | 0.3760 V | VDD/2 ± 0.1·VDD | pass |
| `a6-rx-sampler-offset-sigma` | `rx_cell` | not measurable at the pin | not measurable at the pin | not measurable at the pin | 3σ ≤ 0.1·VDD | no measured statistic |
| `a7-txclk-duty` | `tx_clk_cell` | −1.887 ps | −2.811 ps | −1.513 ps | within ± 12.5 ps | pass |
| `a8-txclk-delay` | `tx_clk_cell` | 21.885 ps | 30.132 ps | 17.058 ps | ≤ 62.5 ps | pass |
| `a9-rxclk-duty` | `rx_clk_cell` | +0.855 ps | +1.288 ps | +0.670 ps | within ± 12.5 ps | pass |
| `a10-rxclk-delay` | `rx_clk_cell` | 20.176 ps | 27.467 ps | 15.815 ps | ≤ 62.5 ps | pass |

**The a4 sample instant.** The first `rx_cell` reports (`sim/rx_cell.rows.<tuple>.batch.report.json`,
committed unedited as the baseline) read the sampler outputs at the 10 ps ramp *start* of each `ph[k]`
falling edge plus one UI (e.g. 362.5 ps for `ph[0]`, whose fall runs 300-310 ps), not at B3's t_s, the
50% crossing plus one UI (305 + 62.5 = 367.5 ps). All 24 `a4_ph*` measurements (8 per tuple) were 5 ps
early. The requests were re-written as `design/sim/rx_cell.rows.r2.<tuple>.sim.json` with every
`a4_ph*` instant moved +5 ps and nothing else changed, and re-run (r2). The r2 reports also read the
current `design/sim/rx_cell.osdi.sp` (the baselines hash an earlier file whose only difference is a
header comment) and the decision-0010 OSDI module (`4e755d14…`). All 24 r2 readings pass; the worst
values are in the table above (SS high 0.62871 → 0.62910 V). B3 sets a 250 ps aperture and
post-close interval at fallback, which no run exercises, so the a4 fallback verdict is **not measured**
(the earlier "pass" in the fallback column read target-rate runs). The a5 DC trip is unaffected
(0.3475 / 0.3225 / 0.3760 V, unchanged).

**The a3 miss at SS.** On the baseline reports (`sim/tx_cell.rows.<tuple>.batch.report.json`,
committed unedited) the two `sel1` select-step paths at SS exceed the 31.25 ps target: `a3_s1f_pr`
34.69 ps and `a3_s1r_pf` 34.08 ps. Both clear the 125 ps fallback, and every one of the 48 baseline
a3 measurements clears it at every tuple. The miss is recorded as measured and was not waived: the
limit stands at 31.25 ps. The design iteration #297 (stage-1 select-path sizing in
`design/gen_cells.py`) closed it — the r2 record of record reads 30.84 ps and 30.41 ps for the two
former misses, all 48 a3 measurements improved — with +0.41 ps of margin at SS, thin enough that a3
at SS is to be re-checked after any `tx_cell` or lane-column change.

**a6 (proposed).** Not measured. At the klt 0.9.2 pin of the time, `klt sim` monte_carlo mismatch
refused the ASAP7 request at validation (2AMLogic/klayout-tools#5486, closed upstream 2026-11-23).
The repository pin has since moved to 0.10.0, and the request has not been re-probed there. No corner
reading is substituted — a6 is statistical — and the assumed model M1,
the declared seed and sample count are recorded in `sim/README.md` for when the campaign runs.

**Fallback budget.** Unmeasured. Every run drives the target rate (250 ps forwarded-clock period,
62.5 ps UI); the fallback has its own 1000 ps period and 250 ps UI, and the fallback-rate clock rows
are runs still to be recorded (#306).

These measurements are not yet cited evidence for T1 items 5, 6 and 7 analog: the campaigns that
cite them are assigned by #306 and follow this record.

## What this record does not do

- It cites no evidence into the block manifest and changes no grade except `6.digital`'s. Items 5,
  6 and 7 analog grade `unmet / no_evidence` until their evidence campaigns (#306) land.
- It claims no silicon and makes no channel, eye, jitter, power or link-margin statement: every
  limit above derives from a ratified input or a labelled assumption, every measurement above is a
  tool result against a predictive PDK, and this block is never fabricated.

## Consequences

- The ratified spec now carries nine cell-level analog rows, none statistical, with limits set
  before any of them was measured and unchanged since. a6 is proposed only.
- Decision 0008 is superseded. Decision 0006 and the manifest's `6.digital` `not_applicable` entry
  stand.
- The analog evidence campaigns are assigned by #306: item 5 analog cites the a1-a5 and a7-a10 runs
  at the ratified tuples, with the fallback-rate clock rows still to measure; item 6 analog runs a6
  under M1 on a klt version shown to support ASAP7 mismatch, with `target_yield`, the statistic shape
  and the `negative_control` declared per the `klt yield` probe caveats in `sim/README.md`, and a6 is
  then proposed for ratification; item 7 analog runs the four-cell `klt pex` campaign at the ratified
  tuples, carrying the probe's three recorded limitations and the asap7 fidelity lower-bound caveat.
- A row that later misses its limit is committed as a failing measurement with a bounded
  design-iteration issue, as a3 at SS was (#297); the limit is not moved to fit.
