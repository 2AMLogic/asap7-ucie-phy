# r11 pre-route digital STA record: per-lane `accept` copies with `FLAGMOD = 1`, measured, not adopted

Issue #72. The 2026-12-09 auto-selection under `--yolo` (option a, reversible, not an attended
operator ruling) chose to fix the 65-load `accept` fan-out in `slice.v` with no interface or latency
change, and to take `FLAGMOD = 1` with it. The 2026-12-10 disposition (option `a`, also auto-selected)
records it as **measured, not adopted**, the r10 precedent: the defaults stay `FLAGMOD = 0` and
`ACCEPT_COPIES = 0`, and the committed netlist is unchanged. `sta/slice.sta.r11.report.json` is appended beside r1-r10, which
are not edited. It describes a synthesis with `FLAGMOD = 1` and `ACCEPT_COPIES = 16` set temporarily
as defaults; its input hash is that netlist's, not the committed one's. Pre-route, `geometry_source: "netlist_estimate"`, no wire load, no clock uncertainty,
`rx_clk` undeclared (same limits as `sta/README.md`). **ss still fails setup, so 5.digital stays
`unmet` and is not re-cited. Per the stop condition in the issue no further lever was tried.**
Period (0.25 ns), `constraints.abc_constr`, `dont_use` and waivers are unchanged.

Tool: klt 0.10.0, the CI pin in `.github/klt-version` (`provenance.klt_git_commit`
`9152898a2cde84ba0ec2d95b1053ba3274053108`, OpenROAD `26Q3-1510-g6cb3f2b704`). r10 was taken with
klt 0.9.2, so r10 -> r11 changes the tool as well as the RTL; the tt and ss worst paths came out
bit-identical to r10's, which is the check that the tool bump moved nothing there.

## 1. Trace of the r10 ss endpoints (done before the RTL change)

From `sta/worst-path-analysis.r10.md` section 4 and the r10 netlist, not re-derived: ss fails on 156
endpoints, 65 behind the `accept` net, 64 through the read mux, 26 through the flag's fan-out tree and
1 compare-to-select. In `slice.v`, `wire accept = tx_valid & tx_ready;` is one AND on the output of
the `tx_ready` flop. It drives the `load` pin of all 16 `lane_tx_ser` instances (4 flops each, 64
endpoints) and the `fwd_en_q` flop (1 endpoint): 65 loads on one net.

## 2. Change (no port, interface or latency change)

`rtl/slice_accept.v` (new) holds one registered copy of `link_ready` and its AND with `tx_valid`.
`rtl/slice.v` instantiates it `ACCEPT_COPIES` times (new parameter, default `0` = the single `accept` net; the record uses `N`: one per lane), each
copy's `accept` driving that lane's `load` pin; copy 0 also feeds `fwd_en_q`. `tx_ready`, the port, is
still its own flop. `rx_cdc_fifo.v` keeps `FLAGMOD = 0` (the record set it to 1); `COPIES = 2`, `RPIPE = 0` and the
compares are unchanged.

The copies live in a module because synthesis merges identical flops. Two attempts inside `slice.v`
(a `(* keep *)` vector, then `(* keep *)` flops in a generate block) were synthesized with klt 0.10.0
and both collapsed to the one `tx_ready` flop (the netlist carried `assign ready_q = {tx_ready, ...}`),
because every copy has the same D input: unlike the `rsel` replicas, there is no loop to keep them
apart. `klt synthesize` maps each module separately, so a module boundary keeps them (the mechanism
of `rx_cdc_empty_flag.v`). Those two attempts produced no record.

Cocotb at widths 16 and 8 (`verification/run.sh`, seed 20261023): 6 of 6 pass, the same 4955 words as
r4 to r10, both with the committed defaults and with `FLAGMOD = 1`, `ACCEPT_COPIES = N`.

## 3. Result

| Corner | Setup (ns) | Hold (ns) | Setup violations | Worst setup path | r10 setup |
|---|---|---|---|---|---|
| tt | +0.03962 | +0.05625 | 0 | `u_cdc/g_flag_module.u_empty_flag/_09_/QN` -> `u_cdc/_4295_/D` | +0.03962 |
| ss | -0.06944 | +0.08135 | 91 | same path | -0.06944 (156 violations) |
| ff | +0.09914 | +0.03821 | 0 | `u_cdc/_4439_/QN` -> `u_cdc/_4890_/D` | +0.09540 |

`klt sta` returns `constrained` at every corner. ss fails on 91 endpoints, 65 fewer than r10's 156:
the count the `accept` class accounted for. The 91 left are, by that subtraction and not by a fresh
endpoint trace, the 64 read-mux, 26 flag-fan-out-tree and 1 compare-to-select endpoints. The report
carries only the worst path per corner, so that split is inferred. The ss worst path is the flag's
compare-to-select path that r10 already had, -0.06944 ns, untouched by this lever.

## 4. Variant measured: four accept copies

`ACCEPT_COPIES = 4` (one copy per 4 lanes, about 16 loads each) was synthesized and measured first,
and is not the committed default: tt +0.03437, ss -0.08691, ff +0.08037 ns, 156 ss violations, worst
path `g_acc[0].u_acc/_5_/QN` -> `g_lane[0].u_tx/_18_/D`. A copy that drives about 16 loads, with copy 0
also driving `fwd_en_q`, still fails the accept paths at ss; one copy per lane clears them. This
variant has no record.

## 5. What this does not establish

- ss is -0.06944 ns, so not every corner is non-negative and 5.digital's digital row is not
  claimed. `manifests/asap7-ucie-phy.json` still cites `sta/slice.sta.r5.report.json` there.
- The remaining ss endpoints sit in the read mux and the flag's fan-out tree (option b in the
  2026-12-09 auto-selection, out of scope here). Neither was tried. Any further lever needs a new
  ruling.
- **The committed netlist is not replaced.** `design/synth/regen.py --check` still reproduces it
  byte-for-byte and `layout/pnr/regen.py --check-input` passes, so the layout and routed records
  (items 2, 4, 8 and 10) stay valid and are not re-cited. The record was taken on the branch
  `feature/issue-72` @ `3b79da4`, where `slice.v` used a flat `g_acc[n].u_acc` generate; on this base the
  copies sit one level deeper (`g_acc.g_copy[n].u_acc`) and the netlist was not re-synthesized with
  the parameters on. Adoption (`FLAGMOD = 1`, `ACCEPT_COPIES = 1` per lane, netlist regeneration) and the
  #287-style layout re-take are a named follow-up, not part of this change.
- Same coverage limits as r1-r10: unclocked `wclk` registers and unconstrained endpoints
  (klayout-tools#4241), no clock uncertainty (klayout-tools#4240), so every slack is optimistic.
