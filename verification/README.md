# verification

cocotb + Icarus testbench for `rtl/` (tracker #3, item 9, digital partition).

    verification/run.sh                      # exit 0 iff all tests pass
    verification/run.sh --negative-control   # exit 0 iff the deliberately broken check fails

`run.sh` checks `yosys`, `verilator`, `iverilog` against `tool-versions.txt` (it refuses to run
on a mismatch and never changes host tools), creates a private venv at `verification/.venv` with
the pinned `cocotb`, runs 16 and 8 lanes, and writes `verification/runs/<mode>-<stamp>.txt`
(gitignored) with the pins, seed, and pass/fail counts. `SEED=<n>` overrides the pinned seed.

`test_slice.py` loops the TX boundary through a behavioural model of the drawn stages (kept
here, never under `rtl/`) onto a forwarded clock with a different period and phase from `clk`:
each scenario holds the forwarded clock idle for its stated offset before replaying its first
word, so the three scenarios cross the boundary at three distinct alignments. It checks
in-order delivery, no loss or duplication under `valid`/`ready` stalls, `tx_ready` timing,
`tx_fwd_en` per accepted word, no RX overflow, long valid-low runs, reset mid-stream, and that
the forwarded clock carries the stated offset — measured at `rx_clk` and reported per scenario
in the simulation log, not assumed. That offset is measured as a residue on the replay grid
`gcd(period // 4, period // 2)`, so a new scenario's phase must leave a non-zero remainder on
that grid (or be exactly 0, claiming no offset); `Link.__init__` asserts it, because a phase
that is a non-zero whole multiple of the grid would measure as 0 and so read the same as no
offset at all. Simulator time units carry no rate or timing claim.

Lint and synthesis checks from the issue:

    verilator --lint-only -Wall rtl/*.v
    yosys -p 'read_verilog rtl/*.v; chparam -set N 8 slice; synth -top slice'

`functional_verification_sdf.sh` runs the same bench against the routed gate netlist
(`layout/slice_routed.v`) with `layout/slice_routed.sdf` applied (T1 item 7, digital).
It needs the pinned lambdapdk archive for the ASAP7 cell models. At the pinned klt 0.10.0
(`.github/klt-version`; measured 2026-12-08 on the committed netlist and SDF of `9db8282`,
2026-11-23) the run refuses **before build**, on klt's SDF time-unit check
(klayout-tools#7983): the SDF is `(TIMESCALE 1ps)` (the Liberty unit OpenSTA exports), the
lambdapdk cell models declare `` `timescale 1ns/10ps ``, and Icarus ignores an SDF's
TIMESCALE, so every retained delay would land 1000x too large. klt names the remedy itself:
re-export the SDF in the models' unit (`post_route_sdf_time_unit: "1ns"`,
klayout-tools#8332), which is a re-route on klt >= 0.10.0 (#394's chain), not a change to
this harness: the request has no time-unit field and the models come from the archive.
The refusal is recorded in `functional-verification-sdf.report.json`; it is not a pass or a
test failure, and no manifest entry cites it: item 7 stays `unmet` / `no_evidence`.

What 0.10.0 changed in the normalization chain, and what an annotated run would still omit.
The intermediates are discarded on a refusal, so measure by keeping the run:

    KEEP_RUN=/tmp/sdf-run ./verification/functional_verification_sdf.sh   # klt exit=1 expected
    grep -c "(IOPATH" layout/slice_routed.sdf /tmp/sdf-run/klt_sdf_cond_expression_dropped.sdf \
      /tmp/sdf-run/klt_sdf_safe.sdf                  # 16361 / 6168 / 6168
    grep -c "(INTERCONNECT" layout/slice_routed.sdf /tmp/sdf-run/klt_sdf_bus_port_source_dropped.sdf \
      /tmp/sdf-run/klt_sdf_internal_bus_net_dropped.sdf /tmp/sdf-run/klt_sdf_safe.sdf \
      /tmp/sdf-run/klt_sdf_deferred_bus_ports.sdf   # 6812 / 6236 / 6172 / 6044 / 128

Each file is the SDF as it stands after one pass, so consecutive counts give that pass's
drops. The 0.9.2 refusal's four `Could not find intermodpath!` diagnostics are gone:
zero-delay `INTERCONNECT` entries on bit-selected internal nets are now dropped and
counted (the new `klt_sdf_internal_bus_net_dropped.sdf` pass, klayout-tools#6075), 64
entries on this SDF. `COND`-wrapped `IOPATH` entries with an operator condition are still
removed before annotation (`iopath_cond_expression`, klayout-tools#5296). The counts this
README carried before (16362 / 6169; 6813 / 6237 / 6109) were taken on 2026-11-20 against
the SDF as it stood before the 2026-11-23 re-route, on a chain with no internal-bus-net
pass.

Whether a drop can change a delay, per class, with every non-zero-delay entry accounted
for. The parser matches entries across the chain by cell, arc and condition (never by
delay text, so a rewritten delay is a mismatch, not a drop) and exits non-zero unless the
chain reconciles:

    python3 -I verification/sdf_account.py layout/slice_routed.sdf /tmp/sdf-run/klt_sdf_renamed.sdf \
      /tmp/sdf-run/klt_sdf_cond_expression_dropped.sdf /tmp/sdf-run/klt_sdf_bus_port_source_dropped.sdf \
      /tmp/sdf-run/klt_sdf_internal_bus_net_dropped.sdf /tmp/sdf-run/klt_sdf_safe.sdf \
      --deferred /tmp/sdf-run/klt_sdf_deferred_bus_ports.sdf

| class | entries | of which non-zero delay |
|---|---|---|
| `zero_delay_bus_port_source_interconnect` (dropped) | 576 | 0 |
| `zero_delay_internal_bus_net_interconnect` (dropped) | 64 | 0 |
| bus-port `INTERCONNECT`, deferred to a second `$sdf_annotate` file | 128 | 0 |
| `INTERCONNECT` retained in `klt_sdf_safe.sdf` | 6044 | 0 |
| `iopath_cond_expression` (dropped) | 10193 | **8045** |
| `IOPATH` retained in `klt_sdf_safe.sdf` | 6168 | 5631 |

Every one of the 6812 `INTERCONNECT` entries in this SDF is `0.000:0.000:0.000`, so no
interconnect class can change a simulated delay. The `IOPATH` population cannot say the
same: of the 13676 entries carrying a non-zero delay, 8045 (58.8%) sit in the
`iopath_cond_expression` class and would be omitted from an annotated run. klt's own
documentation says of that class that "the run omits the state-dependent SDF delays from
the removed entries". 8025 of those entries share their arc with an unconditional
`IOPATH` that survives, so the arc runs at its unconditional delay instead of the
state-dependent one; the other 20 do not: the `A -> Y` and `B -> Y` arcs of
`XOR2xp5_ASAP7_75t_R` and `XNOR2xp5_ASAP7_75t_R` have no unconditional `IOPATH`
fallback, so the state selected by the dropped `COND ~A` / `COND ~B` entries is left
unannotated, while the complementary state keeps its state-dependent delay from the
five retained non-zero `COND A` / `COND B` entries per arc. Clearing the
time-unit refusal therefore cannot by itself make this run citable for item 7: a nominal
pass would still omit non-zero timing. `klt signoff` grades item 7 on
`environment.sdf.annotated: true` alone and does not read `dropped`, so that judgement is
made here, not by the grader (filed as klayout-tools#9512).
