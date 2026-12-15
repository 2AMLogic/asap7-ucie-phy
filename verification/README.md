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

On 2026-12-15, klt 0.10.0 and Icarus 13.0 ran the loopback on the routed netlist and
1 ns SDF at `8c46617` with the pinned lambdapdk v0.2.17 cell models, through the timing
wrappers described below. The SDF and model time units agree. Icarus reported
`Could not find intermodpath!` four times, and klt exited 1 with an annotation
refusal. The simulator log also records the same failures in all three loopback
scenarios as before the wrappers: `tx_ready is not the registered link_ready`, every
received word one behind. Digital item 7 remains `unmet` / `no_evidence`.
[Harness output](functional-verification-sdf.report.json)

Lines 1678–1681 of `klt_sdf_safe.sdf` are zero-delay connections from
`u_cdc\/_2369_.Y` to four loads on bit 3 of the internal `u_cdc/rbin` bus.
With `(DIVIDER .)`, the SDF escapes the slash in each flat instance name.
The internal-bus filter looks up that spelling in a pin map whose keys contain literal
slashes. It drops 64 other entries and misses these four. The interconnect lookup
fix merged upstream on 2026-12-13. This repository is waiting for a klt release
containing the fix before updating its `0.10.0` pin.
[Upstream issue](https://github.com/2AMLogic/klayout-tools/issues/9888) ·
[Merged fix](https://github.com/2AMLogic/klayout-tools/pull/9890).

**Icarus 13.0 annotates no conditional path.** Its SDF grammar (`vpi/sdf_parse.y`)
frees every `(COND … (IOPATH …))` it parses unannotated, printing `COND not supported.`
only under `vvp <file> -sdf-warn`; an operator condition such as `~B` is
`Invalid/malformed COND` and aborts the whole annotation. A bare `IOPATH` is bound by
port names alone to every module path on that arc, so it can carry one value for both
states of the other input. Icarus does simulate a `specify` block's `if` paths
state-dependently. [`test_icarus_cond.py`](test_icarus_cond.py) measures each of these
facts on a synthetic cell under the pinned simulator:

    python3 verification/test_icarus_cond.py

The upstream record of this is
[klayout-tools#9917](https://github.com/2AMLogic/klayout-tools/issues/9917). The same
bench measures two more facts the mixed-arc wrappers rest on: an unconditional specify
path and `if` paths on one arc apply only the unconditional delay, and an `ifnone` path
applies exactly where no `if` path on its arc does.

**Timing wrappers.** klt drops the operator-conditioned `COND` entries before annotation
(`iopath_cond_expression`, [klayout-tools#5296](https://github.com/2AMLogic/klayout-tools/issues/5296)).
An XOR cell has no unconditional arc: of its four SDF entries klt drops the two with `~`
and keeps the two without, which Icarus then discards, so every `A → Y` and `B → Y`
arc of the ten `XOR2xp5` / `XNOR2xp5` instances simulated at zero delay while the account
counted 20 of their entries as retained. Decision `r33-q15`
([klayout-tools#9513](https://github.com/2AMLogic/klayout-tools/issues/9513)) refuses a run
whose dropped `COND` arc has no unconditional twin rather than fold it, so a future klt
would refuse this SDF. [`sdf_cond_wrapper.py`](sdf_cond_wrapper.py) resolves it at the
flow level without folding: for every instance with such an arc it derives, in scratch,
a netlist and SDF in which that instance is a wrapper module — the same ports, one
inner instance of the library cell, and a `specify` block carrying the instance's own
typ delays as `if` paths — and moves the instance's IOPATH entries out of the SDF. The
committed `layout/slice_routed.v` and `slice_routed.sdf` stay the LVS reference and
OpenSTA's output; only the copies klt annotates are derived.

**Mixed arcs.** 773 further instances of sixteen `AOI`, `OA`, `OAI` and `O2A1O1I` cell
types carry an arc with a bare `IOPATH` beside operator-COND entries: 1,597 arcs and
8,018 non-zero conditional entries. There klt keeps the bare entry and drops the others,
so each arc ran at one default delay in every state. Icarus applies only the unconditional
delay to a specify path that has both an unconditional and `if` delays, so the bare entry
cannot stay a plain path beside the `if` paths. It is the SDF's default for the input
states in which no condition holds, and the wrapper writes it as an `ifnone` path, which
Icarus applies exactly there. Each state keeps its own entry's typ value; nothing is
folded. Before writing anything, the derivation enumerates every wrapped instance's
two-valued input space and refuses unless exactly one entry is selected per arc and
state and every entry is selected somewhere.

The harness ([`functional_verification_sdf.sh`](functional_verification_sdf.sh)) runs the
derivation with `--measure`, which simulates each of the 783 wrappers under the pinned
Icarus beside the bare cell, drives every input state and flips each input: 115,760
flips, each checked for whether the pinned model's function lets it reach the output,
and each output transition's delay against the typ value of the entry the SDF selects in
that state. Measurement requires a successful simulator exit, every scheduled flip in
order, and the bench's completion marker after the final settling interval. A flip earns
delay credit only when the wrapper and reference each produce one edge of the same polarity.
37,560 transitions observed, 0 mismatches, 0 lost, 0 spurious. All 8,058
conditional entries and the 1,135 bare entries of unconditional arcs are observed on both
edges. The 1,597 defaults are not observable: their conditions cover exactly the states
in which the cell's function sensitizes the arc, so in every state that selects the
default no transition reaches the output, and no simulator could apply it with this
model. The record marks both edges of each `unobservable`; it never counts them observed.
Verilog rounds a path delay to its module's time precision, so the wrapper declares
`1ns/1ps`, the harness's own precision, and a delay of 23.841 ps is observed as 24 ps
(the library models declare `1ns/10ps`).
[Bake record](functional-verification-sdf.bake.json), one compact JSON document bound to
both inputs by content hash; `python3 -I verification/sdf_cond_wrapper.py --check` exits 0
while it reproduces.

| Propagation delay entries | Count | With any non-zero delay |
|---|---:|---:|
| Dropped bus-port source interconnects (`zero_delay_bus_port_source_interconnect`) | 576 | 0 |
| Dropped internal bus interconnects (`zero_delay_internal_bus_net_interconnect`) | 64 | 0 |
| Bus-port interconnects deferred to the second annotation file | 128 | 0 |
| Interconnects retained in the safe SDF (includes the four diagnostics) | 6,050 | 0 |
| Conditional cell paths dropped by `iopath_cond_expression` (every one a `DFFASRHQNx1` reset or set arc) | 2,148 | 0 |
| Cell paths moved to wrapper specify blocks (`baked.sdf`) | 10,790 | **10,790** |
| Cell paths retained in the safe SDF | 3,422 | 2,885 |

The stages reconcile all 23,178 entries — 12,388 on the chain and 10,790 in the side
file — with zero delay mismatches, invented or unclassified entries. Of 13,675 non-zero
cell delays every one now reaches the simulator as a specify path or an annotated
`IOPATH` (`nonzero_applied` = `nonzero_total`; the `iopath_cond_expression` drop is down
to 2,148 zero-delay entries, and no retained `COND` delay is left for Icarus to discard).
12,078 of them are applied in some input state — 2,885 plain `IOPATH` entries and 9,193
wrapper paths — and 1,597 are the defaults described above. No arc is left without an
applied non-zero delay. On the committed SDF without the wrappers the same account reads
20 entries with no unconditional twin on 4 arcs, 8,018 dropped entries beside a bare
twin, 20 retained `COND` entries the simulator discards, and 40 entries on those 4 arcs
with no applied delay. At the `klt` version pinned in
`.github/klt-version` (`0.10.0`, published 2026-12-05 — the latest PyPI release as of
2026-12-15), `klt signoff` grades T1 item 7 on `environment.sdf.annotated: true` alone
and does not read `environment.sdf.dropped`. A nominal pass that still omits non-zero
cell delays would therefore grade `met` if cited; the judgement that such a run is not
citable item 7 evidence is enforced here, not by the grader.
[`klayout-tools#9512`](https://github.com/2AMLogic/klayout-tools/issues/9512) closed
completed on 2026-12-08 with an opt-in `require_sdf_delay_complete` check, but no klt
release past `v0.10.0` exists yet, so the grader limitation remains live at this
repository's pin.

The report also counts 690 unsupported `timingcheck` diagnostics. The routed SDF has
691 `TIMINGCHECK` sections. The retained log contains 691 warning messages, one split
by cocotb output. These sections describe timing constraints and are counted separately
from propagation delays.

To reproduce from the repository root, use a fresh destination for the intermediates.
The harness fetches and checks the pinned archive or accepts it via `--pdk-archive`.

```sh
run="$(mktemp -d)/run"
KEEP_RUN="$run" ./verification/functional_verification_sdf.sh  # expected exit 1
sed -n '1678,1681p' "$run/klt_sdf_safe.sdf"
python3 -I verification/sdf_account.py layout/slice_routed.sdf \
  "$run/klt_sdf_renamed.sdf" "$run/klt_sdf_cond_expression_dropped.sdf" \
  "$run/klt_sdf_bus_port_source_dropped.sdf" "$run/klt_sdf_internal_bus_net_dropped.sdf" \
  "$run/klt_sdf_safe.sdf" --deferred "$run/klt_sdf_deferred_bus_ports.sdf" \
  --baked "$run/bake/baked.sdf" --bake-record "$run/bake/bake.json"
```

Before crediting coverage, the account checks the record's source SDF hash and matches
each wrapper entry to the baked SDF by instance, ports, condition, and rise and fall typ
values. It checks each measured delay to within 1 ps of the rounded typ value. The last
line reports 9,193 entries observed on both edges and 1,597 unobservable on both.
An edge with missing or contradictory coverage fails the run.
