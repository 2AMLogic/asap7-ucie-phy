# r10 pre-route digital STA record: the `empty` flag in its own module (measured, not adopted)

Issue #72, operator ruling of 2026-12-06 (option a: restructure the `empty` self-loop again, no
latency or interface change, as a new appended STA record). `sta/slice.sta.r10.report.json` is
appended beside r1-r9, which are not edited. Pre-route, `geometry_source: "netlist_estimate"`, no
wire load, no clock uncertainty, `rx_clk` undeclared (same limits as `sta/README.md`). **The
flag's own loop now passes at every corner, but ss still fails setup on paths the ruling's lever
does not touch; tt and ff pass. 5.digital stays `unmet` (`check_failed`).** Period (0.25 ns),
`constraints.abc_constr`, `dont_use`, constraints and waivers are unchanged. Per the ruling, no
further lever was tried.

Tool: klt 0.9.2, the CI pin in `.github/klt-version` (`provenance.klt_git_commit`
`046ba74652fc096bd97071fc3237f7159dd40183`, OpenROAD `26Q3-1510-g6cb3f2b704`), the same tool as
r9, so r9 -> r10 is the RTL change alone.

## 1. Trace of the r9 ss worst path (done before the RTL change)

r9 ss worst setup path: `u_cdc/_4681_/QN` -> `u_cdc/_4681_/D`, read from the r9 netlist
(`design/netlist/slice_asap7.v` on `main` at `257bb07`) as the
`empty` flop (`DFFASRHQNx1`, `D(empty_n)`, `SETN(rrst_n)`). ABC folded the RTL's
`empty ? eq_hold : eq_adv` select into the two compares. For each pointer bit `i` it builds
`empty ? rgray[i] : rgray_nx[i]` with an AOI21 or OAI21. The flag reaches each of those
gates through two branches. Buffer HB1xp67 `_2364_` drives `_1173_` from `_0565_`, and
inverter INVxp33 `_2704_` drives `_1444_` from `_0565_`. The compare combines the selected
bit with `wgray_r1[i]`.

| Bit | Flag branch to A2 | Flag branch to B | Select gate | Compare |
|---|---|---|---|---|
| 0 | `_1173_` | `_0565_` -> NOR2xp33 `_2694_` -> `_1434_` | AOI21xp33 `_2695_` | XNOR2xp5 `_2696_` |
| 1 | `_1173_` | `_0565_` -> NOR2xp33 `_2698_` -> `_1438_` | AOI21xp33 `_2699_` | XOR2xp5 `_2700_` |
| 2 | `_1444_` | `_1444_` -> NOR2xp33 `_2705_` -> `_1445_` | AOI21xp33 `_2706_` | XOR2xp5 `_2707_` |
| 3 | `_1173_` | `_0565_` -> NAND2xp33 `_2701_` -> `_1441_` | OAI21xp33 `_2702_` | XOR2xp5 `_2703_` |

NOR4xp25 `_2708_` combines the four mismatch bits into `empty_n`. OpenSTA reports the bit 2
branch through B as the r9 ss worst path at -0.09690 ns. Within `u_cdc`, it runs
`_4681_/QN` -> INVxp33 `_2704_` -> NOR2xp33 `_2705_` -> AOI21xp33 `_2706_` ->
XOR2xp5 `_2707_` -> NOR4xp25 `_2708_` -> `_4681_/D`.

## 2. Change (no latency or interface change), and why it is not adopted

`rtl/rx_cdc_empty_flag.v` (new) holds the registered flag and its next-state select
`flag ? eq_hold : eq_adv`. `klt synthesize` maps every module separately, so inside that
boundary the flag drives only its own select and the loop is flop -> NAND2xp33 -> OAI21xp5 ->
flop, the two cells a 2:1 select needs in this library (it has no mux cell). The two compares
stay in the FIFO and enter as ports.

