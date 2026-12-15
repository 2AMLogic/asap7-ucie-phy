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

### Post-route 16-lane loopback (T1 item 7, digital)

On 2026-12-13, klt 0.10.0 and Icarus 13.0 ran the loopback on the routed netlist and
1 ns SDF at `13cd4af` with the pinned lambdapdk v0.2.17 cell models. The SDF and model
time units now agree. Icarus reported `Could not find intermodpath!` four times, and
klt exited 1 with an annotation refusal. The simulator log also records failures in
all three loopback scenarios. Digital item 7 remains `unmet` / `no_evidence`.
[Harness output](functional-verification-sdf.report.json)

Lines 1679–1682 of `klt_sdf_safe.sdf` are zero-delay connections from
`u_cdc\/_2366_.Y` to four loads on bit 3 of the internal `u_cdc/rbin` bus.
With `(DIVIDER .)`, the SDF escapes the slash in each flat instance name. The
internal-bus filter looks up that spelling in a pin map whose keys contain literal
slashes. It drops 64 other entries and misses these four. The interconnect lookup
fix merged upstream on 2026-12-13. This repository is waiting for a klt release
containing the fix before updating its `0.10.0` pin.
[Upstream issue](https://github.com/2AMLogic/klayout-tools/issues/9888) ·
[Merged fix](https://github.com/2AMLogic/klayout-tools/pull/9890).

| Propagation delay entries | Count | With any non-zero delay |
|---|---:|---:|
| Dropped bus-port source interconnects (`zero_delay_bus_port_source_interconnect`) | 576 | 0 |
| Dropped internal bus interconnects (`zero_delay_internal_bus_net_interconnect`) | 64 | 0 |
| Bus-port interconnects deferred to the second annotation file | 128 | 0 |
| Interconnects retained in the safe SDF (includes the four diagnostics) | 6,044 | 0 |
| Conditional cell paths dropped by `iopath_cond_expression` | 10,193 | **8,045** |
| Cell paths retained in the safe SDF | 6,168 | 5,631 |

The stages reconcile all 6,812 `INTERCONNECT` and 16,361 `IOPATH` entries with zero
delay mismatches or unclassified entries. Of 13,676 non-zero cell delays, 8,045
(58.83%) disappear before annotation. For example, lines 12343–12344 of the routed
SDF give a conditional `A1 → Y` path a typical rise of 0.014731 ns and fall of
0.013333 ns. Its unconditional path survives with different delays. Twenty of the
omitted non-zero entries have no unconditional fallback: the `COND ~A` / `COND ~B`
entries on the `A → Y` and `B → Y` arcs of `XOR2xp5_ASAP7_75t_R` and
`XNOR2xp5_ASAP7_75t_R`.

Clearing the four interconnect diagnostics would still leave these state-dependent
delays unrepresented, and conditional cell delays are not waiting on an upstream
tool fix. [`klayout-tools#9513`](https://github.com/2AMLogic/klayout-tools/issues/9513)
closed completed on 2026-12-10 with decision `r33-q15`: `klt` refuses a run before
build when a dropped `COND`-expression arc has no unconditional twin, and the
fold-into-worst-case alternative was explicitly rejected. A future klt release will
therefore refuse this SDF earlier rather than delivering the 8,045 dropped non-zero
cell delays to the simulator; the 20 twinless `COND ~A` / `COND ~B` arcs are a
design-side or flow-side problem (tracked in #417).

At the `klt` version pinned in `.github/klt-version` (`0.10.0`, published
2026-12-05 — the latest PyPI release as of 2026-12-13), `klt signoff` grades
T1 item 7 on `environment.sdf.annotated: true` alone and does not read
`environment.sdf.dropped`. A nominal pass that still omits non-zero cell delays
would therefore grade `met` if cited; the judgement that such a run is not citable
item 7 evidence is enforced here, not by the grader.
[`klayout-tools#9512`](https://github.com/2AMLogic/klayout-tools/issues/9512)
closed completed on 2026-12-08 with an opt-in `require_sdf_delay_complete` check,
but no klt release past `v0.10.0` exists yet, so the grader limitation remains live
at this repository's pin.

The report also counts 690 unsupported `timingcheck` diagnostics. The routed SDF has
691 `TIMINGCHECK` sections. The retained log contains 691 warning messages, one split
by cocotb output. These sections describe timing constraints and are counted separately
from propagation delays.

To reproduce from the repository root, use a fresh destination for the intermediates.
The harness fetches and checks the pinned archive or accepts it via `--pdk-archive`.

```sh
run="$(mktemp -d)/run"
KEEP_RUN="$run" ./verification/functional_verification_sdf.sh  # expected exit 1
sed -n '1679,1682p' "$run/klt_sdf_safe.sdf"
python3 -I verification/sdf_account.py layout/slice_routed.sdf \
  "$run/klt_sdf_renamed.sdf" "$run/klt_sdf_cond_expression_dropped.sdf" \
  "$run/klt_sdf_bus_port_source_dropped.sdf" "$run/klt_sdf_internal_bus_net_dropped.sdf" \
  "$run/klt_sdf_safe.sdf" --deferred "$run/klt_sdf_deferred_bus_ports.sdf"
```
