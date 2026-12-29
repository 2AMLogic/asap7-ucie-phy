# sta

> **Update (#467):** the post-route records were re-taken at the klt 0.10.12 pin over the regenerated
> SPEF: routed **r6**, target **r2** and the two-clock record **r2** equal r5, r1 and r1 in every figure.
> The change in the post-route SDF at the pin is attributed to propagated clocks by measurement
> ([`evidence/sdf-clock-mode.r1.json`](../evidence/sdf-clock-mode.r1.json)). `regen_target.py` and
> `target_census.py` default to target r2. See the #467 section at the end.
>
> **Update (#477):** `slice.wreg.r1.record.json` routes an opt-in FIFO variant (registered write-side full
> flag, one-hot write select; same depth and latency) beside the default, both clocks at 0.25 ns. `rx_clk`
> setup goes from failing at every corner to passing at tt and ff; ss still **fails** on both clocks. Not
> adopted; see the #477 section at the end.
>
> **Update (#456):** `slice.two_clock.record.json` routes the slice in scratch with `clk` and `rx_clk` both
> declared to place-and-route at 0.25 ns, beside a control of the committed request. With `rx_clk`
> constrained the route still **fails** setup at every corner, by less. Not adopted; see the #456 section at
> the end.
>
> **Update (#436):** `slice.sta.target.report.json` is the first record timed at the 0.25 ns target clock
> with both clocks declared and the section-5 clock assumptions applied (klt 0.10.0 has the fields the
> first record lacked). It is a **failing** record: setup fails at every corner, led by the forwarded-clock
> domain, which no earlier record had timed; hold passes. See the #436 section at the end. The 0.5 ns
> sweep stays the comparison, and `5.digital` is not re-cited.
>
> **Update (#72, r11):** `slice.sta.r11.report.json` is the record of `FLAGMOD = 1` together with one
> registered accept copy per lane (`rtl/slice_accept.v`, `ACCEPT_COPIES = N`), taken with klt 0.10.0 and
> **not adopted** (auto-selection of 2026-12-10, reversible). tt +0.040, ss -0.069, ff +0.099 ns; ss
> violations 156 -> 91, so still `unmet` (ss) and 5.digital is not re-cited; see
> `worst-path-analysis.r11.md`. The committed netlist is unchanged, r9 stays the adopted record and
> `regen.py --check-input` still defaults to it.
>
> **Update (#72, r10):** `slice.sta.r10.report.json` is the `FLAGMOD = 1` record: the `empty` flag
> in its own module (`rtl/rx_cdc_empty_flag.v`, operator ruling of 2026-12-06), measured and
> **not adopted**. tt +0.040, ss -0.069, ff +0.095 ns, so still `unmet` (ss); see
> `worst-path-analysis.r10.md`. The flag's own loop is +0.092 ns at ss; what still fails is
> outside it. The committed netlist is unchanged and r9 stays the adopted record. Recorded with
> the pinned klt 0.9.2.
>
> **Update (#72, r5/r6):** `slice.sta.r5.report.json` (registered `empty`, no latency change) and
> `slice.sta.r6.report.json` (plus one `rclk` of read-pipeline latency, `RPIPE = 1`, not adopted) are the
> fifth and sixth records. r5: tt +0.030, ss -0.097, ff +0.085 ns; r6: ss -0.097 ns. Still `unmet` (ss); see
> `worst-path-analysis.r5.md`. Needs klt `main` at or after `b8eaf053a`.
>
> **Update (#72, r4):** `slice.sta.r4.report.json` is the fourth record, after the registered one-hot
> read-select (decision 0009 option 1): tt +0.003, ss -0.124, ff +0.063 ns, so still `unmet` (ss); see
> `worst-path-analysis.r4.md`. Needs klt `main` at or after `b8eaf053a`.
>
> **Update (#72, r3):** `slice.sta.r3.report.json` is the third record, from a re-synthesis with
> `abc -constr` and no RTL change (decision 0009 option 3): tt -0.068, ss -0.231, ff +0.015 ns, so still
> `unmet`; see `worst-path-analysis.r3.md`. Needs klt `main` at or after `b8eaf053a`.
>
> **Update (#72):** `slice.sta.r2.report.json` is the second pre-route record, taken after the
> decision 0007 option-1 RTL change and a 0.25 ns timing-driven synthesis. It still fails setup
> (tt -0.269, ss -0.520, ff -0.180 ns); see `worst-path-analysis.r2.md` and decision 0009. The tables
> below describe the first record (`slice.sta.report.json`), which is kept unedited as history;
> `regen.py --report <name>` writes an appended record without touching it.

T1 item 5, digital partition, timing half (tracker #3, issue #21). One `klt sta` run of the
synthesized slice netlist across the three RVT Liberty corners. **The result is a failing
record**: setup slack is negative at every corner. Nothing was tuned to change that.

| File | Role |
|---|---|
| `slice.sta.json` | The request, and the only committed constraint artifact. `klt sta` has no SDC input |
| `slice.sta.report.json` | The `klt sta` report (klt 0.8.0), cited by `manifests/asap7-ucie-phy.json` under `5.digital` |
| `operating-conditions.json` | `nom_voltage` / `nom_temperature` read from every original Liberty header |
| `regen.py` | Rebuilds the report and the operating-conditions record from the pinned lambdapdk archive |

    KLT='uvx --from klayout-tools==0.8.0 klt' python3 -I sta/regen.py   # needs openroad on PATH

## What was run

- **Geometry**: `design/netlist/slice_asap7.v`, linked with no placement and no routing, so the
  report says `geometry_source: "netlist_estimate"`. **This is a pre-route estimate, not a
  post-route number.** No wire-load model is set, so wire parasitics are zero. The post-route
  record is a separate, later file (#18).
- **Constraints**: `clk` at 0.25 ns (the spec section 2 target period), `input_transition_ns` 0.02
  (spec section 5). No input or output delays.
- **Corners**: `tt`, `ss`, `ff` of `asap7sc7p5t_rvt`, from lambdapdk v0.2.17
  (`spec/asap7-bringup.md`).

| Corner | `timing_status` | Worst setup slack (ns) | Worst hold slack (ns) | Setup violations | Hold violations |
|---|---|---|---|---|---|
| tt | constrained | -1.07218 | 0.04663 | 72 | 0 |
| ss | constrained | -1.88432 | 0.06723 | 137 | 0 |
| ff | constrained | -0.76986 | 0.03083 | 72 | 0 |

The worst setup path at every corner runs `u_cdc/_3932_/QN` to `u_cdc/_3860_/D`, inside the CDC
FIFO (`u_cdc`). `klt signoff` grades this citation `unmet` / `check_failed`
because setup slack is negative; the functional-verification citations are `met`.

## Limits of this record, stated plainly

- **Clock uncertainty was not applied.** Spec section 5 fixes 5 percent of the period for setup
  and 2 percent for hold. `klt sta` has no field for it (filed as
  [klayout-tools#4240](https://github.com/2AMLogic/klayout-tools/issues/4240)). Every slack above
  is therefore optimistic against the ratified assumption, and **the 4 GHz rate row is not
  claimed closed**. The period was not shortened to emulate it: that cannot cover hold, and the
  spec is not relaxed here.
- **Only one clock is declared.** `rx_clk` (the forwarded clock) has no field in `klt sta`
  (filed as [klayout-tools#4241](https://github.com/2AMLogic/klayout-tools/issues/4241)).
  528 registers (the 20 sampled in the report are all under `u_cdc`) are reported under
  `constraint_completeness.unclocked_registers`, 665 endpoints are unconstrained, and the
  domain crossing is not timed. `timing_status: "constrained"` holds only for the checked
  subset, so the table above is not a whole-block statement.
- **Unconstrained sentinel**: no slack in the report is the `1e+39` sentinel. The first run of
  this request read `1e+39` in every corner (see the merge note below), so the sentinel is a
  real failure mode here, not a theoretical one.
- **FF Liberty anomaly (decision 0005)**: `asap7sc7p5t_SIMPLE_RVT_FF_nldm.lib.gz` declares
  0.7 V / 25 C (the TT point); the other four FF groups declare 0.77 V / 0 C. The FF row mixes
  operating points across cell classes. `operating-conditions.json` lists all fifteen headers
  (`"uniform": false` for FF only). The merged Liberty handed to `klt sta` carries the AO
  group's header, so this file, not the merged header, is the record of what was loaded.
- **Liberty merge**: `klt` refuses to list-merge the five cell groups (headers differ,
  [klayout-tools#4242](https://github.com/2AMLogic/klayout-tools/issues/4242)), so `regen.py`
  concatenates them. The SEQ group defines `delay_template_7x7` and `power_template_7x7`, which
  no other header defines; merging under the first header alone drops every SEQ timing table
  and leaves the block unconstrained. `regen.py` carries the union of the table templates.
  `design/synth/regen.py` uses the same merge (`design/lambdapdk.py`); with it the synthesis
  netlist is byte-identical to the earlier first-header-only merge.

## Issue #228 step 1: r7 (pre-route, re-synthesized netlist) and the first post-route sweep (2026-11-18)

The #228 step-1 cell swap (`constraints.dont_use` excluding the ten `SDT.ACTIVE.AUX.2`-deviating
masters, CTS buffer `BUFx4` → `BUFx3`; see the r8 record under `verification/drc/`) re-synthesized
the netlist, so the pre-route record was re-taken and the first post-route corner sweep was added.

- **`slice.sta.r7.report.json`** — the append-only pre-route successor to r5 (`--report
  slice.sta.r7.report.json`, same request, same corners, `netlist_estimate`): tt −0.09705 /
  ss −0.28538 / ff −0.01117 ns worst setup slack (8 / 158 / 1 setup violations), hold positive
  everywhere. An honestly **worse** estimate than r5 (+0.030 / −0.097 / +0.085): `dont_use` removed
  the fast BUFx2/OAI22xp33 mappings ABC had chosen. r7 replaces r5 as the adopted record
  (`regen.py --check-input` now targets it); r5 stays in the tree as history.
- **`slice.sta.routed.json` + `slice.sta.routed.report.json`** — the first post-route corner sweep:
  `klt sta` def-mode over the routed DEF (`layout/slice_routed.def`) with the run's post-route SPEF
  (`layout/slice_routed.spef`), corners tt/ss/ff at the P&R's 0.5 ns constraint. **Setup and hold
  0 violations at every corner** (worst setup slack +0.26174 / +0.13136 / +0.31933 ns; hold
  +0.05185 / +0.07512 / +0.03471 ns; `timing_status: constrained` everywhere). Two honest caveats,
  recorded in the report: `annotation_complete: false` (2,518 of 2,712 nets named by the SPEF —
  the known net-name-coverage gap; the in-flow `spef_sta` block shows the same at 2,523 of 2,717),
  and the sweep runs at the P&R's 0.5 ns constraint, **not** the section-2 0.25 ns clock — the rate
  row stays as the older sections here record it (not claimed closed; clock uncertainty still not
  applied, klayout-tools#4240).

`layout/pnr/regen.py` persists the routed DEF and post-route SPEF beside the GDS/SDF so this
record's inputs are committed, hashed files.

> **Update (#236):** `design/synth/variant-sweep.r1.md` records a pre-route variant sweep of the
> synthesis constraints. Setting `abc_constr.driving_cell` to a non-excluded buffer (BUFx3) instead of
> the excluded BUFx2 reproduces r5's pre-route Fmax and slack with zero deviating masters. It is a trial
> netlist only: not adopted, no record here changed.

## Issue #253: r8 (pre-route) and routed r2 (2026-11-18)

`design/synth/slice.synth.json` named `BUFx2_ASAP7_75t_R` as `abc_constr.driving_cell` while the same
file's `dont_use` excludes BUFx2. Issue #236's variant sweep (`design/synth/variant-sweep.r1.md`)
measured that moving it to a non-excluded buffer recovers the r5 pre-route timing; #253 applies
`BUFx3_ASAP7_75t_R` and re-synthesizes. The netlist has 0 instances of the ten excluded masters
(a per-master `grep` over `design/netlist/slice_asap7.v`). The mechanism inside ABC is not established;
this is a measured dependence.

- **`slice.sta.r8.report.json`**: pre-route successor to r7 (`regen.py --report slice.sta.r8.report.json`,
  same request, `netlist_estimate`, 0.25 ns clock). Worst setup slack tt +0.02954 / ss −0.0969 /
  ff +0.08471 ns (0 / 156 / 0 violations, so **ss still fails**); hold +0.05125 / +0.0742 /
  +0.03431 ns, 0 violations. Fmax 4535.92 / 2882.67 / 6049.89 MHz. Matches #236's prediction and r5 to
  the reported digits. r8 is now the adopted record (`regen.py --check-input` targets it).
- **`slice.sta.routed.r2.report.json`**: post-route successor to `slice.sta.routed.report.json`
  (same request `slice.sta.routed.json`, over the re-routed DEF/SPEF, 0.5 ns constraint). Setup slack
  +0.22524 / +0.07487 / +0.29353 ns, hold +0.05179 / +0.07505 / +0.03468 ns, 0 / 0 violations at tt / ss / ff.
  Caveats as before: `annotation_complete: false` (2,520 of 2,714 nets), 0.5 ns is not the section 2
  clock, clock uncertainty unapplied (klayout-tools#4240).

## Issue #287: r9 (pre-route) and routed r3, on the dont_use-27 netlist (2026-11-23)

Decision 0014 extended `constraints.dont_use` with the 17 klt `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters
(clearing the AOI21x1 LVS fold at the source, issue #287), so the netlist was re-synthesized, the slice
re-routed (same request geometry, seed 1) and the column re-assembled; the timing records moved with it.
Zero instances of all 27 excluded masters appear in either netlist.

- **`slice.sta.r9.report.json`**: pre-route successor to r8 (`regen.py --report slice.sta.r9.report.json`,
  same request, `netlist_estimate`, 0.25 ns clock). Worst setup slack +0.02954 / −0.0969 / +0.08471 ns
  (0 / 156 / 0 violations, **ss still fails**), hold +0.05125 / +0.0742 / +0.03431 ns, Fmax
  4535.92 / 2882.67 / 6049.89 MHz — equal to r8 at every reported digit: the AOI21x1 -> AOI21xp5 re-mapping
  moved cells off the critical path (a measured result; the mechanism inside ABC is not established).
  Power 0.8452 / 0.6682 / 1.082 mW (r8: 0.8552 / 0.676 / 1.095). r9 is the adopted record
  (`regen.py --check-input` targets it); r8 stays as history.
- **`slice.sta.routed.r3.report.json`**: post-route successor to r2 (same request `slice.sta.routed.json`,
  over the re-routed DEF/SPEF, 0.5 ns constraint). Setup slack +0.24002 / +0.09434 / +0.30437 ns and hold
  +0.05157 / +0.07469 / +0.03454 ns — **0 / 0 violations at tt / ss / ff**. Fmax 3846.39 / 2465.09 /
  5111.67 MHz. Caveats as before: `annotation_complete: false` (2,519 of 2,713 nets named by the SPEF — the
  known net-name-coverage gap), 0.5 ns is the P&R constraint and not the section 2 clock, and clock
  uncertainty remains unapplied (klayout-tools#4240). The rate row stays open and is not claimed closed.

## Issue #72 option (a): r10 (pre-route), the `empty` flag in its own module, not adopted (2026-12-07)

The operator ruled (2026-12-06) a further restructure of the `empty` self-loop with no latency or
interface change. `rtl/rx_cdc_empty_flag.v` holds the flag and its select in a module of their
own, so that `klt synthesize`, which maps each module separately, cannot fold the select into the
two compares that feed it; `rx_cdc_fifo.v` takes it with `FLAGMOD = 1`.
`constraints.abc_constr`, `dont_use` (27 masters), the 0.25 ns clock and every waiver are
unchanged; zero instances of the excluded masters appear in the `FLAGMOD = 1` netlist.

- **`slice.sta.r10.report.json`**: the `FLAGMOD = 1` synthesis (`regen.py --report
  slice.sta.r10.report.json`, same request, `netlist_estimate`, 0.25 ns clock, pinned klt 0.9.2).
  Worst setup slack tt +0.03962 / ss −0.06944 / ff +0.09540 ns (0 / 156 / 0 violations, so
  **ss still fails**), hold +0.05625 / +0.08135 / +0.03821 ns, 0 violations. Fmax
  4753.41 / 3130.46 / 6468.1 MHz. The flag's own loop is +0.0919 ns at ss (r9: −0.0969); the ss
  worst path is now a flag fan-out path to a read-pointer flop. `worst-path-analysis.r10.md`
  has the r9 trace, the per-class census of the 156 failing ss endpoints, the reproduction
  recipe and the trial results. The `accept` net feeds 64 failing `lane_tx_ser` endpoints and
  one failing top-level endpoint at the forwarded-clock enable register (`_08_/D`, −0.02888 ns).
- **Not adopted.** It does not close ss, and with `FLAGMOD = 0` (the committed default) the
  synthesis is byte-identical to r9's netlist, so the routed-layout evidence stays bound to the
  netlist in the tree. Adopting it replaces that netlist and needs the #287-style re-take
  (re-route, column, routed-slice LVS, routed STA, then re-cite items 2, 4, 8 and 10) before
  `check.sh` and the attestation checks pass again. r9 stays the adopted record
  (`regen.py --check-input` targets it); r10's netlist is not the committed one, as with r6.
- 5.digital stays `unmet` and is not re-cited.

## Issue #394: post-route STA r4 on the klt 0.10.0 re-routed slice (2026-12-13)

Re-routing `layout/pnr/slice.pnr.json` at the klt 0.10.0 pin (with `"post_route_sdf_time_unit": "1ns"`) kept the
routed DEF (`86e61cc4...`) and post-route netlist (`cd4fe2e6...`) byte-identical while updating the extracted SPEF
(all 2,711 `*D_NET` blocks emitted, up from 2,519 at 0.9.2).

- **`slice.sta.routed.r4.report.json`**: post-route successor to r3 (`klt sta sta/slice.sta.routed.json` at the
  0.10.0 pin, 0.5 ns constraint, tt/ss/ff). Setup slack +0.24001 / +0.09432 / +0.30436 ns and hold slack +0.05157 /
  +0.07469 / +0.03454 ns — **0 setup / 0 hold violations at tt / ss / ff**. Fmax 3846.25 / 2465.0 / 5111.49 MHz.
  `spef_annotation.annotation_complete: true` (2,711 of 2,711 design nets annotated; 64 partially unannotated driver
  pins and 15 floating clock-load drivers reported). The 0.5 ns constraint is still the P&R constraint (not the
  0.25 ns section 2 target clock) and clock uncertainty remains unapplied (klayout-tools#4240), so the rate row stays
  open. Pre-route `slice.sta.r9.report.json` is unchanged (`design/netlist/slice_asap7.v` did not change).

## Issue #20 / decision 0016: pre-route STA r12 and post-route STA r5 on the 38-excluded, feedthrough-inlined slice (2026-12-13)

Extending `design/synth/slice.synth.json` `constraints.dont_use` from 27 to 38 masters (adding klt 0.10.0's 11
`series-order-port-swap` `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters) regenerated `design/netlist/slice_asap7.v`
(`7a1f4342...`, 2,507 instances, 0 instances of all 38 excluded masters); expanding `lane_rx_des` in
`layout/pnr/regen.py`'s scratch staging netlist (with Yosys formal equivalence proven) regenerated the routed
DEF (`f9e5ad11...`) and post-route SPEF (`97fe8374...`).

- **`slice.sta.r12.report.json`**: pre-route successor to r9 (`sta/regen.py --report slice.sta.r12.report.json`,
  same `slice.sta.json` request, `netlist_estimate`, 0.25 ns target clock, pinned klt 0.10.0). Setup slack
  tt +0.04056 / ss −0.07696 / ff +0.09052 ns (0 / 157 / 0 setup violations — **ss still fails**, so the rate row
  stays open); hold +0.05125 / +0.0742 / +0.03431 ns (0 violations everywhere); Fmax 4774.65 / 3058.47 /
  6270.45 MHz; power 0.8452 / 0.6681 / 1.082 mW (default-activity netlist estimate). Adopted as `CURRENT_RECORD`
  in `sta/regen.py` (`--check-input` targets it); r9–r11 stay as history.
- **`slice.sta.routed.r5.report.json`**: post-route successor to r4 (`klt sta sta/slice.sta.routed.json` at the
  0.10.0 pin, 0.5 ns P&R constraint, tt/ss/ff). Setup slack +0.23909 / +0.09814 / +0.30241 ns and hold slack
  +0.05195 / +0.07528 / +0.03478 ns — **0 setup / 0 hold violations at tt / ss / ff**. Fmax 3832.79 / 2488.45 /
  5061.0 MHz; power 0.6522 / 0.5131 / 0.8403 mW. `spef_annotation.annotation_complete: true` (2,714 of 2,714
  design nets annotated; **`partially_unannotated_driver_count: 0`**, down from 64 in r4 because the 64 RX port
  aliases no longer split across `lane_rx_des`; 15 floating clock-load drivers remain). The 0.5 ns constraint is
  still the P&R constraint (not the 0.25 ns section 2 target clock) and clock uncertainty remains unapplied
  (klayout-tools#4240), so the rate row stays open.

## Issue #436: post-route STA at the 0.25 ns target clock over both clock domains (2026-12-21)

The measurement the sections above lacked: the routed DEF and post-route SPEF of routed r5, timed at the
spec section-2 target clock with the section-5 clock assumptions and the forwarded clock declared.
**The result is a failing record**: setup fails at every corner, hold passes at every corner, and the
limiting domain is the forwarded clock (`rx_clk`), which no earlier record had timed. The 0.5 ns sweep
(`slice.sta.routed.json`, routed r5) is untouched and stays the comparison. Nothing in the design, the
P&R request or the spec was changed to take this record.

| File | Role |
|---|---|
| `slice.sta.target.json` | The request: the target-clock constraint artifact |
| `slice.sta.target.report.json` | The `klt sta` record (klt 0.10.0) with every violating endpoint listed and the per-stage worst paths |
| `regen_target.py` | Replays the record from the pinned lambdapdk archive; `--check` is klt's own drift check against it |
| `target_census.py` | Prints the per-domain, per-class census of the record against `layout/slice_routed.v` |
| `test_target_record.py` | The `check.sh` gate: the record matches its request, its inputs by content hash, and the figures quoted here |

    python3 -I sta/regen_target.py --check
    python3 -I sta/regen_target.py --check --rerun   # needs openroad on PATH
    python3 -I sta/regen_target.py --report slice.sta.target.r2.report.json   # needs openroad on PATH
    python3 -I sta/target_census.py

The replay defaults to klt 0.10.0 via `uvx`. Both check modes preserve the report. A full rerun
writes klt working files under `sta/.klt/` and reports `status: match`, `drift: []` for this record
when the run reproduces it. A new measurement requires a fresh `--report` destination. An existing
destination is refused, and `--rerun` requires `--check`.

### Inputs and constraints as applied

- DEF `layout/slice_routed.def` (`f9e5ad11...`) and SPEF `layout/slice_routed.spef` (`97fe8374...`), the
  files of routed r5. The per-corner Liberty deck hashes equal r5's (`sta/regen.py`'s staged merged
  Liberty, lambdapdk v0.2.17). klt 0.10.0 and OpenROAD `26Q3-1510-g6cb3f2b704` as r5; the KLayout module
  the wheel resolved is 0.30.14 (r5 recorded 0.30.12). Annotation is complete: 2,714 of 2,714 design nets,
  15 floating clock-load drivers as before.
- The generated script, verbatim:

  ```
  create_clock -name clk -period 0.25 [get_ports clk]
  set_clock_transition 0.02 [get_clocks clk]
  create_clock -name rx_clk -period 0.25 [get_ports rx_clk]
  set_clock_groups -asynchronous -group [get_clocks {clk}] -group [get_clocks {rx_clk}]
  set_clock_uncertainty -setup 0.0125 [get_clocks clk]
  set_clock_uncertainty -hold 0.005 [get_clocks clk]
  ```

- **Which clock the tool constrains.** klt 0.10.0 applies `clock_uncertainty_ns` and `clock_transition_ns`
  to the primary clock only. `clk` is primary, so the 12.5 ps / 5 ps uncertainty and the 20 ps transition
  sit on the core clock, which is the clock section 5 describes. `rx_clk` is created and grouped but
  carries **no uncertainty and no transition**: section 5 states the quality of the supplied clock, and
  the forwarded clock's is not specified. Both clocks are ideal (`clock_mode: ideal`).
- The crossing is cut, not timed: the asynchronous group matches `rtl/rx_cdc_fifo.v`, where each pointer
  crosses as a gray code through synchronizer registers (`rgray_w1`/`rgray_w2` into the write domain,
  `wgray_r1` behind the registered `empty` flag into the read domain).
- No I/O delays and no data input transition are set. Section 5 fixes none, and none are invented here.

### Result

| Corner | Setup violators | of which `rx_clk` | of which `clk` | Worst setup slack (ns) | Worst hold slack (ns) `clk` / `rx_clk` | Hold violators | TNS (ns) |
|---|---|---|---|---|---|---|---|
| tt | 521 | 520 | 1 | -0.36202 | +0.04728 / +0.04707 | 0 | -128.347 |
| ss | 676 | 520 | 156 | -0.68361 | +0.07109 / +0.06799 | 0 | -273.41 |
| ff | 520 | 520 | 0 | -0.21882 | +0.03057 / +0.03125 | 0 | -70.0447 |

`violating_endpoints` lists every violator (`max_violating_endpoints` 2,000; `*_truncated: false`), and
`worst_setup_path.stages` / `worst_hold_path.stages` carry the per-stage delay of the worst paths.

Coverage against routed r5, the same DEF and SPEF timed with `clk` alone at 0.5 ns:

| | routed r5 | this record |
|---|---|---|
| Clocks declared | `clk` | `clk`, `rx_clk`, asynchronous groups |
| Clock uncertainty / transition | none / none | 12.5 ps setup, 5 ps hold / 20 ps, on `clk` only |
| Unclocked registers | 528 | 0 |
| Unconstrained endpoints | 665 | 133 |

The 133 that remain are accounted for by the block's 132 output ports, which have no output delay, and
`_07_/D`, the `tx_ready` register whose only fan-in is the `link_ready` input (`target_census.py`, from the
netlist; the record samples 20 names). `constraint_completeness.status` is `incomplete` at every corner,
so `timing_status: constrained` is a statement about register-to-register paths only.

### What limits, per domain

- **Forwarded clock (`rx_clk`), the limiter at every corner.** 520 endpoints in `u_cdc`: the 512 FIFO
  `mem` bits, the 7 write-pointer bits and the `overflow` flag. Every listed row is launched from
  `u_cdc/_4420_/QN`, a write-pointer bit whose next value is a hold-on-full function of itself. The worst
  path, `u_cdc/_4420_/QN -> u_cdc/_4578_/D` (a `mem` bit), has 8 logic stages, 2 of them inserted
  `HB1xp67` buffers (`u_cdc/place20`, `u_cdc/place12`) worth 0.21 / 0.33 / 0.15 ns of its arrival time
  at tt / ss / ff. Arrival is 0.604 / 0.920 / 0.456 ns against a required time of 0.242 / 0.237 /
  0.237 ns (0.25 ns less the library setup time; no uncertainty on this clock). The list carries one row
  per endpoint, its worst path, so other launches into the same write-enable cone may fail without
  appearing.
  No flow had timed this domain: `layout/pnr/slice.pnr.json` declares `clk` alone at 0.5 ns, the 528
  `rx_clk` registers sit directly on the `rx_clk` port net with no clock tree, and the 34 inserted
  `u_cdc/place*` buffers (21 BUFx5, 3 BUFx6f, 10 HB1xp67) were placed by a flow with no timing objective
  in this domain.
- **Core clock (`clk`), the #72 class.** The worst `clk` path is the `empty` self-loop that is also r5's
  worst (`u_cdc/_4687_/QN -> u_cdc/_4687_/D`): -0.02616 ns at tt, -0.16326 ns at ss, +0.04055 ns at ff.
  At ss, 156 endpoints fail: 91 in `u_cdc` and 65 launched from `_07_/QN` (the `tx_ready` register), the
  64 `lane_tx_ser` load pins and `_08_` (`tx_fwd_en`), the `accept` fan-out of r10 and r11. Against r5's
  +0.23909 / +0.09814 / +0.30241 ns on the same path the slack moved by -0.26525 / -0.26140 /
  -0.26186 ns: the 0.25 ns shorter period plus the 12.5 ps setup uncertainty, within 3 ps. Pre-route
  r12, which applies no uncertainty and carries no parasitics or inserted buffers, reports 157
  endpoints at ss (-0.07696 ns) and none at tt or ff; this record's `clk` group is 156, 1 and 0.
- **Hold** passes at every corner. The `clk` side moved by -4.2 to -4.7 ps from r5's +0.05195 /
  +0.07528 / +0.03478 ns, the 5 ps hold uncertainty. The `rx_clk` side is reported without
  uncertainty; its smallest margin exceeds that 5 ps.
- `fmax_mhz` (3621.09 / 2419.8 / 4774.36) follows the `clk` group only: 1000 / (0.25 ns less the
  `clk`-group worst slack) reproduces it at each corner. It says nothing about the forwarded-clock domain.
- `estimated_power_mw` (3.9272 / 3.0883 / 5.0339; r5: 0.6522 / 0.5131 / 0.8403) is not a like-for-like
  comparison: the 528 forwarded-clock registers and their clock net are counted for the first time, at
  twice the clock rate.

### What is still missing for a section-7 statement

1. **I/O constraints.** Section 5 fixes no input or output delays. 133 endpoints are unconstrained, and
   input-to-register paths are not timed at all, among them `rx_a`/`rx_b` through `lane_rx_des` into the
   FIFO `mem` bits and `tx_data` into `lane_tx_ser`. Until that is a spec decision with recorded values,
   the serializer boundary of section 4 is outside the measurement.
2. **Forwarded-clock assumptions.** `rx_clk` carries no uncertainty and no transition here, because
   section 5 specifies the supplied clock only and klt 0.10.0 applies both to the primary clock.
3. **Propagation.** Both clocks are ideal: the `clk` tree's insertion delay is not propagated, and
   `rx_clk` has no tree in this DEF.

The rate row stays open and `5.digital` is not re-cited. The forwarded-clock write side is 0.36 ns short
at tt, 0.68 ns at ss and 0.22 ns at ff, in a domain the P&R never constrained. Core-clock setup misses
by 0.02616 ns at tt (1 endpoint) and 0.16326 ns at ss (156 endpoints), and passes at ff.

## Issue #456: the forwarded clock declared to place-and-route (2026-12-25)

> **Addendum (#467):** both routes were re-run at the klt 0.10.12 pin as `slice.two_clock.r2.record.json`.
> The control reproduces the committed route and the figures below row for row; the `two_clock` route came
> out slightly different (wirelength 13371 um, worst forwarded-clock setup -0.093 / -0.27193 / -0.01166 ns),
> with the same conclusion. The #467 section carries r2's tables; everything below is r1's (klt 0.10.0).

The #436 record could not say whether the design misses the target or the router was never asked to meet
it. This record routes the slice twice in scratch and times both routes the same way. **Both still fail
setup at every corner.** Nothing under `layout/`, the manifests or the spec changed, neither route is
adopted, and the rate row stays open.

| File | Role |
|---|---|
| `two_clock.py` | `route` runs both place-and-route jobs from `layout/pnr/regen.py`'s staging, `record` times them, `check` refuses a bad entry |
| `slice.two_clock.record.json` | Both routes: request, tool versions, netlist hash, constraint script, output hashes, `clock_roots`, census and every violating endpoint |
| `test_two_clock_record.py` | The `check.sh` gate, with the negative controls |

    python3 -I sta/two_clock.py route --work <new dir>    # needs openroad and yosys
    python3 -I sta/two_clock.py record --work <same dir> --record <new path>    # needs openroad
    python3 -I sta/two_clock.py check

### The two routes

| | `control` | `two_clock` |
|---|---|---|
| Place-and-route constraints | committed `layout/pnr/slice.pnr.json`: `clk` alone, 0.5 ns | `clk` and `rx_clk`, 0.25 ns each, asynchronous groups |
| Netlist (prepared), floorplan, power grid, seed | committed | the same |
| `clock_roots` (registers) | `clk` (163) | `clk` (163), `rx_clk` (528) |
| `rx_clk` tree | none: 528 registers on the port net | 74 `BUFx3`, every register 3 buffers deep |
| `clk` tree | 17 `BUFx3`, 2 deep | 17 `BUFx3`, 2 deep |
| Core / die area (um2) | 912.241 / 1052.9 | 912.241 / 1052.9 |
| Utilization (%) / wirelength (um) | 40.47 / 12955 | 42.87 / 13375 |
| Route DRC (router's count) / antenna | 0 / 0 | 0 / 0 |

Both used klt 0.10.0, OpenROAD `26Q3-1510-g6cb3f2b704` and KLayout 0.30.14 (the committed route recorded
0.30.12). The control's DEF (`f9e5ad11...`), netlist and SPEF (`97fe8374...`) are **byte-identical** to the
committed files, so its per-domain census is the #436 record's, row for row. klt 0.10.0 does not echo
`clock_groups` in the place-and-route report; the grouping is shown by the recorded request and the
generated `set_clock_groups -asynchronous` line. Place-and-route applied no clock uncertainty in either run.

### Timing

Both routes are timed with `slice.sta.target.json`'s constraints (`clk` and `rx_clk` at 0.25 ns,
asynchronous; 12.5 / 5 ps uncertainty and 20 ps transition on `clk` only) over the same Liberty decks.
Register census in both: 528 `rx_clk`, 163 `clk`.

| Route | Corner | Setup violators `clk` / `rx_clk` | Worst setup slack (ns) `clk` / `rx_clk` | Worst hold slack (ns) `clk` / `rx_clk` | Hold violators | TNS (ns) |
|---|---|---|---|---|---|---|
| `control` | tt | 1 / 520 | -0.02616 / -0.36202 | +0.04728 / +0.04707 | 0 | -128.347 |
| `control` | ss | 156 / 520 | -0.16326 / -0.68361 | +0.07109 / +0.06799 | 0 | -273.41 |
| `control` | ff | 0 / 520 | +0.04055 / -0.21882 | +0.03057 / +0.03125 | 0 | -70.0447 |
| `two_clock` | tt | 0 / 520 | +0.02750 / -0.09511 | +0.04691 / +0.04684 | 0 | -46.1652 |
| `two_clock` | ss | 156 / 520 | -0.08643 / -0.27176 | +0.07052 / +0.06761 | 0 | -135.78 |
| `two_clock` | ff | 0 / 504 | +0.08028 / -0.01172 | +0.03034 / +0.03109 | 0 | -3.4447 |

**The two routes differ in two things**: `rx_clk` is declared, and the `clk` period is 0.25 ns instead of
0.5 ns. No run here separates them, so no difference in either domain is attributed to the `rx_clk`
declaration alone.

### What remains

- **Forwarded clock: the write-enable cone still fails when constrained.** The endpoints are the same
  classes as before (512 `mem` bits, 7 write-pointer bits, `overflow`; 502 and 2 at ff). Every listed row
  is now launched from write-pointer bit `u_cdc/_4419_` or `u_cdc/_4421_`. Worst paths, with the logic
  stages between the launching and capturing flops:

  | Corner | Path | Arrival (ns) | Stages (of which buffers) |
  |---|---|---|---|
  | tt | `u_cdc/_4421_/QN -> u_cdc/_4393_/D` (`mem`) | 0.324 | 8 (2) |
  | ss | `u_cdc/_4419_/QN -> u_cdc/_4421_/D` (pointer) | 0.480 | 9 (3) |
  | ff | `u_cdc/_4419_/QN -> u_cdc/_4520_/D` (`mem`) | 0.247 | 8 (2) |

  Each has 6 logic gates. The per-pin delays are in the record. The launching flop and the buffers count
  against the same 0.25 ns as the gates. This is evidence for considering an RTL change to the write-enable
  path; it does not show that no placement or constraint setting could close it.
- **Core clock:** passes at tt and ff. At ss 156 endpoints still fail (worst -0.08643 ns, the `empty`
  self-loop `u_cdc/_4687_`): 92 in `u_cdc` and 64 `lane_tx_ser` pins.
- **Still untimed: the unconstrained I/O paths.** Section 5 fixes no input or output delay, so none is set.
  133 endpoints stay unconstrained (the 132 output ports and `_07_/D`), and input-to-register paths are not
  timed, among them `rx_a`/`rx_b` into the FIFO `mem` bits and `tx_data` into `lane_tx_ser`.
- **Ideal clocks.** Neither tree's insertion delay or skew is propagated, including the new `rx_clk` tree,
  and `rx_clk` carries no uncertainty or transition. The `rx_clk` slacks above include none of these.
- The `two_clock` SPEF annotates 2,907 of 2,907 design nets, with 57 floating clock-load drivers reported
  (15 in the control).

## Issue #467: the routed records re-taken at the klt 0.10.12 pin, and the post-route SDF's clock mode (2026-12-27)

`layout/pnr/regen.py` was re-run at the pinned klt 0.10.12 (#417): the routed DEF, netlist and GDS
reproduce byte for byte, the SPEF but for its `*VERSION` header (`0.10.0` -> `0.10.12`,
`97fe8374...` -> `ed0d5570...`), and the post-route SDF changed. The three records that bind the
committed SPEF or SDF were therefore re-taken; nothing in the design, the P&R request or the spec
changed, and **every timing figure below equals its predecessor's at every reported digit.**

| File | Role |
|---|---|
| `slice.sta.routed.r6.report.json` | The 0.5 ns corner sweep (r5's successor) over the regenerated SPEF, klt 0.10.12 |
| `slice.sta.target.r2.report.json` | The #436 target-clock record (r1's successor) over the regenerated SPEF, klt 0.10.12 |
| `slice.two_clock.r2.record.json` | The #456 two-route record (r1's successor), both routes re-run at the pin |
| `evidence/sdf-clock-mode.r1.json`, `evidence/sdf-clock-mode/` | The clock-mode comparison behind the SDF change, with its eight `klt sta` reports |
| `../layout/pnr/sdf_clock_mode.py` | Writes that record from a run directory; `check` is the `check.sh` gate |

    KLT=<pinned klt> python3 -I sta/regen_target.py --report slice.sta.target.r3.report.json   # a new measurement; needs openroad
    python3 -I sta/regen_target.py --check                                                   # klt's own drift check against r2
    python3 -I layout/pnr/sdf_clock_mode.py check

- **`slice.sta.routed.r6.report.json`** (`klt sta slice.sta.routed.json`, ideal clock, 0.5 ns P&R
  constraint, tt/ss/ff): setup slack +0.23909 / +0.09814 / +0.30241 ns, hold +0.05195 / +0.07528 /
  +0.03478 ns, **0 / 0 violations** at every corner, Fmax 3832.79 / 2488.45 / 5061.0 MHz, power
  0.6522 / 0.5131 / 0.8403 mW -- equal to r5. `spef_annotation.annotation_complete: true` (2,714 of
  2,714 design nets, 0 partially unannotated driver pins, 15 floating clock-load drivers). The
  per-corner Liberty deck hashes equal r5's, so `klt sta` times this DEF and these parasitics the
  same at 0.10.12 as at 0.10.0; the record differs from r5 in its SPEF hash, its provenance (klt
  0.10.12, KLayout module 0.30.14) and two additive `*_register_net` fields on each reported path.
  The 0.5 ns constraint is still the P&R constraint, not the section 2 clock, and clock uncertainty
  remains unapplied (klayout-tools#4240); the rate row stays open.
- **`slice.sta.target.r2.report.json`** (`regen_target.py`, same request as #436): 521 / 676 / 520
  setup violators at tt / ss / ff (520 of them `rx_clk` at every corner; 1 / 156 / 0 `clk`), worst setup
  slack -0.36202 / -0.68361 / -0.21882 ns, hold 0 violators with +0.04707 / +0.06799 / +0.03057 ns
  on `rx_clk`, TNS -128.347 / -273.41 / -70.0447 ns, Fmax 3621.09 / 2419.8 / 4774.36 MHz, power
  3.9272 / 3.0883 / 5.0339 mW -- every violating row (slack, startpoint, endpoint), worst path and
  per-stage delay equal to r1's. `regen_target.py` and `target_census.py` now default to r2;
  `test_target_record.py` checks r2 against routed r6. r1 stays as history.
- **`slice.two_clock.r2.record.json`** (the #456 record, both routes re-run at the pin; `two_clock.py`
  defaults to r2 and r1 stays as history). The control reproduces the committed route (DEF, netlist and
  SPEF hashes equal the committed files') and times identically to r1 and to target r2: 1 / 156 / 0 `clk`
  and 520 `rx_clk` setup violators at tt / ss / ff, worst -0.36202 / -0.68361 / -0.21882 ns. Its
  place-and-route in-flow figures moved with the propagated clock (setup 0.24328 -> 0.23863 ns), as the
  committed report's did. The `two_clock` route is a different route from r1's -- same trees (17 `clk`
  buffers two deep, 74 `BUFx3` for `rx_clk` three deep; 163 / 528 registers), wirelength 13375 -> 13371 um,
  utilization 42.8702 -> 42.9181 %, in-flow setup -0.09141 -> -0.09262 ns (520 violators), hold 0.0467 ->
  0.04249 ns, power 5.0969 -> 4.9548 mW -- and its target-clock timing moved with it:

  | Route `two_clock`, r2 | Corner | Setup violators `clk` / `rx_clk` | Worst setup slack (ns) `clk` / `rx_clk` | Worst hold slack (ns) `clk` / `rx_clk` | TNS (ns) | Fmax (MHz) | Power (mW) |
  |---|---|---|---|---|---|---|---|
  | | tt | 0 / 520 | +0.02746 / -0.093 | +0.04691 / +0.04684 | -45.5405 | 4493.5 | 5.1067 |
  | | ss | 156 / 520 | -0.08649 / -0.27193 | +0.07052 / +0.06761 | -135.297 | 2971.84 | 3.9942 |
  | | ff | 0 / 504 | +0.08025 / -0.01166 | +0.03034 / +0.03109 | -3.44813 | 5891.01 | 6.5869 |

  Worst forwarded-clock paths (arrival, logic stages of which buffers): tt `u_cdc/_4419_/QN ->
  u_cdc/_4421_/D` (pointer), 0.2374 ns, 9 (3); ss the same path, 0.3628 ns, 9 (3); ff
  `u_cdc/_4419_/QN -> u_cdc/_4515_/D` (`mem`), 0.1903 ns, 8 (2). Each has 6 gates. The SPEF annotates
  2,910 of 2,910 design nets (r1: 2,907), 57 floating clock-load drivers. **The #456 conclusion stands: the
  forwarded clock still fails setup at every corner when it is constrained, by less than the control, and
  core-clock ss still fails.** Timing used ideal clocks, as r1 did.

### Why the post-route SDF changed: propagated clocks, measured

The SDF klt 0.10.12 writes for this stream differs from the 0.10.0 one in 6,823 of its 23,012
`IOPATH` and `TIMINGCHECK` entries: 4,183 `IOPATH` entries (163 of them the `clk`-domain flops'
`CLK -> QN` arcs, typ +8.46 to +9.07 ps; the other 4,020 by under 0.5 ps) and 2,640 `TIMINGCHECK`
entries (every `SETUP`, `HOLD`, `REMOVAL` and `RECOVERY` of those flops, by up to 13.19 ps at typ).
The cause is klayout-tools#10681 (first in v0.10.11): after `cts` builds a tree, klt declares the
later sessions' clocks propagated (`set_propagated_clock`), and `write_sdf` runs in the
`post_route_spef` session. 0.10.0 left that session's clocks ideal.

That attribution is a measurement, not a reading of the changelog (`evidence/sdf-clock-mode.r1.json`).
One engine (OpenROAD `26Q3-1510-g6cb3f2b704`), one DEF, one SPEF and one Liberty per corner were
timed by `klt sta` 0.10.12 in def mode with `sdf: true`, twice per corner, differing only in
`constraints.propagated_clock`:

- **Ideal clock -> the 0.10.0 file.** The ideal-clock SDF at tt reproduces every one of the 23,012
  `IOPATH` and `TIMINGCHECK` entries of the 0.10.0 SDF (`4d468af8...`), with the Liberty the P&R
  session itself loaded (`tt_pnr`: `regen.py`'s staged merge).
- **Propagated clock -> the 0.10.12 file.** The propagated-clock SDF at tt reproduces every entry of
  the regenerated, committed `layout/slice_routed.sdf` (`7721bef8...`).
- **The toggle moves only what the tree touches.** Of the 691 flops, the 163 on the routed `clk`
  tree move; the 512 `DFFHQNx1` (`rx_clk` domain, no tree behind them in this DEF) are identical in
  both modes at every corner, and so is every `WIDTH`. The 4,020 sub-0.5 ps `IOPATH` entries are the
  cells those flops' outputs feed: their input slews move by fractions of a picosecond (the
  `u_cdc/_4687_` QN slew below: 0.0698 -> 0.0699 ns).

The mechanism, from OpenSTA's own path report on `u_cdc/_4687_` at tt (`report_checks -format
full_clock_expanded`): with an ideal clock the CLK pin carries a **0.0000 ns** transition and a
0.0856 ns clock-to-Q delay against a 0.0222 ns library setup time; propagated, the pin sees the
routed tree (`clkbuf_0_clk` -> `clkbuf_4_14_0_clk`, two `BUFx3`): a 0.0310 ns late transition and
0.0634 ns of insertion on the launching edge, a 0.0237 ns early transition and 0.0545 ns on the
capturing one (0.0089 ns of clock reconvergence pessimism between them), a 0.0955 ns clock-to-Q
delay and a 0.0174 ns setup time. So the clock-to-Q arcs lengthen, the
CLK-referenced checks take the values the Liberty constraint tables give at the tree's transition
(setup shorter, hold longer, here), and their min/typ/max members stop being equal: 2,854 of the
6,652 `TIMINGCHECK` triplets had three equal members at 0.10.0 and 1,542 do at 0.10.12, because the
early and late slews through the tree differ where the ideal clock gave one.

Clock-to-Q and timing checks across corners, typ, median [min .. max] in ps, for the 179
`DFFASRHQNx1` instances (163 on `clk`, 16 on `rx_clk`; the latter do not move), ideal -> propagated:

| Corner | `CLK -> QN` rise | `CLK -> QN` fall | `SETUP` posedge | `SETUP` negedge | `HOLD` posedge | `HOLD` negedge | Max tree latency (ns) |
|---|---|---|---|---|---|---|---|
| tt | 47.85 -> 56.43 [46.26..95.80 -> 47.31..104.44] | 49.16 -> 58.72 | 20.61 -> 13.06 | 8.66 -> 0.89 | -5.11 -> -2.56 | 8.83 -> 16.13 | 0.0637 |
| ss | 70.60 -> 84.62 [68.26..142.28 -> 69.76..156.36] | 75.83 -> 91.50 | 35.70 -> 21.34 | 13.12 -> -0.69 | -11.33 -> -5.34 | 14.25 -> 25.15 | 0.0952 |
| ff | 34.46 -> 40.09 [33.28..69.87 -> 34.10..75.59] | 34.25 -> 40.59 | 14.94 -> 10.40 | 6.04 -> 1.38 | -6.47 -> -1.61 | 8.90 -> 13.22 | 0.0462 |

The same runs as STA, at the 0.5 ns constraint (0 setup and 0 hold violations in every mode and
corner):

| Corner | Worst setup slack, ideal -> propagated (ns) | Worst hold slack (ns) | Fmax (MHz) | Power (mW) |
|---|---|---|---|---|
| tt | +0.23909 -> +0.23390 | +0.05195 -> +0.05005 | 3832.79 -> 3758.0 | 0.6522 -> 0.635 |
| ss | +0.09814 -> +0.09618 | +0.07528 -> +0.07324 | 2488.45 -> 2476.32 | 0.5131 -> 0.4998 |
| ff | +0.30241 -> +0.30194 | +0.03478 -> +0.03447 | 5061.0 -> 5049.09 | 0.8403 -> 0.8228 |

What this does and does not settle:

- **The committed SDF is accepted as the pin's output.** Every value in it is reproduced by the
  engine from the committed inputs, and the difference from the 0.10.0 file is fully accounted for
  by the clock mode. The propagated-clock SDF is the more faithful simulator input of the two: it
  carries the tree's insertion delay and slews, which the ideal one zeroes.
- **The committed STA records are unchanged in substance.** `klt sta` declares ideal clocks in both
  its records and the comparison above (`clock_mode: ideal`), as it did at 0.10.0, so routed r6 and
  target r2 equal r5 and r1. Propagated clocks would move the 0.5 ns sweep's worst setup slack by
  -5.2 / -2.0 / -0.5 ps and hold by -1.9 / -2.0 / -0.3 ps at tt / ss / ff, without creating a
  violation. The P&R report's own in-flow figures did move, because its `route`, corner-sweep and
  `spef_sta` sessions now time propagated clocks: setup 0.24328 -> 0.23863 ns, hold 0.05125 ->
  0.04949 ns, Fmax 3895.33 -> 3826.02 MHz, power 0.645 -> 0.6279 mW, clock skew 0.00948 -> 0.00597 ns
  (`layout/README.md`). None of these closes or opens the rate row: 0.5 ns is not the section 2
  clock and the target-clock record still fails.
- **Not measured here:** a propagated-clock timing of the 0.25 ns target record, and what the
  `min` and `max` members of a single-corner `IOPATH` triplet mean to OpenSTA's writer (the 0.10.0
  and 0.10.12 files carry the same small early/late spread on them; klayout-tools#11545 asks the
  tool for that statement).

## Issue #477: registered full flag and one-hot write select (opt-in variant)

`rtl/variants/rx_cdc_fifo_wreg.v` replaces the write side of `rx_cdc_fifo` only:

- **Full detection** moves into a flop, `full_q`, formed one cycle ahead from the first synchronizer
  stage. It equals the default's `full` on every `rx_clk` cycle. The second stage is no longer a register.
- **Write selection** is a replicated one-hot register, `wsel`, and is the whole memory write enable. A
  word offered to a full FIFO is written into the slot at the write pointer, which is always free (at most
  seven entries are occupied) and is never read, because the pointer does not advance.

Default sources, `design/netlist/slice_asap7.v`, `layout/`, signoff and the target are unchanged.

### Function

    uvx --from cocotb==2.1.0 python verification/rx_cdc_fifo_bench.py

Needs Icarus (13.0 here). It runs `verification/test_rx_cdc_fifo.py` (6 tests) on both FIFOs and the
`verification/test_slice.py` loopbacks (faster, slower, close clock) at `N` = 16 and 8 on both. All pass.
The FIFO tests drive each clock edge singly against a reference model that predicts `rvalid`, `rdata` and
`overflow` after every edge, with distinct words. Both configurations report the same figures:

| Figure | default | wreg |
|---|---|---|
| Writes accepted from reset with no reads | 7 | 7 |
| Read latency, `clk` edges from the accepting `rx_clk` edge to `rvalid` | 3 | 3 |
| `rx_clk` edges, from the read that frees a full FIFO, to the first accept | 3 | 3 |
| Writes rejected after a drain with `rx_clk` paused | 2 | 2 |
| Random asynchronous traffic: accepted / emerged / rejected | 7339 / 7339 / 4718 | 7339 / 7339 / 4718 |

There is no difference to explain. The two rejected words after a paused drain are a property of the
default: the read pointer crosses on `rx_clk` edges, so a stopped forwarded clock does not see the drain.
This is RTL simulation; no gate-level or SDF simulation of the variant was run.

### Reproduction, tools and identities

    python3 -I sta/wreg_experiment.py route  --work <new dir>
    python3 -I sta/wreg_experiment.py record --work <same dir> --record sta/slice.wreg.r2.record.json
    python3 -I sta/wreg_experiment.py check

klt 0.10.12 (`uvx`), Yosys 0.67+post, OpenROAD 26Q3-1510-g6cb3f2b704, KLayout 0.30.14, lambdapdk v0.2.17
RVT. The record holds the synthesis and place-and-route requests, source hashes, netlist, Liberty, DEF,
SPEF and routed-netlist hashes, seed and constraints for both sides.

**Comparison differences.** The two sides differ in one synthesis source file, and in everything that
follows from it (netlist, placement, clock trees). Floorplan method, power grid, seed, P&R request and timing
constraints are equal. The default side synthesizes byte-for-byte to the committed netlist and routes to the
same DEF, SPEF and netlist hashes as the `two_clock` route of r2. As in r2, `rx_clk` carries no uncertainty
or transition, clocks are ideal in `klt sta`, and each side is one seed: placement variation was not sampled.

### Timing

Hold passes on both clocks, at every corner, on both sides (0 violations).

| Corner | Clock | Setup violators, default -> wreg | Worst setup (ns) | Worst hold (ns) |
|---|---|---|---|---|
| tt | `rx_clk` | 520 -> 0 | -0.09300 -> +0.04225 | +0.04684 -> +0.04911 |
| tt | `clk` | 0 -> 0 | +0.02746 -> +0.03468 | +0.04691 -> +0.04721 |
| ss | `rx_clk` | 520 -> 542 | -0.27193 -> -0.06286 | +0.06761 -> +0.07191 |
| ss | `clk` | 156 -> 136 | -0.08649 -> -0.07233 | +0.07052 -> +0.07100 |
| ff | `rx_clk` | 504 -> 0 | -0.01166 -> +0.10005 | +0.03109 -> +0.03316 |
| ff | `clk` | 0 -> 0 | +0.08025 -> +0.08640 | +0.03034 -> +0.03053 |

The ss `rx_clk` count rises because the variant has 22 more `rx_clk` flops (550 against 528) and all the
memory bits still miss, by much less.

Worst `rx_clk` path per endpoint class (`rx_clk_class_paths` in the record; OpenSTA on klt's own timing
deck). Gates are cells between the launching flop and the capturing D pin, buffers included:

| Class | Side | Slack tt / ss / ff (ns) | Gates (tt) | Path (tt) |
|---|---|---|---|---|
| memory (512) | default | -0.09270 / -0.26368 / -0.01166 | 8 | write pointer `_4419_` -> XOR2, NOR3, NOR3, OAI311, BUF, OR2, BUF, AOI21 -> `_4515_` |
| memory (512) | wreg | +0.05696 / -0.03865 / +0.10516 | 4 | `wsel` `_4492_` -> NOR2, BUFx24, NAND2, OAI21 -> `_4476_` |
| write control | default (8) | -0.09300 / -0.27194 / -0.00896 | 9 | write pointer `_4419_` -> compare, buffers and gates -> pointer `_4421_` |
| write control | wreg (34) | +0.04225 / -0.06286 / +0.10005 | 4 | tt/ss: `full_q` `_4724_` -> HB1, OA21, AOI21, OAI21 -> `_4275_`; ff: `full_q` back to itself through the compare |

The default's memory and pointer paths share their first three gates, the start of the 4-bit full compare.
In the variant no memory path contains the compare: the enable comes straight from `wsel`. The write-control
paths that limit tt and ss are `full_q` gating the pointer and select advance, not the compare that feeds
`full_q` (which limits ff only). The worst `clk` path (ss) is a read-side path, `empty` `_4719_` -> `_4289_`,
in logic whose RTL is unchanged.

Other routed figures, default -> wreg: cells at synthesis 2747 -> 2779, synthesis area 368.10 -> 366.03 um2,
wirelength 13371 -> 11374 um, `rx_clk` tree buffers 74 -> 81, router DRC violations 0 -> 0. klt's vectorless
power estimate is 4.955 -> 4.936 mW; it does not model the extra memory toggling of rejected writes. No
signoff DRC or LVS was run on the variant.

### Recommendation

**Adopt, as a separate change.** Behaviour is identical at the ports in every case tested, `rx_clk` setup
improves by 0.135 / 0.209 / 0.112 ns at tt / ss / ff, and tt and ff have no setup violation on either clock.
It does **not** close 16 GT/s: ss still fails `rx_clk` by 0.063 ns and `clk` by 0.072 ns. Adoption means a
new netlist, route, DRC, LVS, SDF, STA records and re-attested signoff evidence, none of which is done here.
One point for that review: `full_q` samples logic fed by the first synchronizer stage `rgray_w1`, so a
metastable sample has one `rx_clk` period less that logic to resolve, not a whole period. Exactly one flop
takes it, the same structure the read side's `empty` already uses (decision 0009).
