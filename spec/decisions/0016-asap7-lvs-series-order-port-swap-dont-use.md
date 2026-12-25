# 0016: extend source exclusion to klt 0.10.0's 11 series-order-port-swap masters and inline pure-assign feedthroughs in P&R staging

Status: accepted. Date: 2026-12-13. Issue: #20.

## Context

PR #420 (`r22`, `evidence/item4-lvs/slice_routed.r22.portalias.json`) attributed
the entire 6,020-error `mismatch` on `evidence/item4-lvs/slice_routed.r21.report.json`
at the pinned `klt 0.10.0` toolchain to two causes:

1. **Dropped port-to-net bindings in `layout/slice_routed.v` (6,007 errors, filed
   generically as `2AMLogic/klayout-tools#9892`):** OpenROAD `26Q3-1510-g6cb3f2b704`
   `write_verilog` omits all 64 `assign` statements linking `rx_a[31:0]` and
   `rx_b[31:0]` to `des_word[63:0]` when those aliases enter through the
   pure-`assign` feedthrough submodule `lane_rx_des`. A minimal reproducer
   verified that equivalent top-level `assign` statements collapse cleanly in
   OpenROAD `read_verilog` / `link_design` and produce a fully connected
   `write_verilog` netlist with zero dropped ports.
2. **Three `series-order-port-swap` instances outside decision 0014's 27-master
   exclusion list (13 errors):** `AO21x1_ASAP7_75t_R` (1 instance) and
   `OAI31xp33_ASAP7_75t_R` (2 instances). Decision 0014 excluded all 17 masters
   in `klt 0.9.2`'s `KNOWN_UNSUPPORTED_ASAP7_CELLS` table (`11 folded-stack`,
   `6 series-order`); `klt 0.10.0` expanded `KNOWN_UNSUPPORTED_ASAP7_CELLS` to
   28 masters by adding 11 `series-order-port-swap` masters (`AND4x1`, `AO21x1`,
   `AO21x2`, `AOI32xp33`, `FAx1`, `OAI31xp33`, `OAI31xp67`, `OAI322xp33`,
   `OAI32xp33`, `OAI33xp33`, `XOR2x2`, all `_ASAP7_75t_R`) and also added an
   opt-in `options.normalize_stacks: true` comparer mode (klayout-tools#8191).

Leaving the two choices open kept `4.digital` at `unmet` / `check_failed` and
blocked T1 item 11 (#27) as well as leaving `layout/slice_routed.v` with 64
disconnected RX inputs.

## Decision

Close both causes at the source/staging boundary without relaxing the LVS
compare options (same principle as decision 0014 and the standing "fix the
design, not the spec" policy):

1. **Extend `constraints.dont_use` in `design/synth/slice.synth.json` from 27 to
   38 masters**, appending the 11 `series-order-port-swap` masters from
   `klt 0.10.0`'s `KNOWN_UNSUPPORTED_ASAP7_CELLS` table so all 28 pinned
   unsupported ASAP7 RVT masters (plus the 10 `#228` DRC deviators) are excluded
   in synthesis and mirrored into OpenROAD's scratch Liberty by
   `layout/pnr/regen.py` (`mark_dont_use`). Keep `options.normalize_stacks` off
   (`false`) and keep `options.finfet_bulk` unchanged from r21
   (`{"nmos": "VSS", "pmos": "VDD"}`) in the LVS request of record
   (`slice_routed.r23.request.json` is byte-identical to
   `slice_routed.r21.request.json`).
2. **Inline instantiated pure-`assign` feedthrough submodules in
   `layout/pnr/regen.py`'s scratch staging netlist** (`inline_feedthroughs`,
   composed with `tie_constants` as `prepare_netlist`), gated by a fail-closed
   Yosys formal equivalence proof (`prove_feedthrough_equivalence`: `equiv_make`
   / `equiv_simple -undef` / `equiv_status -assert`) before `klt place-and-route`
   runs. Neither `rtl/` (`rtl/lane_rx_des.v`, `rtl/slice.v`) nor the
   post-route output `layout/slice_routed.v` is altered or hand-edited:
   `layout/slice_routed.v` is emitted verbatim by OpenROAD `write_verilog`
   inside `klt place-and-route`, `layout/pnr/regen.py --check-input` hashes
   `prepare_netlist(slice_asap7.v)` against `slice.pnr.report.json`, and
   `2AMLogic/klayout-tools#9892` remains open upstream so this staging step can
   be retired once a published `klt` release fixes post-route `write_verilog`.

This is source exclusion plus equivalence-proven P&R staging, not a waiver: no
`normalize_stacks`, no `ignore_mos_bulk`, no `finfet_bulk` drop, no hand-edit
of `layout/slice_routed.v`, no deck edit, and no ratified spec row is relaxed.
All figures are tool results against the predictive ASAP7 PDK.

## Consequences

- Zero instances of all 38 excluded masters in `design/netlist/slice_asap7.v`
  (2,507 instances, up from 2,504) and `layout/slice_routed.v`; zero aliased
  (`pin != net`) DEF pins and 512 direct load connections on `rx_a[31:0]` /
  `rx_b[31:0]` in `layout/slice_routed.v`.
- Yosys formal equivalence (`prove_feedthrough_equivalence`) proves
  `inline_feedthroughs(tie_constants(slice_asap7.v))` equivalent to
  `tie_constants(slice_asap7.v)` on every P&R run and refuses a single-bit swap.
- Routed-slice LVS r23 (`evidence/item4-lvs/slice_routed.r23.report.json`,
  identical request options to r21, `klt 0.10.0` / `klayout 0.30.12`):
  **`status: match`**, `error_count: 0`, 15,419/15,419 nets, 28,826/28,826
  devices, 268/268 pins (all 266 signal pins anchored by name),
  `power_connectivity.status: match`, `body_verification.status: verified`, and
  0 `topology.stack_normalised` / `topology.known_limitation` entries. A
  scratch check with `finfet_bulk: {"nmos": "VSS"}` alone (0 PMOS bulk ties,
  `normalize_stacks: false`) also grades `match` with 0 errors.
- T1 item 4 digital advances to **`met`** in `manifests/asap7-ucie-phy.signoff.json`
  (`t1_met_count: 11 -> 12`), closing #20 and unblocking #27's LVS
  `power_connectivity` prerequisite.
- Pre-route STA r12 (0.25 ns target clock): tt +0.04056 / ss -0.07696 /
  ff +0.09052 ns (0 / 157 / 0 setup violations; hold 0 everywhere; Fmax
  4774.65 / 3058.47 / 6270.45 MHz; power 0.8452 / 0.6681 / 1.082 mW — ss still
  fails, so the rate row stays open). Post-route STA r5 (0.5 ns P&R clock):
  0 setup / 0 hold violations at tt/ss/ff (setup +0.23909 / +0.09814 / +0.30241
  ns; hold +0.05195 / +0.07528 / +0.03478 ns; `annotation_complete: true` on
  2,714/2,714 nets; `partially_unannotated_driver_count` 64 -> 0).
- Core area moves 914.545 -> 912.241 um² (316 tapcells unchanged). DRC r15 on
  the pinned 272-category deck drops from 422 / 5 rules (slice) and 6,752 / 5
  rules (column) to **406 / 4 rules** (slice) and **6,496 / 4 rules** (column,
  exact 16x; `M1.S.5` cleared to 0; no new rule family; item 3 stays unmet).
