# asap7-ucie-phy

A UCIe-class die-to-die PHY — a wide, parallel, forwarded-clock link laid
out at micro-bump pitch — on [ASAP7](https://github.com/The-OpenROAD-Project/asap7),
a **predictive** 7 nm FinFET PDK, laid out by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the
open-source cocotb + Icarus, Yosys and OpenROAD flow.

**ASAP7 is a predictive PDK, not a foundry process.** It models a 7 nm
FinFET node for research and teaching; no fab manufactures it. This block is
**layout, DRC and timing only, and it is never fabricated.** Every result in
this repo is a tool result against a predictive model — there is no silicon,
no shuttle and no measurement at the end of the ladder.

**Status: spec ratified, ASAP7 brought up, lane RTL and its testbench in place, the drawn TX/RX cells and the lane column committed as layout, pad-centre checker in place, LVS clean on both partitions, and structural power delivery (T1 item 11) met on both partitions.** DRC is not done (T1 item 3, `unmet` / `no_evidence` on both partitions); LVS is `met` on both the analog and digital partitions (item 4, `power_connectivity.status: match`); post-route STA is recorded but not closed: the committed routed sweep ([`sta/slice.sta.routed.r5.report.json`](sta/slice.sta.routed.r5.report.json)) has 0 setup and 0 hold violations at tt/ss/ff, but at the P&R's 0.5 ns constraint and not the 0.25 ns target clock, with clock uncertainty unapplied ([`sta/README.md`](sta/README.md)), so target-rate closure is outstanding; post-layout verification is `unmet` / `no_evidence` on both partitions (item 7 — on the digital partition that is the SDF-annotated functional loopback, a separate record from the routed STA, whose committed run klt 0.10.0 refuses; see "Reproduce"); structural power delivery is `met` on both partitions (item 11, unified VDD/VSS grid, drawn taps, and `common_native_substrate` checked). The committed T1 verdict reports each item as `met` or `unmet` (see "T1 evidence"); this is not a claim of any tier.

**Built agent-native.** Every specification, decision record, testbench, and
line of documentation here is produced by AI agents working from a ratified
spec and an append-only evidence trail — not human-authored work that agents
merely assisted with. Verification is the product: every claim traces to a
recorded result. Where the agents hit friction with the open-source tooling —
most often [klayout-tools](https://github.com/2AMLogic/klayout-tools) — that
friction is filed as a public issue against the tool itself, so the fix
benefits everyone using ASAP7, not just this repo.

## Why this block, on this PDK

A die-to-die PHY is a layout problem as much as a circuit problem. Each lane
— transmitter, receiver, and its share of the forwarded clock — has to fit
under a bump, and a module is a rigid column of those lane cells matched to
the bump map. That makes the block a test of things the fleet's core-block
canaries do not exercise: **bump-pitch-matched placement**, a regular lane
array whose
geometry is set by the package rather than by the logic, and the seam
between the lane array, the bump layer and the core-side interface.

On ASAP7 that geometry is demanding: a dense nine-metal BEOL stack (M1–M9)
under an advanced-package micro-bump pitch. Two facts set the scope from the
start:

- klayout-tools ships an ASAP7 DRC deck covering FEOL, MOL and BEOL M1–M9 /
  V0–V9, and its own documentation states that rules needing the PAD layer
  are not checked. The bump interface is therefore where the tools are
  expected to be weakest — finding out exactly how is part of the job.
- ASAP7's device models are BSIM-CMG. Whether the open simulation flow can
  run them was first answered no in `spec/decisions/0003-simulation-flow.md`
  (the model compiled, but that worker's ngspice could not load it), then yes
  in `spec/decisions/0010-analog-simulation-flow.md`, which supersedes that
  blocker: on ngspice 47 the drawn `tx_cell` runs end to end against the
  ASAP7 BSIM-CMG cards at TT/SS/FF, checked for logic levels only
  (`sim/tx_cell.batch.report.json`). All four drawn cells now have logic-level
  runs at TT/SS/FF on the same route — decision 0010 records the `tx_cell`
  run; the `rx_cell`, `tx_clk_cell` and `rx_clk_cell` decks, requests and
  reports extend it (`sim/*.batch.report.json`, `design/sim/`). No delay,
  rate, eye, jitter or power statement comes from those runs. Timing claims
  for the lane datapath come from static timing analysis against the ASAP7
  libraries.

ASAP7 is not in the fleet's `open_pdks` store, so bringing it up under `klt`
is part of the work. If a sibling ASAP7 canary has already done that
bring-up, take its pinned setup rather than building a second one.

## Scope

- **In scope**: the lane datapath (serializer/deserializer, lane framing as
  far as the PHY owns it), the forwarded-clock path, the TX driver and RX
  front-end cells as drawn layout, the lane-cell column, and its placement
  against a micro-bump map. Signoff is DRC, LVS and post-route STA.
- **Not in scope**: the protocol and die-to-die adapter layers above the
  PHY, the clock source (specify the interface to it, including the clock
  quality this block assumes, and stop), the package, and any claim about
  the analog link margin of a real channel.

## Target specification

The ratified target specification is [`spec/ucie-phy.md`](spec/ucie-phy.md): every
parameter as target, fallback and stretch, each with its rationale and the kind of
tool run that settles it. Decisions are in [`spec/decisions/`](spec/decisions/) and the
ASAP7 bring-up under `klt` is in [`spec/asap7-bringup.md`](spec/asap7-bringup.md).
All figures are layout, DRC, LVS, timing-closure or cell-level circuit-simulation targets, not
link-performance claims. The cell-level analog rows for the four drawn cells (a1-a5 and a7-a10) are
[decision 0013](spec/decisions/0013-analog-spec-rows.md): simulated targets against the predictive
model, never silicon. Its sampler-offset row a6 is proposed, not ratified.

Headline rows, all layout, DRC, LVS or timing-closure targets (the full table, with rationale and
evidence type per row, is in [`spec/ucie-phy.md`](spec/ucie-phy.md)):

| Parameter | Target | Fallback | Stretch |
|---|---|---|---|
| Data lanes per direction | 16 | 8 | full-width module (64) |
| Rate per lane (equivalent to) | 16 GT/s | 4 GT/s | 32 GT/s |
| Parallel (core-side) clock | 4 GHz | 1 GHz | 8 GHz |
| Serialization ratio | 4:1 | 4:1 | 4:1 |
| Bump pitch the lane column matches | 45 um | 55 um | 25 um |
| Lane cell (width x height) | 45 x 90 um | 55 x 110 um | 25 x 50 um |
| PVT corners | TT, SS, FF (RVT) | same | same |

Maturity ladder: ASAP7 brought up under `klt` → spec ratified → lane RTL
verified → lane cell DRC/LVS-clean → lane column placed against the bump map
→ module slice DRC/LVS-clean → post-route STA closed. **Current position:
ASAP7 brought up, spec ratified, and the drawn cells and the lane column
committed as layout (item 2 "Layout", `met` on both partitions).** No rung
beyond that is claimed: "lane RTL verified" rests on item 5, `unmet` on both
partitions (`no_evidence` analog, `check_failed` digital); the two DRC/LVS-clean rungs rest on item 3, `unmet` / `no_evidence` on both
partitions, and item 4, `met` on both the analog and digital partitions;
and "post-route STA closed" rests on item 5's timing half, not item 7: the committed post-route sweep ([`sta/slice.sta.routed.r5.report.json`](sta/slice.sta.routed.r5.report.json)) has 0 setup and 0 hold violations at tt/ss/ff, but at the P&R's 0.5 ns constraint and not the 0.25 ns target clock, so target-rate closure is outstanding ([`sta/README.md`](sta/README.md)). Item 7, post-layout verification, is a separate record from STA: on the digital partition it is the SDF-annotated functional loopback, and it is `unmet` / `no_evidence` on both partitions ([`verification/README.md`](verification/README.md)). There is no silicon rung.

## On UCIe, and what may be said

UCIe is a specification published by the UCIe Consortium. This block is
**UCIe-class**: it takes the physical shape of that kind of link — parallel
lanes, forwarded clock, micro-bump pitch — as its design target. Do not
describe it as UCIe-compliant or interoperable, do not use the consortium's
marks, and do not reproduce specification text in this repo.

## T1 evidence

The block's T1 evidence state is machine-readable. The block manifest
([`manifests/asap7-ucie-phy.json`](manifests/asap7-ucie-phy.json)) cites the
evidence; the verdict of record
([`manifests/asap7-ucie-phy.signoff.json`](manifests/asap7-ucie-phy.signoff.json))
is the committed output of `klt signoff` against it. It grades 14 of the 22 T1 rows `met`
(`t1_met_count: 14`) and the tier is `null`. The per-item table comes from the tool:
`klt signoff --manifest manifests/asap7-ucie-phy.json --format text` prints one
graded line per row with its reason and citation (exit 3 is the grading status, not an error). CI
re-checks the verdict against the manifest
with the `klayout-tools` version pinned in `.github/klt-version`.

The evidence cited from that table: item 8's characterization evidence
([`manifests/evidence/item8.json`](manifests/evidence/item8.json), attested through
[`manifests/attest/item8.json`](manifests/attest/item8.json) and readable as the
[characterization report](verification/characterization-report.md)); item 5's pre-route
`klt sta` reports ([`sta/`](sta/README.md), with the r5 timing report at
[`sta/slice.sta.r5.report.json`](sta/slice.sta.r5.report.json)); and item 10 (repo hygiene)
cited from the
[`manifests/t1-item10.envelope.json`](manifests/t1-item10.envelope.json) attested below.

Item 6's digital partition grades `not_applicable`: no ratified spec row is statistical
([decision 0006](spec/decisions/0006-no-statistical-spec-rows.md)). The analog partitions of items
5, 6 and 7 stay `unmet / no_evidence` until their evidence campaigns (#306) are cited; the one
statistical row, a6, remains proposed until its Monte Carlo run
([decision 0013](spec/decisions/0013-analog-spec-rows.md)).

The item-10 attestation additionally needs the `klayout` Python module, which
has its own pin file: `.github/klayout-version`. CI installs that version, and
every command below that needs the module reads the same file, so a regenerated
envelope comes from the engine CI re-checks it against. The two pin files are
independent —
`klayout-tools` declares `klayout>=0.30`, so without the explicit pin the module
floats to whatever is newest on PyPI.

The two item-10 commands are run with `uv run --with`, not the `uvx --from` used
elsewhere here. Item 10's `pad-checker-self-test` check is a
`python3 layout/selftest.py` subprocess that klt spawns *outside* its own tool
environment, so a module added to that environment is not importable from the
check: under `uvx --with klayout==…` the self-test exits 1 with
`ModuleNotFoundError: No module named 'klayout'` and klt refuses to write the
envelope (measured, klt 0.9.1 and 0.9.2; tool gap filed as
[`2AMLogic/klayout-tools#5565`](https://github.com/2AMLogic/klayout-tools/issues/5565),
with the missing engine-version record as
[`#5690`](https://github.com/2AMLogic/klayout-tools/issues/5690)). `uv run --with`
puts its environment on the invoking shell's `PATH`, which the subprocess
inherits, so the pinned module is the one the check imports; at klt 0.10.0 it
produces all 35 of item 10's checks and a byte-identical envelope. A host that
already has `klayout` in the `python3` on `PATH` masks the difference between the
two forms; a clean host does not.

If `uv run --with` ever fails the self-test on a host (a `ModuleNotFoundError`
from the check), the fallback is two environments: the modules in a venv whose
`bin` is on `PATH`, and klt from a second one. klt 0.10.0 documents that a declared
command runs with the attesting klt's own virtualenv `bin` removed from `PATH`
([`2AMLogic/klayout-tools#8201`](https://github.com/2AMLogic/klayout-tools/issues/8201)).
This form also produces 35/35 and a byte-identical envelope, but it is not required
where `uv run --with` passes.

```
uv venv /tmp/klt-checkenv && uv pip install --python /tmp/klt-checkenv/bin/python \
    "klayout==$(cat .github/klayout-version)" "klayout-tools==$(cat .github/klt-version)"
uv venv .venv && uv pip install --python .venv/bin/python \
    "klayout-tools==$(cat .github/klt-version)" "klayout==$(cat .github/klayout-version)"
PATH="/tmp/klt-checkenv/bin:$PATH" .venv/bin/klt signoff --attest 10 \
    --inventory manifests/t1-item10-inventory.json -o manifests/t1-item10.envelope.json
```

The item-10 envelope binds every file listed in
[`manifests/t1-item10-inventory.json`](manifests/t1-item10-inventory.json) by
content hash — **including this README and
[`.github/workflows/signoff.yml`](.github/workflows/signoff.yml)**, the two
members most often edited for reasons unrelated to signoff. Editing any member
makes the envelope stale, so re-attest item 10 in the same commit or the
`signoff` job fails. That inventory is the authoritative member list; consult
it rather than assuming. If a member changed, only the envelope changes: item
10's `content_hash` in the block manifest binds the inventory, not the
envelope file. If the inventory itself changed, that pin is what goes stale:
update item 10's `content_hash` in `manifests/asap7-ucie-phy.json` and
regenerate the verdict as well.

To regenerate the verdict, and the item-10 envelope after changing any
inventoried file:

```
uvx --from "klayout-tools==$(cat .github/klt-version)" klt signoff --manifest manifests/asap7-ucie-phy.json --format json > manifests/asap7-ucie-phy.signoff.json
uv run --no-project --with "klayout-tools==$(cat .github/klt-version)" --with "klayout==$(cat .github/klayout-version)" klt signoff --attest 10 --inventory manifests/t1-item10-inventory.json -o manifests/t1-item10.envelope.json
```

### Item 11: power delivery (structural)

[`verification/erc/`](verification/erc/README.md) holds the `klt erc` supply specs and reports for the four drawn
cells and the assembled lane column (historical `r1`/`r2` preserved append-only; current `r3` at klt 0.10.0 and
KLayout 0.30.12 with `--deck asap7`, each replaying `match`). `supply.r3.json` declares VDD and VSS `kind: "supply"`,
stackup Gate/LISD/M1..M7 and V0..V6 (covering all P&R strap layers M1/M2/M5/M6 and the column M7 supply trunks),
both `nwell_tie` (VDD) and `substrate_tie` (VSS), and `common_native_substrate: true` (physical basis documented in
`verification/erc/README.md`). Every cited stream resolves VDD and VSS to 1 of 1 island with 0 `erc.unconnected_net`,
0 `erc.supply_short` (metal and substrate, `erc.supply_short.substrate` in `erc_coverage.checked`), and 0
`erc.missing_tie`. Both `11.digital` (column ERC + P&R response + digital LVS) and `11.analog` (four per-cell
`[ERC, LVS]` citation groups) are cited in `manifests/asap7-ucie-phy.json` and grade **`met`**.

## Reproduce

Each command below is a recorded tool run; none is a silicon or measured result.

```
# RTL: lint, synthesis check and cocotb testbench (needs the yosys, verilator and
# iverilog versions in verification/tool-versions.txt; it refuses on a mismatch)
verification/run.sh
verification/run.sh --negative-control   # exit 0 iff the deliberately broken check fails

# Functional-verification reports (T1 item 5): same pins and seed as run.sh
verification/functional_verification.sh
verification/functional_verification.sh --negative-control   # exit 0 iff the broken check fails

# Pre-route STA report (T1 item 5; needs openroad on PATH)
KLT="uvx --from klayout-tools==$(cat .github/klt-version) klt" python3 -I sta/regen.py

# Post-route 16-lane SDF loopback (T1 item 7, digital). With the 1 ns routed SDF
# and the per-instance timing wrappers, klt 0.10.0 still exits 1: Icarus rejects
# four zero-delay interconnects on one internal bus bit, and all three loopback
# scenarios fail. The wrappers and the annotated paths carry all 13,675 non-zero
# cell delays to the simulator, so no non-zero cell delay is omitted; the binding
# refusal is what the committed run records. Item 7 digital stays unmet (no_evidence).
# See verification/functional-verification-sdf.report.json for the refusal and
# verification/README.md for the delay account.
verification/functional_verification_sdf.sh

# Circuit sim of all four drawn cells against the ASAP7 BSIM-CMG cards at TT/SS/FF
# (spec/decisions/0010-analog-simulation-flow.md records the tx_cell run; the other three
# extend the same route; logic levels only — no delay, rate, eye, jitter or power statement).
# Needs ngspice 47 and a locally built, uncommitted OSDI module
# under sim/build/osdi/ (gitignored; rebuild with klt's scripts/fetch-asap7-sim-toolchain.sh
# and check the sha256 in decision 0010). The committed reports came from client klt
# 0.9.2.dev885 (tx_cell), 0.9.2.dev1029 (rx_cell, rx_clk_cell) and 0.9.3.dev3 (tx_clk_cell)
# on the batch fleet, not the .github/klt-version pin the commands above use, so they are
# not bit-reproducible in this pinned form.
klt sim design/sim/tx_cell.sim.json --backend batch --wait-for-capacity 600 \
    --report-out sim/tx_cell.batch.report.json
klt sim design/sim/rx_cell.sim.json --backend batch --wait-for-capacity 600 \
    --report-out sim/rx_cell.batch.report.json
klt sim design/sim/tx_clk_cell.sim.json --backend batch --wait-for-capacity 600 \
    --report-out sim/tx_clk_cell.batch.report.json
klt sim design/sim/rx_clk_cell.sim.json --backend batch --wait-for-capacity 600 \
    --report-out sim/rx_clk_cell.batch.report.json

# Pad check: drawn pad centres vs the committed bump map (needs the `klayout` pip
# package at the version in .github/klayout-version, which is what CI installs)
uv run --no-project --with "klayout==$(cat .github/klayout-version)" python3 layout/selftest.py

# T1 item 10 (repo hygiene): re-check the committed attestation envelope
uv run --no-project --with "klayout-tools==$(cat .github/klt-version)" --with "klayout==$(cat .github/klayout-version)" klt signoff --attest 10 \
    --inventory manifests/t1-item10-inventory.json --check manifests/t1-item10.envelope.json

# T1 verdict of record: re-check it against the block manifest
uvx --from "klayout-tools==$(cat .github/klt-version)" klt signoff \
    --manifest manifests/asap7-ucie-phy.json --check manifests/asap7-ucie-phy.signoff.json
```

CI (`.github/workflows/signoff.yml`) runs the JSON validity check, the pad-checker
self-test and the two `--check` commands above. It does not run `verification/run.sh`,
the SDF harness or the `klt sim` request, which need toolchains the CI runner lacks.

## Repo layout

```
spec/          ratified spec + decision records
rtl/           lane datapath and clocking logic
verification/  cocotb testbenches
design/        TX driver / RX front-end cell netlists
sim/           timing (STA) results, and circuit sim if the models run
layout/        GDS + DRC/LVS reports, lane column and bump map
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
