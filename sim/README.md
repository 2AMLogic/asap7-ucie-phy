# sim

Holds **timing (STA) results** for the lane datapath and for characterized cell models, plus
**circuit-simulation reports** in three groups: the logic-level functional runs of all four drawn
cells (the historical baseline), the **data-cell row measurements** of decision 0013 (issue #278),
and the **clock-cell row measurements** of the same decision (issue #279), plus the single-cell
**`klt pex` probe** record (#279). The row measurements were taken while 0013 was proposed; it was
ratified for a1-a5 and a7-a10 (#306) with no limit changed; a6 remains proposed. `tx_cell` is the run recorded in
`../spec/decisions/0010-analog-simulation-flow.md` (which supersedes the ngspice 42 blocker in
decision 0003); the other three extend that same route to the cells 0010 named as not covered.
Decks and requests: `../design/sim/` (`<cell>.tb.sp`, `<cell>.sim.json`, `<cell>.osdi.sp`; rows
benches `<cell>.rows.tb.sp`, `<cell>.rows.<tuple>.sim.json`, `<cell>.a6.mc.sim.json`). The OSDI
module is built locally into `sim/build/` (gitignored), not committed. Every result here is a
tool result against a predictive model.

## Logic-level baseline (decision 0010, historical — unchanged)

Every assertion is a logic level only (above 0.9 VDD or below 0.1 VDD at a stated sample point):
no delay, rate, eye, jitter or power claim comes from these runs.

| Report | Cell | Assertions | Batch job |
|---|---|---|---|
| `tx_cell.batch.report.json` | `tx_cell` (2:1 mux + driver) | 8 meas × 3 corners = 24, all pass | `klt-sim-7911111351c7` |
| `rx_cell.batch.report.json` | `rx_cell` (input stage + 4-phase sampler) | 12 meas × 3 corners = 36, all pass | `klt-sim-b75bd058b119` |
| `tx_clk_cell.batch.report.json` | `tx_clk_cell` (fwd-clock gate + driver) | 4 meas × 3 corners = 12, all pass | `klt-sim-992dfd8a081f` |
| `rx_clk_cell.batch.report.json` | `rx_clk_cell` (fwd-clock input buffer) | 2 meas × 3 corners = 6, all pass | `klt-sim-53d8e84389e0` |

These four reports are the append-only baseline: byte-identical to the build base of issue #278.

## Data-cell rows a1-a6 (decision 0013, issue #278) — pre-ratification measurements

**Every figure in this section is a tool result against the predictive model, taken while decision
0013 was proposed.** 0013 ratified a1-a5 (#306) with no limit changed (a6 remains proposed), so the
values below are measurements at the ratified limits (target rate; the 1 GHz fallback budget is
unmeasured). They are not yet cited in the block manifest: no bound here grades anything until the
item 5/6/7 analog evidence campaigns (#306) land.
Rows a1-a3 measure `tx_cell`, a4-a6 `rx_cell`, on the decision-0010 batch flow (ngspice 47 via
`klt sim`, OSDI BSIM-CMG) at the three matched PVT tuples 0013 binds — TT 0.70 V / 25 °C,
SS 0.63 V / 100 °C, FF 0.77 V / 0 °C — with per-tuple stimulus swing taken from the tuple supply
(declarative `stimulus` levels as `frac_of` fractions of `corners.supply_v.vdd`), 10 ps data/select
ramps (B1), 20 ps pad transitions (L2), the B3 sampling plan (ph pulses, one UI, t_s = falling-edge
50 % + one UI), 2 fF loads (L1/L5), and pad = NOT selected input (B2). Each tuple runs as its own
batch-set member request (`<cell>.rows.<tuple>.sim.json`) because file-scope `.meas` thresholds,
`.dc` sweep endpoints and `measurements[].limits` are parse-time literals that cannot scale with a
swept supply; `corners.units` (explicit non-crossed point list) exists at the pin and was checked,
and the limits side of that is filed generically upstream as 2AMLogic/klayout-tools#7370.

Reports of record (baseline set; the current records are the r2 sets below, the baselines stay as
the historical comparison): the aggregate envelope `tx_cell.rows.batch.report.json` /
`rx_cell.rows.batch.report.json` (one `klt sim --batch-set` per cell) plus the member reports the
envelopes reference, committed as `<cell>.rows.<tuple>.batch.report.json`. Each envelope's
per-request `report` field is the repo-relative path of that committed member report
(`sim/<cell>.rows.<tuple>.batch.report.json`). klt emits that field as an absolute path into the
submitting client's scratch directory (2AMLogic/klayout-tools#7381), so the committed envelopes
carry repo-relative paths rather than the value klt writes as-run.

**rx_cell rows a4-a5, record of record now r2 (review of #404).** The baseline `rx_cell` requests
read the a4 outputs at the ramp *start* of each `ph[k]` falling edge plus one UI, 5 ps before B3's
t_s (50% crossing plus one UI): all 24 `a4_ph*` measurements. `design/sim/rx_cell.rows.r2.<tuple>.sim.json`
moves every `a4_ph*` instant +5 ps (e.g. `ph[0]` 362.5 → 367.5 ps) and changes nothing else; the
re-run is `rx_cell.rows.r2.<tuple>.batch.report.json` plus envelope `rx_cell.rows.r2.batch.report.json`.
The baselines stay committed unedited. Differences the r2 reports carry, disclosed because they
are append-only:

- **Client klt 0.10.0, not the 0.9.2 pin.** The fleet runner now runs klt 0.10.0 and refuses a 0.9.2
  client (`batch_runner_version_mismatch`, exit 87, jobs `klt-sim-5de8c0ba990a`, `klt-sim-19180dbf7b7b`,
  `klt-sim-a06914297cef`, nothing run). The r2 reports come from `uvx --from "klayout-tools==0.10.0"
  klt sim --batch-set … --wait-for-capacity 600`. `.github/klt-version` is not changed.
- `design/sim/rx_cell.osdi.sp` is the current file (sha256 `7f144609…`); the baselines hash an
  earlier file that differs only in a header comment.
- OSDI module `bsimcmg.osdi` sha256 `4e755d14…`, rebuilt with klt's `fetch-asap7-sim-toolchain.sh`
  from the same pinned source and compiler, and bit-identical to decision 0010's reference module.
- **Re-taken for record-path hygiene.** The first r2 reports recorded `client_ngspice_binary` as a
  home-directory path, which the changed-record gate of decision 0012 refuses. The three reports were
  re-run on the fleet from a client whose ngspice is `/usr/bin/ngspice`, and replace the first ones.
  Every measurement is unchanged. Like the tx_cell r2 reports, they carry `client_ngspice_binary` =
  `/usr/bin/ngspice`, `environment.engine_build` `ngspice-42` and
  `engine_build_comparison.status` `mismatch`, a client-versus-worker difference only (see the
  tx_cell r2 note above); the engine of record is `remote.worker_environment.simulator`.

All 24 r2 a4 readings pass the target-rate bounds. B3 specifies a 250 ps aperture and post-close
interval at fallback, which no request exercises, so the a4 fallback column reads **not measured**.
a5 (DC) is unchanged: 0.3475 / 0.3225 / 0.3760 V.

**tx_cell rows a1-a3, record of record now r2 (issue #297).** The stage-1 select path of
`tx_cell` was upsized (sel1b inverter nfin 3 -> 12, stage-1 mux transmission gates nfin 3 -> 5 in
`design/gen_cells.py`) to close the a3 miss at SS, so the three tx_cell member reports and the
envelope were re-taken append-only as `tx_cell.rows.r2.<tuple>.batch.report.json` and
`tx_cell.rows.r2.batch.report.json` (the originals above stay as the pre-change baseline, unedited);
the rx_cell reports are unchanged. A single-corner probe at SS attributed the miss before the
change: of the 34.69 ps worst path, sel1 -> sel1b was 6.8 ps, the sa settle past sel1b 3.0 ps and
the driver chain 22.0 ps — and upsizing the driver was measured to gain nothing net (its input
load cancels its strength), so the select front end is where the fix landed. After the change every
one of the 48 a3 measurements improves; the two former misses land at 30.41 / 30.84 ps against the
31.25 ps target. The environment lines below hold for the r2 reports too, with the following
differences the originals do not carry, disclosed here because the r2 reports are append-only and
cannot be edited:

- `client_ngspice_binary` is present: the submitting host's ngspice, `/usr/bin/ngspice`.
- `environment.engine_build` reads `ngspice-42` (`binary_sha256` `820658317b…`) instead of the
  ngspice 47 banner of the originals, and
  `remote.worker_environment.engine_build_comparison.status` is `mismatch` (the originals read
  `match`). This is a client-versus-worker difference only. On a batch report `engine_build` is a
  probe of the submitting host's local ngspice, not of the engine that produced the numbers. It is
  a known klt gap, filed as `2AMLogic/klayout-tools#5566` and fixed upstream (the worker build is
  published under `engine_build` and the client probe moves to `client_engine_build`); the
  `0.9.2` pin in `.github/klt-version` predates that fix, so no `client_engine_build` appears.
- The engine of record is `remote.worker_environment.simulator` in each r2 report:
  `selected_path` `/usr/local/bin/ngspice`, `version_banner` `** ngspice-47 …`, `version_probe`
  `ok`. The worker engine is unchanged from the baselines, so the baseline-versus-r2 comparison is
  like for like and `environment.engine_version` stays `47`.

The a3 row at SS now closes with +0.41 ps (1.3%) of margin (30.84 ps against 31.25 ps), which is
thin: a later `tx_cell` or lane-column change could reopen it, so re-check a3 at SS after any such
change.

Environment (identical across all six member reports): engine ngspice 47, client klt 0.9.2
(`.github/klt-version` pin), runner klt 0.9.0 (batch fleet), model library
`design/sim/asap7_bsimcmg.lib` sha256 `c0478207ccf23686f2585c91f45d5e54d988560397ed8516219ee45b099c0280`
(lambdapdk v0.2.17 cards, per decision 0010), OSDI module `bsimcmg.osdi` sha256
`4e755d14e901a84600124be5cb73e36302117b6cfc694e52ffc17640945cd9e3` (decision 0010's reference
build, rebuilt locally with klt's `fetch-asap7-sim-toolchain.sh` and hash-checked).

**Clock rows a7-a10, record of record now r2 (review of #404, ee F4).** The six member reports above
pin `design/sim/{tx,rx}_clk_cell.osdi.sp` bytes from before `da3b83b`, which changed only the line-2
header comment of each file, so their recorded `netlist_closure` hashes no longer verify against the
tree. The six requests were re-run unchanged (the `design/sim/<cell>.rows.<tuple>.sim.json` inputs are
not edited) as `<cell>.rows.r2.<tuple>.batch.report.json` plus envelopes
`tx_clk_cell.rows.r2.batch.report.json` / `rx_clk_cell.rows.r2.batch.report.json`; the originals stay
as the pre-change baseline, unedited. The r2 closure hashes are the current files (`tx_clk_cell.osdi.sp`
`3241acc8…`, `rx_clk_cell.osdi.sp` `504d0d92…`). **Every one of the six reports' `measurements`
arrays is byte-identical to its baseline** (`diff` of `jq -S .measurements` is empty), so no value in
the table below moved. Differences the r2 reports carry, as for the other r2 sets: client klt 0.10.0
rather than the 0.9.2 pin (the fleet runner refuses 0.9.2, `batch_runner_version_mismatch`; run with
`uvx --from "klayout-tools==0.10.0" klt sim --batch-set … --wait-for-capacity 600`; `.github/klt-version`
is not changed); `client_ngspice_binary` = `/usr/bin/ngspice`; OSDI module `bsimcmg.osdi` sha256
`4e755d14…`, rebuilt from the same pinned source and compiler and bit-identical to decision 0010's
reference module (the baselines above used `5d7425d5…`).

### Row-to-report table

Worst case per row and tuple over the row's measurement set (a1/a4: 8 measurements; a2: 8; a3: 16;
a5: 1). Verdicts are recomputed from the reported value against the 0013 bound; the member
reports also carry tool-side limits (target bounds; per-tuple literals). "Target" is the 16 GT/s
budget, "fallback" the 4 GT/s budget (0013 § budget trace).

| Row | Tuple | Worst value | Bound (0013) | Target | Fallback | Report / job |
|---|---|---|---|---|---|---|
| `a1-tx-pad-levels` | TT | hi 0.700 V / lo 0.11 µV | hi ≥ 0.63, lo ≤ 0.07 | pass | pass | `tx_cell.rows.r2.tt.batch.report.json` / `klt-sim-1f03ddcae754` |
| | SS | hi 0.630 V / lo 3.7 µV | hi ≥ 0.567, lo ≤ 0.063 | pass | pass | `tx_cell.rows.r2.ss.batch.report.json` / `klt-sim-8ae6f5ad9760` |
| | FF | hi 0.770 V / lo 0.03 µV | hi ≥ 0.693, lo ≤ 0.077 | pass | pass | `tx_cell.rows.r2.ff.batch.report.json` / `klt-sim-b32537c3449e` |
| `a2-tx-pad-transition` | TT | 4.14 ps (s1 rise) | ≤ 15.625 ps / 62.5 ps | pass | pass | as a1, per tuple |
| | SS | 6.56 ps (s0 rise) | ≤ 15.625 ps / 62.5 ps | pass | pass | |
| | FF | 2.94 ps (s3 rise) | ≤ 15.625 ps / 62.5 ps | pass | pass | |
| `a3-tx-mux-to-pad-delay` | TT | 21.99 ps (`a3_s1f_pr`) | ≤ 31.25 ps / 125 ps | pass | pass | as a1, per tuple |
| | SS | 30.84 ps (`a3_s1f_pr`) | ≤ 31.25 ps / 125 ps | pass | pass | select-path sizing: #297 |
| | FF | 17.01 ps (`a3_s1f_pr`) | ≤ 31.25 ps / 125 ps | pass | pass | |
| `a4-rx-sampler-levels` | TT | hi 0.69999 V / lo 0.15 µV | hi ≥ 0.63, lo ≤ 0.07 | pass | not measured | `rx_cell.rows.r2.tt.batch.report.json` / `klt-sim-e9de1716750d` |
| | SS | hi 0.62910 V / lo 20 µV | hi ≥ 0.567, lo ≤ 0.063 | pass | not measured | `rx_cell.rows.r2.ss.batch.report.json` / `klt-sim-c385d39b6025` |
| | FF | hi 0.77000 V / lo 29 nV | hi ≥ 0.693, lo ≤ 0.077 | pass | not measured | `rx_cell.rows.r2.ff.batch.report.json` / `klt-sim-9c34e6533ee9` |
| `a5-rx-input-threshold` | TT | 0.3475 V | 0.28-0.42 (VDD/2 ± 0.1 VDD) | pass | pass | as a4 (r2), per tuple |
| | SS | 0.3225 V | 0.252-0.378 | pass | pass | |
| | FF | 0.3760 V | 0.308-0.462 | pass | pass | |
| `a6-rx-sampler-offset-sigma` | all | **not measurable at the pin** | 3σ ≤ 0.1·VDD | — | — | refusal recorded below |

The former single miss, **a3 at SS**, is closed by #297: the two `sel1` select-step paths that
exceeded the 31.25 ps target (`a3_s1r_pf` 34.08 ps, `a3_s1f_pr` 34.69 ps on the baseline reports)
now measure 30.41 / 30.84 ps after the select-path sizing, and every other a3 measurement improved
with them (the tightest passing baseline, `a3_s2r_pf` 31.06 ps, is 29.45 ps; the SS data-input
worst is 26.9 ps). The pre-change baseline reports stay committed unedited as
`tx_cell.rows.<tuple>.batch.report.json`. The bounds are unchanged from 0013.

a5 is measured in the same request as a4 via `analysis_steps`: a transient step (the a4 sampler
trials) then a `reset` DC-sweep step of `pad` (0 → VDD, 1 mV steps) reading the internal
input-stage output `v(xdut.i2)` per 0013; the trip is where `v(xdut.i2)` crosses VDD/2.

### The statistical row a6: refused at the pin, no corner substitution

`a6-rx-sampler-offset-sigma` is **statistical** (3σ of the input-referred sampler offset over ≥ 100
mismatch draws per tuple under assumed model M1: independent per-transistor Gaussian Vt offset,
σ_Vth = A_VT/√(W·L), A_VT = 2 mV·µm, on every device of `rx_cell`). A corner reading cannot
establish it (0013), so none is substituted.

Attempted as declared in `design/sim/rx_cell.a6.mc.sim.json` — TT member of the three-tuple
campaign, `monte_carlo: {n: 100, seed: 20261123, vary: mismatch, mismatch_scale: 1.0}`, per-draw
measurement the `rx_a[0]` VDD/2 crossing with `ph[0]` held high (offset = crossing − a5 trip).
Refused at request validation, before any corner ran, with the exact output:

```
$ uvx --from "klayout-tools==0.9.2" klt sim design/sim/rx_cell.a6.mc.sim.json --backend local
klt sim: request.monte_carlo.mismatch_scale is only supported for PDK families with a verified
multiplicative mismatch switch (gf180mcu, sky130); models.pdk None resolves to family None
(exit 1, klt 0.9.2)
```

This is 2AMLogic/klayout-tools#5486 (open as of 2026-11-23): both mismatch-control mechanisms
resolve the PDK's mismatch switch from a table curated to sky130 and gf180mcu, and ASAP7's
vendored BSIM-CMG cards ship no mismatch section at all — the third mechanism (`monte_carlo.injected`)
writes `mc_inj_*` parameters a read-only netlist must itself reference. **a6 is therefore not
measurable at the repository pin; its row reads "no measured statistic", linking #5486.** The
assumed model M1, the declared seed (20261123) and the declared sample count (100 per tuple) are
recorded above for whenever the campaign becomes runnable.

### `klt yield` dry run at the pin

One dry run for the a6 row shape, recorded per the issue (synthetic placeholder samples — see the
`_probe_note` in `rx_cell.a6.yield-probe.samples.json`; no measured sample set exists):

```
$ uvx --from "klayout-tools==0.9.2" klt yield sim/rx_cell.a6.yield-probe.samples.json --format json
error: ... the klt_yield_native extension is not installed ... (exit 1, klt 0.9.2)
$ uvx --from "klayout-tools[yield]==0.9.2" klt yield sim/rx_cell.a6.yield-probe.samples.json --format json
```

The second invocation (version klt 0.9.2, `klt_yield_native` 0.1.0, Linux x86-64 prebuilt wheel)
succeeds: full output committed as `rx_cell.a6.yield-probe.report.json` — status `reported`
(no `target_yield` declared, so nothing fails), normal-delta and Clopper-Pearson yield estimates
with confidence intervals, Cpk/sigma-to-spec, and an explicit "N = 20 is insufficient for ±0.01"
sample-size verdict. Two caveats for the eventual a6 campaign: `klt yield` answers a **per-sample
yield fraction against min/max limits**, while row a6 bounds **3σ of the offset distribution** —
a different statistic (the report's `distribution.stddev` is the closer quantity) — and the probe
declares no `negative_control`, which a gradable campaign would need. The tool works at the pin;
the missing input is the refused Monte Carlo above.

## Clock rows a7-a10 (decision 0013, issue #279) — pre-ratification measurements

**Every figure in this section is a tool result against the predictive model, taken while decision
0013 was proposed.** 0013 ratified a7-a10 (#306) with no limit changed, so the values
below are measurements at the ratified limits, not yet cited in the block manifest (see the
data-cell section above).
Rows a7-a8 measure `tx_clk_cell`, a9-a10 `rx_clk_cell`, on the same decision-0010 batch flow
(ngspice 47 via `klt sim`, OSDI BSIM-CMG) at the three matched PVT tuples 0013 binds — TT
0.70 V / 25 °C, SS 0.63 V / 100 °C, FF 0.77 V / 0 °C — with per-tuple stimulus swing taken from
the tuple supply (declarative `stimulus` levels as `frac_of` fractions of `corners.supply_v.vdd`).
Stimulus per L3 at the target forwarded-clock rate (C1: 4 GHz, T = 250 ps, 50 % duty, 20 ps
ramps): `clk` driven for a7-a8 with `fwd_en` enabled once before the first measured period and
held high, `pad` driven for a9-a10; loads L4/L6: 2 fF on the measured output to VSS. The
`.meas` 50 % thresholds are VDD/2 per tuple (0.35 / 0.315 / 0.385 V). Each tuple runs as its own
batch-set member request (`<cell>.rows.<tuple>.sim.json`) for the same parse-time-literal reason
as a1-a6 (2AMLogic/klayout-tools#7370). Measured periods: clock cycles 4-13 (zero-based 3-12),
satisfying 0013's "averaged over ≥ 10 periods" after three settle cycles; tran 1p 3500p.

Reports of record: the r2 aggregate envelopes `tx_clk_cell.rows.r2.batch.report.json` /
`rx_clk_cell.rows.r2.batch.report.json` plus the member reports they reference, committed as
`<cell>.rows.r2.<tuple>.batch.report.json` with repo-relative `report` fields
(2AMLogic/klayout-tools#7381, as for the data rows); the r2 `netlist_closure` matches the current
`design/sim/{tx,rx}_clk_cell.osdi.sp`. The baseline `tx_clk_cell.rows.batch.report.json` /
`rx_clk_cell.rows.batch.report.json` and their `<cell>.rows.<tuple>.batch.report.json` members stay
as the historical comparison.

Environment (identical across all six member reports): engine ngspice 47, client klt 0.9.2
(`.github/klt-version` pin), runner klt 0.9.0 (batch fleet), model library
`design/sim/asap7_bsimcmg.lib` sha256 `c0478207ccf23686f2585c91f45d5e54d988560397ed8516219ee45b099c0280`
(lambdapdk v0.2.17 cards, per decision 0010). OSDI module `bsimcmg.osdi` sha256
`5d7425d56df0d1e14d6b95ce7ba9d5c71c309d603cf6ce4348bddaf72c294318`: rebuilt locally with klt's
`fetch-asap7-sim-toolchain.sh` from the same pinned source (VA-Models `6099b4e`) and compiler
(OpenVAF-Reloaded `osdi_0.4-153-g2e066436`) as decision 0010's reference module, but **not
bit-identical to it** (0010 records `4e755d14…`): the pinned-tag compiler binary fetched today
produces a different, itself-deterministic, module. It loads and preflights clean on ngspice 47,
and the `klt pex` probe below re-ran the committed `tx_cell` TT request with this module and
reproduced #278's committed a1-a3 TT values at report precision for 28 of the 32 delta rows
(joined `delta[].schematic_value` of `tx_cell.pex-probe.report.json` against the committed TT
`tx_cell.rows.tt.batch.report.json` measurements); the four exceptions are the `a1_s0_lo` …
`a1_s3_lo` low-level readings, differing by 1, 3, 6 and 10 pV (largest: 1.05766e−7 V committed
versus 1.05776e−7 V rebuilt) — the recorded cross-check that the two builds agree on the
measured quantities to within that difference. All four still clear the 0.07 V TT limit.

### Row-to-report table

Worst case per row and tuple over the row's measurement set (a7: 10 periods; a8/a10: 10 periods
× 2 edge directions, worst edge; a9: 10 periods × both nets). Row verdicts are recomputed from
the reported values against the 0013 bound per its definitions — the duty rows bound
the **average** high-time deviation, the delay rows the **worse** edge — while the member
reports carry tool-side per-measurement limits as target-bound guards (high time within
T/2 ± 12.5 ps per period; delay ≤ 62.5 ps). "Target" is the 16 GT/s budget, "fallback" the
4 GT/s budget (0013 § budget trace). **Fallback is unmeasured:** 0013 gives fallback its own
1000 ps forwarded-clock period (1 GHz), and every request here drives the 250 ps target-rate
source, so no run exercises a 500 ps half-period. Fallback-budget bounds (± 50 ps, 250 ps) applied
to these 4 GHz values would be a comparison, not a fallback measurement, and none is claimed.

| Row | Tuple | Worst value | Bound (0013) | Target | Fallback | Report / job |
|---|---|---|---|---|---|---|
| `a7-txclk-duty` | TT | −1.887 ps (avg high 123.113 ps) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `tx_clk_cell.rows.r2.tt.batch.report.json` / `klt-sim-a9e041c5a76a` |
| | SS | −2.811 ps (avg high 122.189 ps) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `tx_clk_cell.rows.r2.ss.batch.report.json` / `klt-sim-5dbf692d9d9d` |
| | FF | −1.513 ps (avg high 123.487 ps) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `tx_clk_cell.rows.r2.ff.batch.report.json` / `klt-sim-19588c1c78ad` |
| `a8-txclk-delay` | TT | 21.885 ps (rising) | ≤ 62.5 ps / 250 ps | pass | unmeasured | as a7, per tuple |
| | SS | 30.132 ps (rising) | ≤ 62.5 ps / 250 ps | pass | unmeasured | |
| | FF | 17.058 ps (rising) | ≤ 62.5 ps / 250 ps | pass | unmeasured | |
| `a9-rxclk-duty` | TT | +0.855 ps (rx 125.855, pad 125.000) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `rx_clk_cell.rows.r2.tt.batch.report.json` / `klt-sim-e7eff0f4c015` |
| | SS | +1.288 ps (rx 126.288, pad 125.000) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `rx_clk_cell.rows.r2.ss.batch.report.json` / `klt-sim-1b3825d12d7c` |
| | FF | +0.670 ps (rx 125.670, pad 125.000) | \|err\| ≤ 12.5 ps / 50 ps | pass | unmeasured | `rx_clk_cell.rows.r2.ff.batch.report.json` / `klt-sim-329a17a0e8ef` |
| `a10-rxclk-delay` | TT | 20.176 ps (falling) | ≤ 62.5 ps / 250 ps | pass | unmeasured | as a9, per tuple |
| | SS | 27.467 ps (falling) | ≤ 62.5 ps / 250 ps | pass | unmeasured | |
| | FF | 15.815 ps (falling) | ≤ 62.5 ps / 250 ps | pass | unmeasured | |

All twelve row × tuple verdicts pass at the target budget: no miss, so unlike a3 at SS (#278) no
design-iteration issue is owed. Fallback-rate (1 GHz) a7-a10 runs for TT/SS/FF, TX and RX, with
≥ 10 measured periods, remain to be recorded; the item 5 analog evidence campaign (#306)
carries them as unmeasured. a9's pad-side duty error — the source's own error the definition
subtracts — measured 0.000 ps at every tuple (ideal L3 source), so the transfer equals the
`rx_clk` duty error; both halves are measured and recorded per the definition.

## Single-cell `klt pex` probe on `tx_cell` (issue #279) — pre-ratification probe

One pinned probe, recorded per the issue: can the extracted-versus-schematic route produce a
real single-cell delta at the repository pin? **Yes.** Full envelope committed as
`tx_cell.pex-probe.report.json`. Command of record (client klt 0.9.2, git `046ba74652fc`,
klayout 0.30.14, deck `asap7` content-hash
`sha256:5c58a50e5f6a9099810b3fde37eaa8d93b0897653cb6597a831baac1f5ebee76`, batch backend):

```
$ uvx --from "klayout-tools==0.9.2" klt pex layout/cells/tx_cell.gds \
      design/sim/tx_cell.rows.tt.sim.json --deck asap7 --top tx_cell \
      --pins 'tx_a[0],tx_a[1],tx_b[0],tx_b[1],sel1,sel2,pad,VDD,VSS' \
      --tie-net '\$39=VDD' --outdir design/pex279 \
      -o <scratch>/tx_cell.pex.spice --envelope-out <scratch>/tx_cell.pex.envelope.json \
      --backend batch --wait-for-capacity 600 --format json
status: pass   delta rows: 32 passed / 0 failed / 0 errored   (exit 0)
```

Outcome: all 32 delta rows of the TT `tx_cell` request (a1-a3) computed; worst degradation
**+6.358 %** (`a3_s1r_pf`, schematic 24.021 ps → extracted 25.549 ps; a1 ≤ +6.252 %, a2 ≤
+3.523 %). Extraction: 22 devices / 18 nets against the schematic's 22 (the LVS-matched pairing
of `evidence/item4-lvs/tx_cell.r2.request.json`), `parasitic_integrity` clean, `model_mismatch`
null, extracted legs BSIM-CMG-adapted (`extraction.netlist_adaptation:
asap7_bsimcmg.adapt_extracted_netlist`). Every number is a tool result against a predictive
model, and the run carries klt's asap7 fidelity warning verbatim (same-level coupled-wiring
delay error −97.8 % to −87.8 % versus the mom reference in the measured range — treat extracted
delay as a lower bound; `warnings[]` in the record).

Three limitations hit and cleared on the way, all recorded here because they bound any graded
item-7-analog campaign:

1. **First run: `pin_count_mismatch`** — flat extraction promotes the synthesized substrate net
   `vsubs` as a 10th top-level pin against the schematic's 9. Cleared with `--pins` (the
   documented demotion); the dctie resistor stays inside the `.SUBCKT` body.
2. **Second run: `singular_matrix` on the extracted leg** — the 11 PMOS bodies land on the
   anonymous, untied nwell net `\$39` (the reported-unbiased case of
   2AMLogic/klayout-tools#1983). Cleared with the documented `--tie-net '\$39=VDD'`, disclosed
   in the record as `body_bias.status: "tied"`; the name is per-extraction and must be re-read
   from `unbiased_nets` after any re-layout.
3. **`options.osdi_preload` is request-relative, and the swapped extracted-side request resolves
   it against the pex artifact root, not the request's directory** — the #1395 `models.lib`
   rewrite covers only `models.lib`. Worked around by placing `--outdir` two levels under the
   repo root so the relative path re-resolves to the same file; filed generically upstream as
   2AMLogic/klayout-tools#7485. The `--outdir design/pex279` in the command of record is that
   workaround (the directory is run scratch, removed after; the envelope records the committed
   request unmodified).

Two fields are sanitised in the committed envelope, both disclosed: `client_ngspice_binary`
dropped from both sides (decision 0012 §3, same as the original rows records; the tx_cell r2
member reports keep the field, disclosed above) and
`worker_environment.pdk` dropped from both sides — the remote-worker PDK-root observation trips
the changed-record lint because the #5133 skip is anchored at the envelope root and does not
know the pex envelope's `testbenches[].sides[].environment.remote.worker_environment` shape;
filed generically upstream as 2AMLogic/klayout-tools#7484.

Checks the issue named before filing anything new: #6559 (no runset-engine route, closed) does
**not** apply to this cell at the 0.9.2 pin — the curated `asap7` deck recognised all 22 FinFETs
(`model_mismatch: null`), so no runset engine was needed; #5494 (multi-top) is not exercised by
a single-cell probe; #5735 (anonymous-net handles, closed) was not hit — the measurements probe
top-level nets only; the one anonymous net that mattered (`\$39`) is exactly the documented
`--tie-net` case.

The probe is **not** graded evidence: it is one cell, one tuple (TT), the target-rate bench,
against rows that were still proposed when it ran. Item 7 analog evidence — the full four-cell
campaign — is assigned to #306, released by the ratification.