`rx_cdc_fifo.v` reaches that module only with its new `FLAGMOD` parameter. **The committed
default is 0 and the committed netlist is unchanged**: with `FLAGMOD = 0` the synthesis is
byte-identical to r9's (`design/synth/regen.py --check` exits 0), so the routed-layout evidence
on `main` stays bound to the netlist in the tree. r10 is the `FLAGMOD = 1` synthesis, as r6 was
the `RPIPE = 1` one. To reproduce it, set the `FLAGMOD` default to 1, run `design/synth/regen.py`
(the netlist hashes to `sha256:07f6adb97948c8c91eae890829bc7963a6fa05784be1b1013139c5ce7d7caaeb`)
and `sta/regen.py --report <name>`, then restore the default.

- Cocotb at widths 16 and 8 (`verification/run.sh`, seed 20261023): 6 of 6 pass with
  `FLAGMOD = 0` and with `FLAGMOD = 1`, the same 4955 words checked as r4 and r5.
- Flattening the 16-lane `slice` with Yosys (`hierarchy -top slice; flatten -noscopeinfo; stat`)
  counts 2,744 cells in r9 and 2,864 in r10, including 691 flops in each. The r10 netlist has
  zero instances of the 27 `constraints.dont_use` masters.
- `design/synth/slice.synth.json` and the two `klt functional-verification` requests list the
  new source file; no constraint in the request changed.

| Corner | `timing_status` | Worst setup (ns), r9 -> r10 | Setup violations | Worst hold (ns), r9 -> r10 | Hold violations | `fmax_mhz`, r9 -> r10 |
|---|---|---|---|---|---|---|
| tt | constrained | +0.02954 -> +0.03962 | 0 -> 0 | 0.05125 -> 0.05625 | 0 -> 0 | 4535.92 -> 4753.41 |
| ss | constrained | -0.0969 -> **-0.06944** | 156 -> 156 | 0.0742 -> 0.08135 | 0 -> 0 | 2882.67 -> 3130.46 |
| ff | constrained | +0.08471 -> +0.09540 | 0 -> 0 | 0.03431 -> 0.03821 | 0 -> 0 | 6049.89 -> 6468.1 |

Power 0.8604 / 0.6802 / 1.1015 mW (r9: 0.8452 / 0.6682 / 1.082).

The flag's own loop, `u_cdc/g_flag_module.u_empty_flag/_09_/QN` ->
`u_cdc/g_flag_module.u_empty_flag/_09_/D`, at ss: QN 0.0794 ns -> NAND2xp33 0.0215 ->
OAI21xp5 0.0182 -> D, setup 0.0390: **+0.0919 ns** (r9: -0.0969). tt +0.1418, ff +0.1747. It is
the worst hold path at every corner and is no longer a setup limiter at any corner.

## 3. What still fails at ss

New ss worst setup path: `u_cdc/g_flag_module.u_empty_flag/_09_/QN` -> `u_cdc/_4295_/D`,
-0.06944 ns, a read-pointer flop's enable: QN -> INVxp67 (the module's `empty` output, fanout 9)
-> INVx1 -> NAND2xp33 -> O2A1O1Ixp33 -> AOI21xp5 -> D.

The 156 negative ss endpoints, r9 against r10. Counts and per-class worst slacks come from
OpenROAD on the `FLAGMOD = 1` netlist with the constraints of `klt sta`'s own script plus
`find_timing_paths`; that run reproduces the record's worst slack and violation count at every
corner. The record itself carries only the worst path and the count.

| Class of path | r9 worst (ns), endpoints | r10 worst (ns), endpoints | In `rx_cdc_fifo`? |
|---|---|---|---|
| the flag's own loop | -0.09690, 1 | +0.0919, 0 | yes, the ruled lever |
| flag -> pointer, `rsel` and `rvalid` enables (fan-out) | -0.08356, 24 | -0.06944, 26 | yes |
| `rsel` flop -> `rdata` flop, the read mux (HB1xp67 -> NOR2xp33 -> OR4x1) | -0.06013, 64 | -0.05435, 64 | yes |
| compare input -> select (XOR2xp5 -> NOR4xp25 -> INVxp33 -> OAI21xp5) | not negative | -0.01719, 1 | yes, introduced by the boundary |
| `accept = tx_valid & tx_ready` -> `lane_tx_ser` loads (one AND2x2, fanout 65) | -0.05852, 64 | -0.05852, 64 | no, `slice.v` |
| `accept` -> top-level `_08_/D` (forwarded-clock enable register) | -0.02888, 1 | -0.02888, 1 | no, `slice.v` |
| other CDC FIFO paths | -0.01646, 2 | not negative | yes |

The 65-load `accept` net feeds 64 failing serializer endpoints and one failing top-level
endpoint at `_08_/D`, which registers the forwarded-clock enable. In the FIFO, the flag
loop and two other paths leave the list, while two more flag fan-out endpoints and one
compare-to-select endpoint enter. The total stays at 156.

## 4. Trials made while choosing the recorded form (not committed records)

Same flow, only the named change: klt 0.9.2 through `design/synth/regen.py` in a scratch copy of
`rtl/`, `design/` and `sta/`, then the OpenROAD run of section 3. Single runs; differences of a
few picoseconds are inside run-to-run structure noise.

| Variant | tt | ss | ff | ss endpoints | flag loop at ss |
|---|---|---|---|---|---|
| r9 as committed (`FLAGMOD = 0`) | +0.02954 | -0.09690 | +0.08471 | 156 | -0.0969 |
| `(* keep *)` on `eq_hold` and `eq_adv` | +0.02954 | -0.09690 | +0.08471 | 156 | -0.0969 (same slacks; the kept nets are tapped off the folded logic) |
| `(* keep *)` replica flop for the select | +0.02654 | -0.08785 | +0.08377 | 157 | -0.0743 (replica merged: the netlist has `assign empty_c = empty`) |
| 2:1 select in a module, flag left in the FIFO | +0.04273 | -0.06238 | +0.09475 | 157 | -0.0135 (the FIFO's fan-out buffer and an inverter sit in front of the select port) |
| both of the above | +0.04301 | -0.06072 | +0.09475 | 157 | -0.0135 |
| both compares in modules, select left in the FIFO | +0.03487 | -0.07247 | +0.08903 | 155 | -0.0670 (two HB1xp67 levels in front of the select) |
| flag and select in a module, instantiated directly | +0.03962 | -0.06944 | +0.09540 | 156 | +0.0919 (2,499 standard-cell instances counted once per Verilog module definition, with the same slacks as the recorded form to every reported digit) |
| `FLAGMOD = 1` as committed (recorded, r10) | +0.03962 | -0.06944 | +0.09540 | 156 | +0.0919 |
| the module instantiated once per consumer group | +0.04105 | -0.07098 | +0.09540 | 160 | +0.0887 (four copies load each compare output four times: compare -> flag -0.0562) |

## 5. What this does not establish

- ss is -0.06944 ns, so not every corner is non-negative and 5.digital's digital row is not
  claimed. `manifests/asap7-ucie-phy.json` still cites `sta/slice.sta.r5.report.json` there.
- Closing ss needs more than this lever. The remaining classes are each a different structure
  (the `accept` fan-out in `slice.v`, the read mux, the flag's fan-out tree); none was tried here.
- The restructure is not adopted. It does not close ss, and adopting it replaces the committed
  netlist, which invalidates the routed-layout evidence (P&R report, routed STA, routed-slice
  LVS, lane column) until a #287-style re-take; `layout/pnr/regen.py --check-input`, `check.sh`
  and T1 items 8 and 10 all fail on that drift. With `FLAGMOD = 0` the committed netlist is
  still r9's and none of that is disturbed. Adopting it later is one parameter, one synthesis
  and that re-take.
- Same coverage limits as r1-r9: unclocked `wclk` registers and unconstrained endpoints
  (klayout-tools#4241), no clock uncertainty (klayout-tools#4240), so every slack is optimistic.
