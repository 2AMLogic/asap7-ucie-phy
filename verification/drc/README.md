# verification/drc

T1 item 3 (DRC clean) on `layout/lane_column.gds`. **Not met.**

`lane_column.drc.run-record.json` records the one run made (2026-10-28, released klt 0.8.0,
`--engine klayout` with the packaged ASAP7 deck, deck hash `sha256:48ac590a...e7f`, the 263-id
rule-category expectation file): status `violations`, 8,126,659 violations across 65 rules,
dominated by `GATE.S.1`, `GATE.S.3`, `GATE.S.2`, `GATE.W.2`, `GCUT.AUX.2` and `GCUT.GATE.EX.1`.
The cells are unrouted placements (`layout/README.md`), so this is the expected kind of result;
it is a layout result against a predictive PDK, not a measurement.

The full envelope (~3.9 GB, every polygon inline) was not committed and its trailing `coverage`
block was not obtained, so no `coverage` fields are quoted here. Nothing was waived or filtered.
The manifest does not cite this record, and `klt signoff` item 3 stays unmet.

## Attribution of the 8,126,659 (issue #57)

Records: `slice.drc.run-record.json`, `cells.drc.run-record.json` (klt 0.8.0, same packaged deck and
263-id expectation file, no filtering, no waivers; `lane_column.drc.run-record.json` is unedited).
Still **not clean**; layout results against a predictive PDK.

| Component | Violations | Instances in the baseline column | Share of 8,126,659 |
|---|---|---|---|
| `slice_routed.gds` (as on main before this change) | 507,461 | 16 | 8,119,376 (99.9%) |
| `tx_cell` / `rx_cell` (dbu 0.001, pre-#56) | 148 / 294 | 16 each | 2,368 / 4,704 |
| `tx_clk_cell` + `rx_clk_cell` (pre-#56) | 116 + 110 | 1 | 226 |

The components sum to 8,126,674, 15 above the recorded total; all 65 rules match exactly except
`V2.AUX.1` (16 predicted, 1 recorded), which is unexplained. The drawn cells were a rounding error in
the total; the hypothesis that placement-only cells dominate is refuted. The slice did.

Causes on the slice, in order of effect:

1. **Layer map (fixed here).** `slice.pnr.report.json` recorded `layer_map: {path: null, resolution: none}`,
   so klt's DEF->GDS merge numbered routing layers and vias sequentially (6/0, 8/0, 10/0 ...), on top of the
   deck's Gate (7), Gcut (10), Active (11) and select layers. `layout/pnr/regen.py` now stages the pinned
   lambdapdk `asap7.layermap` for klt (`resolution: exact`; M1 on 19/0 ... M7 on 70/0). Slice:
   507,461 -> 125,470. Filed as 2AMLogic/klayout-tools#4481 (the silent fallback).
2. **dbu (fixed at the assembly by #56).** The P&R stream is at dbu 0.001, the deck is written for 0.00025.
   Shipped `INVx1` / `DFFHQNx1` are clean at 0.00025 and show 7 / 45 `GATE.S.1` / `GATE.S.3` violations
   after a coordinate/4 rescale to 0.001. The regenerated slice drops from 125,470 to 22,711 under a lossless
   x4 upscale (all of `GATE.S.3`, 102,517, and `GATE.S.1`). `klt place-and-route` has no output-dbu
   option (2AMLogic/klayout-tools#4482), so `layout/slice_routed.gds` run directly still shows them.
   *Note, 2026-11-02 (#93): superseded. klayout-tools#4482 was closed by klt PR #4484, which adds the request field
   `output_dbu_um`; `layout/pnr/slice.pnr.json` now sets it to 0.00025 and `layout/slice_routed.gds` is written at dbu
   0.00025 (`klt cells`; `gds_dbu_um` in `slice.pnr.report.json`). The sentence above is the record as of that run.
   The figures in this file were not re-measured on the regenerated stream.*
3. **Left on the slice (22,711 at dbu 0.00025), not fixed.** Router metal against the deck's auxiliary rules:
   `M4.AUX.1` 9,640 and `M4.AUX.2` 9,800 (point markers), `V4.M5.AUX.2` 1,248, `M5.AUX.*` 1,256,
   `M4.W.3` 146, `M6.AUX.*` 112, `M1.S.*` 131, `M3.S.2` 14, plus `SDT.ACTIVE.AUX.2` 364 inside shipped
   cells. No generator setting that maps to these was identified; they need a follow-up.

**Column after this change, measured** (on the column as it stood before the TX/RX cells were redrawn in #55; after
merging that change `layout/lane_column.gds` is sha256 `b033d2b8...` and this DRC run was not repeated, so the
column figures below do not describe the committed stream): `layout/lane_column.gds` (sha256 `d72c19c0...`, after #56 and the layer
map) is `status: violations`, 367,926 violations across 30 rules, down from 8,126,659. 85% of it is
`M4.AUX.1`/`M4.AUX.2` (16 slices x the slice counts). The cell-side families (`FIN.*`, `NSELECT.*`,
`PSELECT.*`, `GATE.ACTIVE.EX.2`, and the cell share of `M1.*`) are the part #55 redraws; see `cells.drc.run-record.json`. This run finished and
its `coverage` block is quoted in `slice.drc.run-record.json`: `layers_in_stream_without_rules` and
`rules_skipped` are empty, `PAD` (96/0) is unchecked, and 74 rules are listed `unmodeled_rules`. The 156 MB
envelope is not committed. The 8 million-violation run needed 3.9 GB because klt 0.8.0 has no summary-only
mode (existing gap: 2AMLogic/klayout-tools#4464).

`klt signoff` item 3 stays unmet.

## Issue #64: baseline, router and cell fixes, re-run

Records: `lane_column.r2.drc.run-record.json` (baseline and re-run, same command), `components.r2.drc.run-record.json`
(regenerated slice and the four cells). klt 0.8.0, same packaged deck and 263-id expectation file, no filtering, no waivers;
the earlier records are unedited. Still **not clean**; layout results against a predictive PDK. The envelopes are not
committed (the baseline is 175 MB).

**Baseline** (committed column before this change, sha256 `b033d2b8...`, after #55/#56): 408,004 violations across 35
rules. It was not 367,926: #55's redrawn cells carry 44,628 cell-side violations (408,004 - 16 x 22,711) (`ACTIVE.AUX.1`, `FIN.*`, `LIG.*`,
`SDT.*`, `*SELECT.ACTIVE.EN.*` ...) on top of the slice's 16 x 22,711 (router metal and shipped-cell `SDT.ACTIVE.AUX.2`).

**Re-run** (sha256 `2a70c6922bf2...`): **8,208 violations across 7 rules**, exactly 16 x the slice's 513, all on slice instances:

| Rule(s) | Count | Cause |
|---|---|---|
| `SDT.ACTIVE.AUX.2` | 5,824 | inside shipped standard-cell instances (OAI22, BUFx4, fillers), none on router geometry; 2AMLogic/klayout-tools#4496 |
| `M1.S.2` / `.3` / `.4` / `.5` | 2,272 | router V1 landing pads (they vanish when the M1 inside the router `VIA_*` cells is cleared); 2AMLogic/klayout-tools#4495 |
| `M4.AUX.2` / `M4.W.3` | 64 / 48 | router M4 stubs whose line ends are off the deck grid (4 / 3 per slice, one cluster); no request field moves them; 2AMLogic/klayout-tools#4501 |

`coverage`: the expectation is satisfied, `layers_in_stream_without_rules` and `rules_skipped` are empty, `PAD` (96/0) is unchecked.

What cleared the other 399,796:

1. **Track grid** (`layout/pnr/slice.pnr.json`): M4/M5 track offset 0.012 um and M6/M7 0.016 um. Router M4 wires were centred on 48 nm
   multiples, but the deck wants a minimum-width wire's edge on a 48 nm multiple, i.e. centres 12 nm off; `M4.AUX.1/2` (9,640 + 9,800 per
   slice) went to 936 / 1,096. 2AMLogic/klayout-tools#4493.
2. **PDN straps dropped** (same file): the M5/M6 strap via stacks left `V4.M5.AUX.2` 1,248, `M4.AUX.*` and `M5.AUX.1` per slice and no request field moves
   them (2AMLogic/klayout-tools#4494). **Cost: power delivery in the P&R report is now `partial`** (followpin rails only, no stripes); #66 tracks a
   deck-clean grid. Slice 22,711 -> 513.
3. **Slice placement** (`layout/assemble_column.py`): the slice origin is on a 192 nm multiple (lcm of the 48 and 64 nm M4-M7 pitches) in every lane; at the
   old -22 um / -66 um spot the column showed 10,240 `M5.AUX.1` + 10,240 `M5.AUX.2` + `M6.AUX.*` that the standalone slice did not.
4. **Cells** (`layout/gen_cells_gds.py`): 7 nm fins, dummy gate at 54 nm pitch, select enclosures, SDT/LISD/LIG sized to the deck. 0 violations per cell
   (was 840 / 1,932 / 408 / 348).

The re-attested stream is `evidence/item2.r5.json`; `klt signoff` item 3 stays unmet and the manifest does not cite these records.

**Status after the #64 attribution pass** (slice re-run at dbu 0.00025 on `layout/slice_routed.gds`, klt 0.8.0, same deck and
263-id expectation file, no filtering, no waivers): 513 violations across the same 7 rules as above, so the committed column's
8,208 (16 x 513) stands. Every remaining family is now attributed to a filed tool gap (`#4495`, `#4496`, `#4501`); none is cleared
by a generator change available today. The column is **not** clean, `klt signoff` item 3 stays unmet, and no GDS or evidence
revision changed in this pass.

## Issue #148: first run on the committed streams, at the pinned klt (2026-11-14)

Record: `lane_column.r3.drc.run-record.json`, with the summary-only envelopes
`slice_routed.r3.envelope.json` and `lane_column.r3.envelope.json` committed beside it. klt **0.9.1**
(the pin in `.github/klt-version`, via `uvx --from "klayout-tools==0.9.1"`, because the host `klt` is an
unreleased 0.9.2.dev build), `--engine klayout` with the packaged ASAP7 deck, the full **267**-id
rule-category expectation set, no `--rules`, no `--waivers`, nothing filtered or relaxed. The five
earlier records are unedited. Still **not clean**; layout results against a predictive PDK, not
measurements.

**Why this run exists.** Every earlier record measured a stream that is no longer committed. The slice was
re-routed from the re-synthesized netlist (#115) and the column reassembled (#118), and no record carried
either committed hash: `layout/slice_routed.gds` is sha256 `eae888dc...` and `layout/lane_column.gds` is
`4937a7bd...`, while the records hold `826cd283...`, `b033d2b8...`, `2a70c692...`, `ec3a639b...` and
`1183fa3e...`. The 8,208 figure that #64 and the roadmap reason from was measured on `2a70c692...`.

**Measured now**, both runs completed, expectation satisfied (`missing_names` and `unexpected_names`
empty, 267 of 267 categories checked):

| Stream | sha256 | Status | Violations | Rules |
|---|---|---|---|---|
| `layout/slice_routed.gds` | `eae888dc...` | `violations` | **906** | 5 |
| `layout/lane_column.gds` | `4937a7bd...` | `violations` | **14,496** | 5 |

The column is exactly **16 x** the slice in every single rule count, as it was in the r2 pass (16 x 513 =
8,208). So every violation sits on a slice instance and the column assembly still adds none.

### Family by family against the 8,208 baseline

| Rule | Baseline (8,208) | Now (14,496) | Change | Filed gap | Still applies? |
|---|---|---|---|---|---|
| `SDT.ACTIVE.AUX.2` | 5,824 | **9,504** | +3,680 | [#4496](https://github.com/2AMLogic/klayout-tools/issues/4496) (closed) | **Yes** |
| `M1.S.4` | 400 | **3,120** | +2,720 | [#4495](https://github.com/2AMLogic/klayout-tools/issues/4495) (open) | **Yes** |
| `M1.S.5` | 960 | 1,008 | +48 | #4495 (open) | **Yes** |
| `M1.S.3` | 64 | 576 | +512 | #4495 (open) | **Yes** |
| `M1.S.2` | 848 | 288 | -560 | #4495 (open) | **Yes** |
| `M4.AUX.2` | 64 | **0** | -64 | [#4501](https://github.com/2AMLogic/klayout-tools/issues/4501) (closed) | **No** |
| `M4.W.3` | 48 | **0** | -48 | #4501 (closed) | **No** |

The total went **up**, from 8,208 to 14,496. Two families cleared completely and the rest grew.

- **`SDT.ACTIVE.AUX.2` (9,504, 66% of the total) did not clear.** #4496 is a *deck*-side gap closed
  upstream on 2026-10-28, and the deck did change between 0.8.0 and the pin, so this run exercises that
  fix directly rather than carrying old geometry past it. The family is still here and is larger. Closed
  upstream, still present here.
- **The `M1.S.*` family (4,992, 34%) is unchanged in kind.** #4495 is still open, and it is a
  place-and-route fix, so nothing in this issue could have moved it.
- **Only the `M4` family cleared** (112 -> 0). #4501 is closed, but closed-upstream is not why it is
  gone here, and this run cannot say what is — see the confound.

### The confound: two inputs changed, not one

The comparison against 8,208 is **not** a controlled one, and no movement above is attributed to a cause:

- the **deck** changed, sha256 `48ac590a...` (klt 0.8.0) -> `14f146f0...` (0.9.1);
- the **stream** changed, `2a70c692...` -> `4937a7bd...`.

The baseline stream is not committed, so the two cannot be separated by re-running. In particular the
`M4` family going to zero is consistent with either the newer router or the new deck, and `#4501` being
closed upstream does not settle it: that fix lands in `place-and-route`, and this issue did not
regenerate the stream.

The **engine version is not** a third variable. Both the baseline and this run used standalone KLayout
**0.30.12**. The envelopes' own `provenance.klayout_version` says `0.30.13` and sets
`klayout_version_mismatch: true`, but that is the `klayout` Python wheel inside the pinned `uvx`
environment, not the engine: `--engine klayout` shells out to `/usr/bin/klayout`, which is 0.30.12, and
`--min-klayout-version 0.30.12` probed it and passed. Re-running the slice with
`--klayout-binary /usr/bin/klayout` named explicitly still reported `0.30.13` and gave byte-identical
counts, so the field does not track the engine at all. Filed as
[#5660](https://github.com/2AMLogic/klayout-tools/issues/5660); the record carries the measured 0.30.12.

### Expectation set: 267 at the pin, not 263

The earlier records' 263-id file cannot be reused — `--expect-rule-categories-file` fails the run on any
missing or unexpected name even when the counts agree, and the pin declares 267. The list was regenerated
from `klayout_tools.decks.asap7_rules.RULE_IDS` at 0.9.1 and cross-checked against the deck script
independently: all 123 non-interpolated `.output("NAME")` categories in `asap7.drc` are members of
`RULE_IDS`, and the only two literal categories absent from it (`FIN.GRID.1`, `GATE.GRID.1`) are gated
behind the opt-in `$fin_y_origin_nm` / `$gate_x_origin_nm` deck globals, which this run does not set. The
rest are the parameterized metal/via families the deck emits by string interpolation.

### Coverage, and what is still not checked

Identical for both streams except where noted: `layers_in_stream_without_rules` and `rules_skipped` are
empty, 67 rules are listed `unmodeled_rules`, and **`PAD` (96/0) remains unchecked on the column** (it
does not appear on the slice, which carries no PAD shapes). The deck still reads PAD only as the layer
enclosing V9, so shapes drawn on it are not checked — the bump interface is still outside the deck's
reach.

New at 0.9.1: the coverage block now lists five `isolation_only_rules` (`FIN.W.2`, `GATE.S.3`,
`NSELECT.W.1`, `PSELECT.W.1`, `WELL.W.1`) whose findings are only meaningful on a cell checked alone.
The 0.8.0 envelopes carried no such disclosure.

### First checkable DRC evidence in this directory — the input assertion

Because `--max-violations 0` is summary-only — true `violation_count`, `rule_counts` and `status`, with
only the marker list dropped and `violations_truncated` marking it — the envelopes are ~30 KB instead of
the 175 MB and 3.9 GB that kept every earlier envelope out of the repo. Both are committed, so for the
first time in this directory a tool can re-verify the evidence rather than only read it.

**What re-verifies anywhere is the input assertion**, `provenance.input.content_hash`: the stream it names
is committed in-repo and the envelope records it as a portable `{"path": ..., "scope": "repo"}` locator, so
`--check` re-hashes it from any checkout. **The deck assertion does not** — see the caveat below. So what
this directory now has is a checkable *input* assertion, not a checkable whole envelope.

On the **authoring host**, where the deck is still present at the absolute path the envelope recorded, both
envelopes report a full match:

```
$ uvx --from "klayout-tools==0.9.1" klt drc --check verification/drc/<stream>.r3.envelope.json
status: match
  [OK] provenance.input.content_hash
  [OK] provenance.deck.content_hash
exit 0
```

That transcript is the authoring host's result only. On **a second host** of the same fleet at the same
pin, both envelopes give (2026-11-14):

```
$ uvx --from "klayout-tools==0.9.1" klt drc --check verification/drc/<stream>.r3.envelope.json
status: drifted
  [OK] provenance.input.content_hash
  [DRIFTED] provenance.deck.content_hash
      expected: sha256:14f146f02cd731de3e0b59452eadfdab9c2c947724a219a1002a31b5e0f12d13
      actual:   None
exit 3
```

The second result is the portable truth, and it is itself useful evidence: the input half holds off the
authoring host, the deck half does not.

**Caveat — the mechanism.** Each envelope's top-level `deck` field is the deck's absolute path inside the
authoring host's `uv` cache. `--check` resolves the deck by **dereferencing that recorded absolute path**,
so the deck assertion re-verifies **only where that exact path exists** — not merely wherever the pinned
env resolves the same deck bytes. Where the path is absent the deck cannot be hashed at all and the field
reports `actual: None`, a non-resolving locator rather than a content mismatch, which still reads as
`drifted` and exits 3. Same pinned env plus byte-identical deck is **not** sufficient: on the second host
the pin resolves `asap7.drc` to a different cache path whose sha256 is exactly the recorded `14f146f0...`
and `--check` still reports `None`, and passing that deck explicitly with `--deck-file` alongside `--check`
is accepted without error and changes nothing. The recorded path also embeds the env's Python minor version
(`python3.13`, where the same pin now resolves `python3.14`), so it is unlikely to survive a cache rebuild
even on the authoring host. Filed generically as
[#5709](https://github.com/2AMLogic/klayout-tools/issues/5709);
[#2723](https://github.com/2AMLogic/klayout-tools/issues/2723) is the closed background gap on absolute
paths in reports. The envelopes are committed exactly as the tool emitted them.

### What this run could not establish

Under `--engine klayout` every marker returns `source_cell: null` (906 of 906 on the slice), so a
native-deck run cannot say which cell contains a violation without deleting geometry and re-running the
whole deck. The streams are hierarchical (99 and 121 cells), so the hierarchy is there and unused. The
family identities above are therefore **inherited** from the r2/components attribution, not re-derived
here. Filed as [#5661](https://github.com/2AMLogic/klayout-tools/issues/5661).

`klt signoff` item 3 stays **unmet**, the manifest is unchanged and cites no record in this directory, and
no GDS or evidence revision changed in this pass.

## Issue #64: re-run at the current pin, on the currently committed streams (r4, 2026-11-16)

Record: `lane_column.r4.drc.run-record.json`, with the summary-only envelopes
`slice_routed.r4.envelope.json` and `lane_column.r4.envelope.json` committed beside it. klt **0.9.2**
(the pin in `.github/klt-version`, via `uvx --from "klayout-tools==0.9.2"`), `--engine klayout` with the
packaged ASAP7 deck, the same **267**-id expectation file as r3 (byte-identical: 0.9.2 declares the same
`RULE_IDS`), no `--rules`, no `--waivers`, nothing filtered or relaxed. The six earlier records are
unedited. Still **not clean**; layout results against a predictive PDK, not measurements.

**Why this run exists.** Two things changed after the r3 record, and no DRC record carried either
current input:

1. **The streams changed.** The DEF-PINS fix (commit `9494c37`, 2026-11-14) re-staged top-level pin
   geometry on the metal drawing layer: `layout/slice_routed.gds` is now sha256 `27dbfd1d...` (r3
   measured `eae888dc...`) and `layout/lane_column.gds` is `6e1df816...` (r3 measured `4937a7bd...`;
   the new column hash is attested as `evidence/item2.r8.json`).
2. **The pin moved.** `.github/klt-version` is now 0.9.2 (r3 ran 0.9.1, and #64's Revision 2 ordered one
   measurement at the pin on the committed column). The packaged deck changed with the release:
   sha256 `14f146f0...` -> `fa303c03...`.

Issue #64's earlier framing ("wait for klayout-tools#4495/#4501, then expect improvement") is
overtaken by events: #4501 closed docs-only, #4495 closed 2026-11-16 as a **no-op** (the closing note
says `via_pad_trim` already existed on `origin/main` and the live before/after DRC was not performed),
and #4496 was already docs-only. None of the three families had a pending tool fix, so the open
question was purely what the current pin measures on the current streams. Measured now.

**Measured now**, both runs completed, expectation satisfied (`missing_names` and `unexpected_names`
empty, 267 of 267 categories checked, `PAD` 96/0 unchecked on the column):

| Stream | sha256 | Status | Violations | Rules |
|---|---|---|---|---|
| `layout/slice_routed.gds` | `27dbfd1d...` | `violations` | **906** | 5 |
| `layout/lane_column.gds` | `6e1df816...` | `violations` | **14,496** | 5 |

The column is again exactly **16 x** the slice in every rule count.

### Nothing moved

Every per-rule count is **byte-identical to r3**, despite both the stream and the deck changing between
the two runs:

| Rule | r3 (0.9.1) | r4 (0.9.2) | Change |
|---|---|---|---|
| `SDT.ACTIVE.AUX.2` | 9,504 | 9,504 | 0 |
| `M1.S.4` | 3,120 | 3,120 | 0 |
| `M1.S.3` | 576 | 576 | 0 |
| `M1.S.5` | 1,008 | 1,008 | 0 |
| `M1.S.2` | 288 | 288 | 0 |
| `M4.AUX.2` / `M4.W.3` | 0 / 0 | 0 / 0 | 0 |

Read together with the r3 table against the 8,208 baseline, the deltas stand as recorded there; this
run adds no movement and no attribution. Two honest statements about what this identity does and does
not establish:

- The DEF-PINS regeneration did not change this layout's DRC outcome: the staged pin geometry trips no
  deck rule on either stream. The slice's own hash changed and its counts did not.
- The 0.9.1 -> 0.9.2 deck change produced no rule-outcome difference on this layout. This is one layout
  at one pin pair, not a statement about the deck generally; the deck hash changed and what else it
  affects is not probed here.

### What remains, per rule (unchanged, now measured at the pin)

- **`SDT.ACTIVE.AUX.2` — 9,504 (66%).** Shipped standard-cell retained deviations (OAI22, BUFx4,
  fillers); [#4496](https://github.com/2AMLogic/klayout-tools/issues/4496) closed docs-only. Stays in a
  deck-unwaived run unless the layout stops using those cells — a design decision, out of scope here.
- **`M1.S.2/.3/.4/.5` — 4,992 (34%).** Router V1 landing pads;
  [#4495](https://github.com/2AMLogic/klayout-tools/issues/4495) closed as a no-op. Measured for the
  first time since that closure: the family is unchanged, and the committed stream was produced with
  the trim active (`layout/pnr/slice.pnr.report.json` carries `via_pad_trim` `status: trimmed`), so the
  closure moved nothing here — now measured, not inferred.
- **`M4.AUX.2` / `M4.W.3` — 0.** Cleared since r2; [#4501](https://github.com/2AMLogic/klayout-tools/issues/4501)
  closed docs-only.

No new tool gap surfaced in this pass. The two known envelope quirks stand unchanged at 0.9.2 and are
recorded in the r4 record: `provenance.klayout_version` still reports the uvx wheel instead of the
engine binary ([#5660](https://github.com/2AMLogic/klayout-tools/issues/5660)), and `klt drc --check`
still resolves the deck by the envelope's absolute uv-cache path, so the deck assertion does not
re-verify off the authoring host ([#5709](https://github.com/2AMLogic/klayout-tools/issues/5709);
authoring-host `--check` on the r4 envelope: `match`, exit 0).

`klt signoff` item 3 stays **unmet** — the run is `violations`, not `clean` — and the manifest cites no
record in this directory. No GDS was regenerated and no evidence revision was created in this pass; the
committed column hash remains attested as `evidence/item2.r8.json`. Whether this issue closes as
completed-with-limitations, and whether the shipped cells that trip `SDT.ACTIVE.AUX.2` should be
replaced, are Champion/human calls and are not made here.

## Issue #66: the M5/M6 power grid restored with the shipped ASAP7 recipe (r5, 2026-11-17)

Record: `lane_column.r5.drc.run-record.json`, with the summary-only envelopes
`slice_routed.r5.envelope.json` and `lane_column.r5.envelope.json` committed beside it. klt **0.9.2**
(the pin, via `uvx --from "klayout-tools==0.9.2"`), `--engine klayout` with the packaged ASAP7 deck,
the same **267**-id expectation file as r3/r4 (byte-identical, re-hashed), no `--rules`, no `--waivers`,
nothing filtered or relaxed. The seven earlier records are unedited. Still **not clean**; layout results
against a predictive PDK, not measurements.

**Why this run exists.** #64 cleared the router-metal families by dropping the M5/M6 PDN straps, which
left power delivery `partial` (followpin rails only, 0 stripe segments). This issue restores the grid
with klt's own `asap7sc7p5t` recipe (M5 w 0.216 / M6 w 0.288, `M2<->M5` `max_columns 1 ongrid {M3 M4}`,
`M5<->M6` `max_columns 1`) transcribed **explicitly** into `slice.pnr.json`, because the shipped
`power.preset` form is unreachable in this request: the preset validates `pdk.cell_library` as
`asap7sc7p5t_28` while `post_route_spef`/`post_route_sdf` validate it as `asap7sc7p5t_rvt`, and this
request needs the post-route SDF. Both exact errors are quoted in the record; filed generically as
[#6029](https://github.com/2AMLogic/klayout-tools/issues/6029). One number deviates from the recipe on
purpose, measured: the **M5 strap offset is 0.306 µm, not the recipe's 0.312**, because the deck's
`Mx.AUX.1` grids are absolute (offset 0) while pdngen offsets are core-origin relative, and this
floorplan's core origin x (1.026 µm ≡ 18 mod 24) put every M5 strap edge 6 nm off the 24 nm grid at the
recipe value. The M6 offset already lands on the 32 nm grid here and is kept. The P&R report now grades
**power delivery `complete`** (1,016 VDD / 1,021 VSS `STRIPE` segments), and the routed netlist and
placement are unchanged (byte-identical `slice_routed.v`; only the routed metal moved).

**Measured now**, both runs completed, expectation satisfied (267 of 267 categories checked; `PAD`
96/0 unchecked on the column). This comparison **is** deck-controlled against r4 — same pin, same deck
bytes, same expectation file; the one changed input is the stream:

| Stream | sha256 | Status | Violations | Rules |
|---|---|---|---|---|
| `layout/slice_routed.gds` | `cc4a7c72...` | `violations` | **1,620** | 9 |
| `layout/lane_column.gds` | `66179d88...` | `violations` | **25,920** | 9 |

Again exactly **16 x** the slice in every rule count: the assembly adds nothing.

### The prohibited families are zero; four new families are not

The families that made #64 drop the straps — `V4.M5.AUX.2`, `M4.AUX.*`, `M5.AUX.*` — are **all zero**
with the grid restored. The acceptance criteria's prohibited set is clean, and power is `complete`.
What the grid does add, reported by name and count (the grid is therefore **not** deck-clean, and no
claim here says otherwise):

| Rule | Slice | Column | Cause | Filed |
|---|---|---|---|---|
| `V4.M4.EN.1` | 648 | 10,368 | the recipe's wide-V4 bar has zero M4 enclosure by design; count = stack crossings exactly | documented in [#4499](https://github.com/2AMLogic/klayout-tools/issues/4499) ("no existing request field changes that") |
| `V4.M5.EN.2` | 12 | 192 | same recipe family (M5 enclosure of the wide bar) | documented in #4499 (tool PR measured ~13 on its tiny block) |
| `M3.S.2` | 15 | 240 | pdngen's M2<->M5 stack M3 stubs closer than 40 nm along-track at some rail pitches; markers all sit inside strap columns at rail crossings | new: [#6030](https://github.com/2AMLogic/klayout-tools/issues/6030) |
| `M5.W.3` | 46 | 736 | router, not pdngen: across-track extents 336/384/432 nm (even × 24 nm), none at a strap edge — TritonRoute landing patches under the strap-congested route | recipe residual family, already noted in the tool docs |

Per-rule against r4 (slice counts; the column is 16× in every row): `M1.S.2` 18→16, `M1.S.3` 36→32,
`M1.S.4` 195→193, `M1.S.5` 63→64 (single-digit router pin-access movement around the new blockages),
`SDT.ACTIVE.AUX.2` 594→594 (byte-identical), plus the four new families above.

**Signoff consequence.** Unlike r3/r4, both committed streams changed, so the item 2 attestation moved:
`evidence/item2.r9.json` + `attest/item2.r9.json` (34/34 pad centres re-checked, record byte-identical),
manifest re-pinned, verdict regenerated (`--check`: match, exit 0, `t1_met_count` 11 unchanged, no
`stale_evidence` rows). Item 3 stays **unmet**. The manifest still cites no record in this directory.

## Issue #66, addendum: the routed-slice LVS re-take (r15) and its PDK provenance (2026-11-17)

The grid restoration regenerated the routed stream (`cc4a7c72...`), so the routed-slice LVS had to be
re-taken. This is the recorded decision for that re-take; the committed pair is
`evidence/item4-lvs/slice_routed.r15.{request,report}.json` (the prior routed-slice record r13 stays in
the tree as history, not citable as current evidence).

**Why r15 exists (request forms tried).** The first re-take on the regenerated stream named the reference
pin-order CDL by absolute, machine-local paths (`/tmp/lambdapdk-r14/...`), exactly as r13 had before it
(`/tmp/lambdapdk-r13/...`), both resolves of the pinned `siliconcompiler/lambdapdk v0.2.17`. The record
gate refuses absolute paths (decision 0012 §1), so that form was re-taken as r15: `portable_paths: true`,
`reference.pdk: asap7`, and the request naming the CDL by the `$PDK_ROOT` token
(`$PDK_ROOT/asap7/libs/asap7sc7p5t_rvt/netlist/asap7sc7p5t_28_R.cdl`). Only the two committed forms
existed: absolute (gate-refused) and portable (committed).

**What the r15 report records.** Under portable paths the tool deliberately records no host location:
`provenance.pdk` and `reference_conversion.pdk_root` are `null`, and the pin-order source is
`{"path": null, "scope": "external"}` with `cells: 209` consumed. That the token resolved at run time is
measured by the recorded cell count; the host tree it resolved against is the extracted release below
(the tree the gate-refused takes had named by absolute path).

**The provenance is recoverable, recorded here (decision 0012 §3's remedy: repo-relative references or a
content hash).** Three repo-side facts reconstruct the reference side of `s7-lvs`:

1. The PDK release is pinned in [`evidence/item4-attempts.json`](../../evidence/item4-attempts.json):
   `siliconcompiler/lambdapdk v0.2.17, archive sha256 ac7e950c...` — re-measured 2026-11-17 on the
   extracted tree's archive copy:
   `ac7e950c4d0394a829658b6e219fea4a4b0c61a998183d5520f8b9e38c6efff2` (228,891,082 bytes).
2. Inside that release, the file at the request token's relative path
   (`asap7/libs/asap7sc7p5t_rvt/netlist/asap7sc7p5t_28_R.cdl`) is 146,201 bytes,
   `sha256 3e3e2548fb8f571c2e373dcbf565ecb0288e6433e803fbf06561cb16b70caf53` (re-measured 2026-11-17).
3. The committed r15 report consumed 209 pin-order cells from that file and records the compare outcome
   (8,333 mismatches / 8,043 errors — materially better than r13's 86,629 / 86,371 on the pre-grid
   stream, which the restored supply grid plausibly explains; no claim beyond the recorded counts).

So a reader of `s7-lvs` can reconstruct: lambdapdk v0.2.17 (archive `ac7e950c...`) →
`asap7/libs/asap7sc7p5t_rvt/netlist/asap7sc7p5t_28_R.cdl` (sha256 `3e3e2548...`, 209 cells). If a future
take should have the tool itself record the reference hash, that is a tool request, not a gate edit; the
compare was not re-run to test alternative request shapes (decision 0012 §2 — re-runs belong to #20).

## Issue #228: the grid families are recipe-inherent, not a stale preset (r6, 2026-11-17)

Record: `lane_column.r6.drc.run-record.json`. klt **0.9.2** (the pin), `--engine klayout` with the
packaged ASAP7 deck (bytes identical to r5's, deck-controlled), the same **267**-id expectation file as
r3/r4/r5 (byte-identical, re-hashed), no `--rules`, no `--waivers`, nothing filtered or relaxed. The
eight earlier records are unedited. **No committed file changed in this pass**: both committed streams
still hash to r5's inputs (`cc4a7c72...` slice, `66179d88...` column) and r5 remains their measurement
of record; this pass measured a **scratch** routed slice and records only its hashes and counts. Still
**not clean**; layout results against a predictive PDK, not measurements.

**Why this run exists.** Issue #228 (step 3 of the Curator's order, measurement first) asks one question
about the four grid families r5 reported — `V4.M4.EN.1` 648, `V4.M5.EN.2` 12, `M3.S.2` 15, `M5.W.3` 46
on the slice: are they inherent to the shipped `asap7sc7p5t` PDN recipe, or the stale transcription of
an older one? klayout-tools#4499 merged that preset on 2026-10-28, five days before r5 transcribed it;
whether the committed grid matches what actually shipped had not been traced.

**Static answer: the committed grid is the shipped recipe.** The committed `power.straps`/`connects`
equal the 0.9.2 preset table value for value, except the one deviation r5 records on purpose: the M5
strap offset **0.306, not the preset's 0.312**. That deviation is the tool's own documented adjustment —
the pin's preset docs state pdngen offsets are core-origin relative, the edge-grid result was measured
at core origin 0.96 µm, and *other origins can leave `M5.AUX.1`/`M6.AUX.1` hits (adjust
`power.straps` explicitly in that case)*. This floorplan's core origin x is 1.026 µm; r5 measured the
strap edges off-grid at 0.312 and on-grid at 0.306. (The preset form itself remains unreachable with
`post_route_sdf` at this pin: klayout-tools#6029 is open.)

**Measured answer: the recipe-inherent families do not move, and the recipe-exact offset is worse.** A
full place-and-route re-run of the same netlist with the same seed, changing only the M5 offset to the
preset's 0.312, routed to a scratch stream (`5548c041...`) and measured at the pin. The routed netlist
is byte-identical to the committed one; power delivery is segment-for-segment and via-for-via identical
(VDD 1,016 / VSS 1,021 stripe segments, 1,085 / 1,089 vias, `complete`); report fmax (3,731.41 MHz) and
hold/setup violation counts (0 / 0) are identical. DRC, 267 of 267 categories checked:

| Rule (slice) | r5 committed (off 0.306) | preset-exact (off 0.312) | |
|---|---|---|---|
| `V4.M4.EN.1` | 648 | 648 | byte-identical |
| `V4.M5.EN.2` | 12 | 12 | byte-identical |
| `M3.S.2` | 15 | 15 | byte-identical |
| `SDT.ACTIVE.AUX.2` | 594 | 594 | byte-identical |
| `M1.S.2` | 16 | 16 | byte-identical |
| `M1.S.3/.4/.5` | 32 / 193 / 64 | 34 / 190 / 62 | pin-access wiggle |
| `M5.AUX.1` | 0 | **32** | off-grid strap edges |
| `M5.W.3` | 46 | **0** | route-dependent |

Totals: 1,620 → 1,603 — not a fix. A marker-serializing rerun attributes every one of the 32 new
`M5.AUX.1` markers: all sit at M5 strap edges **6 nm off the 24 nm grid** (16 edge positions across the
four strap columns), exactly what r5 derived from the floorplan DEF and the preset docs warn for this
core origin. `M6.AUX.1` stays 0. And `M5.W.3` is **route-dependent, not strap-geometry-bound**: the
same netlist routed with zero `M5.W.3` under the shifted strap blockages — but that route is the one
this core origin cannot use, because it carries the off-grid family. The two families trade through the
one field that positions the straps; neither setting clears both.

**Verdict per family, with the upstream disposition each now carries:**

- `V4.M4.EN.1` (648) / `V4.M5.EN.2` (12): recipe-inherent — counts byte-identical under both offsets,
  and the count is the M2↔M5 stack crossings exactly. The tech LEF's wide V4 bar
  (`VIARULE M5_M4widePWR0p864`, the only wide V4 for the recipe's 0.216 M5) has zero M4 enclosure.
  [#4499](https://github.com/2AMLogic/klayout-tools/issues/4499) shipped the preset with this
  documented; the pin's own preset docs state *no existing request field changes that*.
- `M3.S.2` (15): recipe-inherent — byte-identical under both offsets; pdngen's M2↔M5 stack M3 stubs sit
  closer than the deck's 40 nm along-track spacing at some rail pitches.
  [#6030](https://github.com/2AMLogic/klayout-tools/issues/6030) closed completed 2026-11-17 (*no
  connect tuning moves them*), with the residual documented post-pin by
  [#6180](https://github.com/2AMLogic/klayout-tools/issues/6180) (merged after the 0.9.2 cut, so the
  pin's docs do not carry it yet).
- `M5.W.3` (46): route-dependent, not recipe-inherent — but not clearable by the preset form either
  (the offset that removes it is the one this core origin cannot use). Filed generically from this
  trace as [#6453](https://github.com/2AMLogic/klayout-tools/issues/6453): TritonRoute M5 landing
  patches can exceed the `M5.W.3` width buckets under PDN-strap congestion; no request field moves
  them.

For issue #228 this settles its step 3: the grid families stand as recorded, by name and count, with
upstream issues; no in-flow change to the committed grid clears them, and the alternative to the grid —
dropping the straps — is the #66 trade this issue's own acceptance criteria prohibit. The envelope
consequence: no committed stream changed, so item 2's attestation (`evidence/item2.r9.json`) stays
current, `klt signoff` item 3 stays **unmet**, and the manifest still cites no record in this
directory. No envelope is committed for the scratch stream (its input hash names a deliberately
discarded file, so `klt drc --check` could not re-verify it off the authoring host); the summary,
coverage and marker attribution an envelope would carry are recorded inline in the r6 record. Issue
#228's step 2 (`M1.S.*`) and step 1 (`SDT.ACTIVE.AUX.2`) are separate measurements, not taken here.

## Issue #228 step 2: `via_pad_trim` cannot touch the `M1.S.*` family (r7, 2026-11-17)

Record: `lane_column.r7.drc.run-record.json`, with the summary envelopes
`slice_routed.r7.envelope.json` and `lane_column.r7.envelope.json` committed beside it. klt **0.9.2**
(the pin), `--engine klayout` with the packaged ASAP7 deck (bytes identical to r5/r6's,
`fa303c03...`), the same **267**-id expectation file as r3–r6 (byte-identical, re-hashed), no
`--rules`, no `--waivers`, nothing filtered or relaxed. The nine earlier records are unedited. One
environment note: the pinned package was installed into a throwaway venv on the host python 3.12
rather than via `uvx` — `uvx` resolution hangs on this worker because the uv-managed cpython 3.11
it selects is a broken shim (an infinite exec loop left by an earlier step, a host defect). The
equivalence chain to the pin is exact: same dist-info version (0.9.2), same `klt_git_commit`
`046ba746...` r6 records, same deck bytes. Both committed envelopes re-verify `klt drc --check`:
`match`, exit 0 (input and deck hashes).

**Committed streams re-measured, byte-identical to r5.** Slice `cc4a7c72...` → 1,620 violations /
9 rules; column `66179d88...` → 25,920 / 9, exactly 16× the slice in every rule count as at r4/r5.
This pass therefore becomes the committed streams' current measurement of record (r5's counts,
re-run rather than inherited — the marker attribution below is derived from the same pass, so
summary count and marker count are one measurement).

**Why the family survives: the trim has nothing left it is allowed to do.** Issue #228's step 2 asks
why the P&R flow's `via_pad_trim` pass (klayout-tools#4495's post-route `VIA_*` M1 pad trim) leaves
`M1.S.2/.3/.4/.5` (4,880 on the column, 305 on the slice) in place. Measured on the committed slice
against the pinned module:

- The pass already did its one possible edit on this stream: the committed report carries
  `via_pad_trim` `status: trimmed`, `cells_touched: 1`, `pads_trimmed: 1`, `pads_shrunk: 0`,
  `pads_left: 1`. Of the slice's 8 `VIA_*` cells exactly one still carries M1 landing-pad geometry —
  `VIA_VIA12`, the router's standard V1 via cell, one 18 × 22 nm pad at 8,905 placements. The
  dropped pad is the power via array's merged M1 pad (fully wire-covered in all placements), the
  only cell the pass rewrote.
- **Drop test fails at 92.5% of placements.** The surviving pad protrudes past routed M1 at 8,237
  of its 8,905 placements — precisely the wire-endpoint placements where the pad *is* the
  connection. The pass may drop a pad only when every placement is fully wire-covered, so this pad
  is not redundant.
- **Shrink test fails by construction.** The pass's shrink floor is the V1 cut (18 × 18 nm) sized by
  its 5 nm enclosure bound on all four sides = 28 × 28 nm. The pad (18 × 22 nm) is a strict *subset*
  of that floor: `pad & (cut sized 5 nm) == pad`, so the pass's own strict-reduction test rejects any
  change. The shipped pad already sits at the LEF VIARULE minimum; no smaller deck-legal pad exists
  for the pass to produce. (The 5 nm bound is the deck's `V1.M1.EN.1` side value — a rule the deck
  itself lists as unmodeled, so the floor is the pass's convention, not a checked constraint.)
- **The violations are placement-specific and invisible to both tests.** A marker-serializing slice
  run at the pin serialized all 1,620 markers; the 305 `M1.S.*` markers match the summary counts
  byte-identically (16 / 32 / 193 / 64). 270 of the 305 marker bboxes interact with a surviving pad
  placement; 35 are pad-free routed-wire tip pairs. The buckets are tip-topology pairs per the
  deck's Table 3.12.1 (`S.4` tip-to-tip both < 24 nm dominates at 193). Both trim tests are uniform
  across every placement of a cell and neither reads deck spacing, so a pad that is required at one
  placement and too close to a neighbor at another cannot be edited at all; edits are per-cell
  master shapes, never per-instance.

**Upstream disposition.** The standing gap is
[#4508](https://github.com/2AMLogic/klayout-tools/issues/4508) (open): *trim protruding `VIA_*` M1
pad tips to clear `M1.S.2`-`M1.S.5`*, the successor to the closed-as-no-op #4495 the r2–r4 records
cite. Two measured facts from this pass sharpen #4508's acceptance criteria and were posted there
generically (2026-11-17): (1) the pin's `trim_via_pads` already implements #4508's
shrink-to-minimum-enclosure fallback, and it is a mathematical no-op for a pad already inside the
floor — the remaining upstream work is the protruding-tip policy, not the shrink; (2) the family's
markers are placement-specific, so any per-cell-uniform policy (including protruding-tip trimming of
the master cell) fixes a placement's violation only where the same edit is connectivity-safe at
every placement of that cell. From this record on, #4508 is the family's live disposition; the
#4495 citations in the r2–r4 sections above are historical.

For issue #228 this settles its step 2. Envelope consequence: no committed file changed in this
pass, so item 2's attestation (`evidence/item2.r9.json`) stays current, `klt signoff` item 3 stays
**unmet**, and the manifest still cites no record in this directory. Step 1 (`SDT.ACTIVE.AUX.2`,
9,504) is a separate measurement, not taken here.



## Issue #228 step 1: the `SDT.ACTIVE.AUX.2` family is cleared at the source (r8, 2026-11-18)

Record: `lane_column.r8.drc.run-record.json`, with the summary envelopes `slice_routed.r8.envelope.json`
and `lane_column.r8.envelope.json` committed beside it. klt **0.9.2** (the pin, installed into a
throwaway venv on the host python 3.12 — the same uvx-hangs host defect r7 records), `--engine klayout`
with the packaged ASAP7 deck (bytes identical to r5–r7's, `fa303c03...`), the same **267**-id
expectation file as r3–r7 (re-derived from `RULE_IDS` at the pin, byte-identical to r7's), no
`--rules`, no `--waivers`, nothing filtered or relaxed. The eleven earlier records are unedited. The
committed **streams changed** this pass — this record is their new measurement of record, replacing
r7. Still **not clean**; layout results against a predictive PDK, not measurements. Both committed
envelopes re-verify `klt drc --check`: `match`, exit 0 (this host holds the deck at the recorded
absolute path, so unlike r7's envelopes both halves re-verify here).

**The measurement first.** Every leaf cell of the shipped `asap7sc7p5t_28_R.gds` (212 cells) was
placed once on a wide-spaced 40 × 20 µm grid and run through the full deck at the pin;
`SDT.ACTIVE.AUX.2` markers attributed by grid position flag **exactly ten masters**
(AO33x2, OAI22xp33, BUFx4f, CKINVDCx9p33, BUFx4, BUFx2, ICGx5p33DC, ICGx4DC, ICGx6p67DC,
ICGx2p67DC — all `_ASAP7_75t_R`; 23 markers). The rule fires on real shipped-cell geometry (SDT
horizontal edges that coincide with no ACTIVE horizontal edge, deck Table 3.8.1), so **no deck bug**
— nothing filed upstream for this family; the r2–r5 citations of the closed #4496 were deck-side.

**The swap.** The ten masters are excluded from synthesis (`constraints.dont_use` in
`design/synth/slice.synth.json`; ABC re-maps OAI22xp33 → OAI22xp5, BUFx2 → BUFx3/BUFx12f) and the
CTS buffer moves `BUFx4 → BUFx3` in `layout/pnr/slice.pnr.json` because BUFx4 is one of the ten;
everything else in the request is unchanged (same straps, floorplan, tracks, seed 1). The netlist
was re-synthesized, the slice re-routed, the column re-assembled. The routed netlist re-introduces
no deviator (resizer included). One note: `constraints.abc_constr.driving_cell` stays BUFx2 although
BUFx2 is dont_use'd — the driving cell is ABC's input-delay model, not a mapping candidate; no BUFx2
appears in either netlist.

| Rule (slice) | r7 | r8 | | Rule (column) | r7 | r8 |
|---|---|---|---|---|---|---|
| `SDT.ACTIVE.AUX.2` | 594 | **0** | | `SDT.ACTIVE.AUX.2` | 9,504 | **0** |
| `V4.M4.EN.1` | 648 | 644 | | `V4.M4.EN.1` | 10,368 | 10,304 |
| `V4.M5.EN.2` | 12 | 16 | | `V4.M5.EN.2` | 192 | 256 |
| `M1.S.2/.3/.4/.5` | 16/32/193/64 | 24/33/187/50 | | `M1.S.2/.3/.4/.5` | 256/512/3,088/1,024 | 384/528/2,992/800 |
| `M3.S.2` | 15 | 10 | | `M3.S.2` | 240 | 160 |
| `M5.W.3` | 46 | 19 | | `M5.W.3` | 736 | 304 |
| `M4.AUX.1/.2` | 0/0 | **4/4** | | `M4.AUX.1/.2` | 0/0 | **64/64** |
| **Total** | 1,620 | **991** | | **Total** | 25,920 | **15,856** |

The column is again exactly **16 ×** the slice in every rule — the assembly still adds nothing.

**Dispositions.** `SDT.ACTIVE.AUX.2`: cleared. `M1.S.*`: standing #4508 (open). `V4.M4.EN.1` /
`V4.M5.EN.2`: recipe-inherent per r6 (#4499). `M3.S.2`: recipe-inherent per r6 (#6030 closed
completed, residual documented by #6180). `M5.W.3`: route-dependent per r6 (#6453). The one new
family, `M4.AUX.1/2`, is the **off-grid router-M4-line-end mode** r2 attributed to the closed #4501:
a marker-serializing slice run puts all 8 slice markers at two x-positions, both off the deck's
48 nm M4 grid (offsets 37 / 25 nm mod 48) — one cluster per slice. Re-filed generically from this
pass as [#6596](https://github.com/2AMLogic/klayout-tools/issues/6596) (no open issue covered the
mode; r2's measurement that no request field moves it still stands).

**Post-route STA (AC 2).** With the cell swap the routed artifacts changed, so the timing chain was
re-taken append-only: `sta/slice.sta.r7.report.json` (pre-route successor to r5 on the re-synthesized
netlist — honestly worse: setup −0.097 / −0.285 / −0.011 ns at tt/ss/ff, hold positive) and a new
post-route record `sta/slice.sta.routed.report.json` — `klt sta` def-mode over the routed DEF with
the run's post-route SPEF at tt/ss/ff: **setup and hold 0 violations at every corner** at the P&R's
0.5 ns constraint (worst setup slack +0.262 / +0.131 / +0.319 ns). The routed report carries
`annotation_complete: false` (2,518 of 2,712 nets named by the SPEF) — the known net-name-coverage
gap, recorded with the numbers. `regen.py` now also persists the routed DEF and post-route SPEF
beside the GDS/SDF so the record's inputs are committed, hashed files.

**Power delivery (AC 3).** Not regressed: same recipe over a **1.3 % smaller core**
(945.994 → 933.12 µm²); VDD 1,016 → 1,004 stripe segments and 1,085 → 1,072 vias, VSS 1,021 → 1,016
and 1,089 → 1,085, followpins 243 → 240 (VSS 243 unchanged), `missing` 0 before and after — every
delta proportional to the core shrink. `fmax_mhz` 3,731.41 → 4,274.54; setup/hold 0/0 before and
after.

**Signoff consequence.** Both streams changed, so the chain moved with this pass: item 1 re-attested
(`evidence/item1.r11.json`), item 2 re-attested (`evidence/item2.r10.json` over the new column,
companion inventory `attest/item2.r10.json`; `layout/pad_check_record.json` re-ran 34/34
byte-identical), routed-slice LVS re-taken as r16 on the new stream (`evidence/item4-lvs/
slice_routed.r16.*` — still `mismatch`, recorded honestly), item 8 re-pointed and re-attested,
manifest re-pinned, verdict regenerated: `t1_met_count` 11 unchanged. `klt signoff` item 3 stays
**unmet** and the manifest still cites no record in this directory.

## r9: lane column after the #253 `driving_cell` re-synthesis (2026-11-18)

`lane_column.r9.envelope.json`: `klt drc --engine klayout` (klt 0.9.2 pin, packaged `asap7.drc`, the 267-id
expectation set of the r8 envelope, no waivers, no filtering) on the committed `layout/lane_column.gds`
(`sha256:4b7c1aaf...`), which embeds the slice re-routed after `abc_constr.driving_cell` moved to
`BUFx3_ASAP7_75t_R`. Status `violations`, **15,600** violations across 8 rules, coverage assertion
satisfied. **`SDT.ACTIVE.AUX.2`: 0**, from this fresh run. Counts: M1.S.2 576, M1.S.3 528, M1.S.4 2,544,
M1.S.5 704, M3.S.2 160, M5.W.3 528, V4.M4.EN.1 10,304, V4.M5.EN.2 256. `M4.AUX.1/2` (64+64 at r8) are
absent. Versus r8 (15,856): the route-dependent families moved with the re-route. Not clean, and item 3
stays unmet. The routed slice alone was **not** re-run, and `klt drc --check` was **not** run on the
envelope. Its deck is recorded by a machine-local path under a throwaway venv (`/tmp/...`), the same
limitation as the earlier `--engine klayout` records. Layout results against a predictive PDK.

## r10: lane column re-taken on the klayout pin, superseding r9 (2026-11-18, issue #257)

`lane_column.r10.envelope.json`: the same measurement as r9, re-run because **r9 was off-pin**. r9 was taken
with klayout **0.30.13** against the `.github/klayout-version` pin of **0.30.12** and flagged this itself
(`klayout_version_mismatch: true`). r10 pins both: `klayout-tools==0.9.2` and `klayout==0.30.12`
(`uv run --no-project --with ... --with ... klt drc`, the `signoff.yml` invocation), `--engine klayout`,
packaged `asap7.drc` (`fa303c03...`, unchanged), the same 267-id expectation set as r9 (satisfied), no
waivers, no filtering, on the unchanged committed `layout/lane_column.gds` (`sha256:4b7c1aaf...`).
Provenance reads `klayout_version` 0.30.12, `klayout_version_mismatch: false`, `klt_version` 0.9.2.
Result: **15,600** violations across the same 8 rules with identical per-rule counts to r9, and
**`SDT.ACTIVE.AUX.2`: 0** (absent from `rule_counts`), so on this deck and layout 0.30.12 and 0.30.13 agree.
That is one measurement, not a general equivalence claim. r9 is kept unedited (append-only); r10 supersedes
it as the record of the committed column. The deck is recorded by a machine-local uv-cache path, the same
limitation as the earlier `--engine klayout` records; `klt drc --check` was not run. The routed slice alone
was not re-run. Still not clean; layout results against a predictive PDK.

## r11: the in-flow levers measured and the two route-dependent families attributed (2026-11-22, issue #272)

Record: `lane_column.r11.drc.run-record.json`, with `lane_column.r11.envelope.json` (the committed column, summary-only) and
`slice_routed.r11.envelope.json` (the committed routed slice, every marker serialized). klt **0.9.2** (the pin, installed into a
throwaway venv inside the issue worktree), `--engine klayout`, packaged `asap7.drc` (`fa303c03...`, unchanged), the same **267**-id
expectation set as r3–r10 (re-derived at the pin and compared name for name with r10's), no `--rules`, no `--waivers`, nothing filtered
or relaxed. OpenROAD is klt's pinned docker image (`26Q3-1510-g6cb3f2b704`, the engine the committed report records). Both new
envelopes record their deck through a path relative to the checkout and re-verify `klt drc --check` on this host: `match`, exit 0
(the deck leg resolves wherever klt 0.9.2 is installed at that same relative path; elsewhere only the input leg re-verifies). The earlier records are
unedited. **No committed stream changed in this pass.** Still **not clean**; layout results against a predictive PDK, not measurements.

**Control.** `layout/pnr/slice.pnr.json` unmodified, through the same scratch harness `regen.py` uses, reproduces the committed stream
byte for byte: GDS `b961426a...`, DEF, netlist and SPEF identical, SDF different only at its wall-clock DATE line, with the committed
report's fmax, setup/hold 0/0 and every PDN segment and via count. The sweep is measured against that baseline.

**Committed streams re-measured.** Slice `b961426a...` → **975** violations / 8 rules, the routed slice alone under the full deck for
the first time since r8 and exactly one sixteenth of the column in every rule. Column `4b7c1aaf...` → **15,600** / 8 with per-rule
counts identical to r9/r10. `klt drc --check` on r10's own envelope re-hashes the input but reports the deck leg `actual: None`, because
r10 records its deck at a machine-local uv-cache path; the r11 envelopes carry the same deck hash through a path that re-verifies here.

**Sweep (step 1): no in-flow setting clears a family.** Ten place-and-route runs, serially: the control and nine points, each on a
scratch copy of the request that changes only the named fields, routed to scratch and measured at the pin with all markers serialized.
The ninth point, `m1.10off`, keeps a margin-1.10 route whose M5 strap offset was left at the committed value and is off-grid at that core
origin; it is kept because it re-measures the r6 trade exactly. Slice counts; the column has
been exactly 16 × the slice in every rule at every measurement since r2, so slice counts are read as column ÷ 16. The sweep points run
without the post-route extraction pass, which executes after the route stage and rewrites nothing; their timing is the in-flow
post-route estimate (the control ran the full flow and matches the committed `spef_sta` block).

| Point | Request delta | Core origin (nm) | `M1.S.2/.3/.4/.5` | `M3.S.2` | `M5.W.3` | `V4.M4.EN.1` / `V4.M5.EN.2` | New families | Total (Δ) | Setup / hold, power |
|---|---|---|---|---|---|---|---|---|---|
| committed | — | 1026, 1080 | 36/33/159/44 | 10 | 33 | 644 / 16 | — | **975** | 0 / 0, complete |
| `seed2` | `seed` 2 | 1026, 1080 | 26/36/165/34 | 16 | 20 | 644 / 16 | `M4.AUX.1` 4, `M4.AUX.2` 4 | 965 (-10) | 0 / 0, complete |
| `seed3` | `seed` 3 | 1026, 1080 | 30/39/144/56 | 9 | 14 | 644 / 16 | `M4.AUX.1` 4, `M4.AUX.2` 8, `M4.W.3` 2 | 966 (-9) | 0 / 0, complete |
| `seed4` | `seed` 4 | 1026, 1080 | 18/39/159/46 | 15 | 41 | 644 / 16 | — | 978 (+3) | 0 / 0, complete |
| `u35` | `utilization_pct` 35 | 1026, 1080 | 20/44/168/51 | 21 | 46 | 860 / 15 | `M4.AUX.1` 4, `M4.AUX.2` 4 | 1233 (+258) | 0 / 0, not captured |
| `u45` | `utilization_pct` 45 | 1026, 1080 | 18/27/162/52 | 12 | 29 | 608 / 16 | — | 924 (-51) | 0 / 0, complete |
| `m0.95` | `core_margin_um` 0.95 + M5 strap `offset_um` 0.312 | 972, 1080 | 22/29/164/53 | 17 | 16 | 644 / 16 | — | 961 (-14) | 0 / 0, complete |
| `m1.05` | `core_margin_um` 1.05 + M5 strap `offset_um` 0.300 | 1080, 1080 | 27/33/173/52 | 10 | 40 | 648 / 12 | — | 995 (+20) | 0 / 0, complete |
| `m1.10off` | `core_margin_um` 1.10 + M6 `offset_um` 0.330, M5 offset left at 0.306 (off-grid there) | 1134, 1350 | 68/0/102/82 | 6 | 0 | 644 / 16 | `M5.AUX.1` 32 | 950 (-25) | 0 / 0, complete |
| `m1.10` | `core_margin_um` 1.10 + M5 `offset_um` 0.318 + M6 `offset_um` 0.330 | 1134, 1350 | 67/0/98/81 | 6 | 57 | 644 / 16 | — | 969 (-6) | 0 / 0, complete |

Per lever:

- **`seed`** moves only the route-dependent families. Seeds 2 and 3 lower the total but re-introduce the closed-#6596 off-grid
  router-M4 mode (`M4.AUX.1/2`, and `M4.W.3` at seed 3): rejected by the adoption gate. Seed 4 keeps the eight families and raises the
  total by 3: rejected.
- **`utilization_pct` 35** grows the core and with it the recipe-inherent `V4.M4.EN.1` (644 → 860) and adds the M4 mode: rejected. **45** shrinks the core (`V4.M4.EN.1` → 608) and is the lowest total of the sweep
  (924, −51) with the same eight rules, in-flow setup/hold 0/0 and power delivery `complete`: it meets the adoption gate and clears nothing.
- **`core_margin_um`** moves the core origin onto other site phases; each margin is paired with the M5 strap offset (and at 1.10 the M6
  offset) that puts every strap edge back on the deck grid, checked on each routed DEF (`M5` edges ≡ 0 mod 24 nm, `M6` edges ≡ 0 mod
  32 nm; no `M5.AUX.1`/`M6.AUX.1` on any of them). 0.95 (961, −14) and 1.10 (969, −6, with `M1.S.3` absent) are gate-eligible; 1.05 raises the total. `m1.10off` is the r6 trade measured again: `M5.AUX.1` 32 against `M5.W.3` 0, which is also the deck-side reading of `M5.W.3` below (off-grid strap edges cannot pair with an on-grid signal shape).
- **`M5.W.3` is not cleared anywhere**: 20 (`seed2`), 14 (`seed3`), 41 (`seed4`), 46 (`u35`), 29 (`u45`), 16 (`m0.95`), 40 (`m1.05`), 57 (`m1.10`) on the on-grid points, and 0 on the one off-grid point. The r6 observation stands: the
  only offset that ever drove it to zero is the one that puts the strap edges off the grid and buys `M5.AUX.1` instead.

No setting is adopted. The three gate-eligible points lower the total by 5.2 %, 1.4 % and 0.6 % without changing any family's disposition or item 3; adopting one changes the committed streams and pulls the
whole r8 chain (re-route, column re-assembly, LVS re-take, item 2 and 8 re-attest, manifest re-pin, verdict regenerate, post-route STA
re-take), which is not worth landing inside a measurement pass. Recorded as #290 for a decision.

**`M1.S.*` (step 2): every marker is the router's `VIA_VIA12` landing pad, including the 40 "pad-free" boxes.** The r7 split re-taken on
the committed slice reproduces klayout-tools#6992's baseline on the same stream: 40 of 272 marker boxes have no interaction, boundary
contact included, with the M1 of any placed `VIA_*` cell (`M1.S.2` 5, `M1.S.3` 33, `M1.S.4` 0, `M1.S.5` 2). Attribution goes further:

- *Pad removal.* Deleting the single M1 shape of the `VIA_VIA12` cell in a scratch copy of the stream and re-running the full deck gives
  **0** `M1.S.2`–`M1.S.5` markers (from 36 / 33 / 159 / 44) with `M3.S.2`, `M5.W.3`, `V4.M4.EN.1` and `V4.M5.EN.2` unchanged
  (`V1.AUX.1` appears only because V1 is no longer enclosed). The whole family is that pad.
- *No router wire is involved.* The request routes signals on M2–M7 (`set_routing_layers -signal M2-M7`); the routed DEF carries no M1
  signal segment, and the only top-level M1 is the followpin rail. r7's "pad-free routed-wire tip pairs" was an inference from the box
  predicate, not a trace.
- *How a box becomes "pad-free".* In all 33 `M1.S.3` cases (one tie-high master) the pad overlaps the cell's own M1 pin shape 31 nm
  (edge to edge) from the marker. The merged polygon's 77 nm edge, a "side", is split into two tip-length edges (32 and 27 nm), and one
  of them now pairs 25 nm away with a tip edge of the same cell under the 27 nm tip-to-tip limit. In the isolated master that edge stays
  77 nm long, the same pair is a 25 nm side-to-tip pair exactly at the `M1.S.2` limit, and nothing fires: every one of the 212 masters
  of the pinned library placed once on a wide-spaced grid gives **0** `M1.S.*` markers under the full deck (40 violations, the r8
  per-cell result: 23 `SDT.ACTIVE.AUX.2` and 17 isolation-only FEOL findings). The marker box is the 1 nm projection overlap of the two
  edges and lands where neither edge belongs to the pad. The 5 `M1.S.2` boxes (one NOR master, pad 16–27 nm away) and the 2 `M1.S.5`
  boxes (one clocked-inverter master, pad 7 nm away) follow the same pattern.
- *No request field can move them.* The 0.9.2 request has no pin-access or detailed-route field (its routing-adjacent keys are `seed`,
  also passed as `detailed_route -or_seed`, `route_critical_nets_percentage`, `route_congestion_iterations`,
  `route_allow_congestion`, `max_antenna_repair_iterations`, `placement_density`, `io.layer_h`/`layer_v` and `library.route_layers`);
  the generated route stage calls `detailed_route` with `-output_drc`, `-output_maze` and `-or_seed` only and never calls `pin_access`.
  The generic finding is posted on klayout-tools#6992 (its pad-free population is empty on this design once attribution is by geometry).

Upstream state moved while this was measured: #4508 closed completed 2026-11-22 after a before/after on an inverter-chain fixture that
did not reduce the count; its residual #7122 closed completed the same day through PR #7142 (*repair opposing ASAP7 M1 landing pads
without reducing cut coverage*), which is on main but in no published release (latest v0.9.2, 2026-11-15). Whether PR #7142 clears this
block's 272 is **not measured**: this record measures at the pin. From this pass on the family's live dispositions are
klayout-tools#6930 (open: cut the release that carries the unreleased pad fixes) and klayout-tools#6992.

**`M5.W.3`: a deck-side cross-polygon edge pair, not a landing-patch width.** Every `M5.W.3` marker of the committed slice and of all
nine sweep points was attributed against the merged M5 geometry, and in every case the marker box spans two different polygons
(committed 33/33, seed2 20/20, seed3 14/14, seed4 41/41, u35 46/46, u45 29/29, m0.95 16/16, m1.05 40/40, m1.10 57/57); `m1.10off` has no `M5.W.3` marker at all. One
vertical edge belongs to a PDN strap and the facing edge to a separate 24 nm signal landing shape in the gap between two straps,
exactly 336, 384, 432 or 480 nm apart (14, 16, 18 or 20 × 24 nm: strap 216 + router clearance 96/144/192/240 + signal 24). No M5 polygon of that
width exists and no marker box lies inside a single polygon. The cause is the deck: `W.3` is
`track_edges(m, dir).width((w + 0.25).nm, projection)` over the merged layer's edge set, which has no polygon context, so a strap's
outer edge and a signal shape's far edge pair across the empty gap between them. Reproduced on a three-shape layout with the deck's own
expression (KLayout 0.30.12): a 216 nm shape and a separate 24 nm shape 96 nm away next to a real 336 nm shape give two edge pairs, the
real width and the cross-polygon pair; the polygon-aware `m.width(...)` on the same merged region gives the real width only. The count
is route-dependent only through which on-track signal shapes land an even number of tracks from a strap edge, which is also why r6's
off-grid strap offset drove it to zero without touching any signal geometry. Filed as klayout-tools#7226; klayout-tools#6453 (open,
docs-only) keeps the route-dependent count but its landing-patch attribution is superseded.

**Each remaining family, with its open disposition (issue #272 acceptance criterion 2):**

| Family | Column (r11) | Cause | Open issue |
|---|---|---|---|
| `V4.M4.EN.1` / `V4.M5.EN.2` | 10,304 / 256 | PDN wide-V4 stack, recipe-inherent (r6); count = the M2↔M5 stack crossings, so it moves only with core size | 2AMLogic/klayout-tools#6909 |
| `M3.S.2` | 160 | pdngen M2↔M5 stack stubs (r6); same stack | 2AMLogic/klayout-tools#6909 |
| `M1.S.2`–`M1.S.5` | 4,352 | the router's `VIA_VIA12` M1 landing pad merged with cell pin metal (this pass) | 2AMLogic/klayout-tools#6930 (release carrying PR #7142) and #6992 |
| `M5.W.3` | 528 | deck `W.3` cross-polygon edge pair (this pass) | 2AMLogic/klayout-tools#7226 |

Closed or docs-only issues that are history, not dispositions: klayout-tools#4508 and #7122 (closed completed 2026-11-22), #6030
(closed), #6596 (closed; the `M4.AUX.*` mode is absent from the committed column) and #6453 (open, docs-only).

**Signoff consequence.** No file that an attestation or the manifest binds changed (`layout/`, `manifests/`, `sta/` and the item-10
inventory members are untouched), so the item 1, 2 and 8 attestations, the manifest pins, the verdict and the item-10 envelope stay
current. Two envelopes are added here and cited from no manifest entry. `klt signoff` item 3 stays **unmet**, the manifest still cites no
record in this directory, and #19 (the clean-run deliverable) is parked on the four open upstream issues above. A pin bump to a release
that carries the pad repair and the `W.3` fix is the next in-repo step: bump `.github/klt-version`, re-route, re-take the column, update
the table.

## r12: slice and column after the #287 dont_use-27 re-synthesis (2026-11-23)

`slice_routed.r12.envelope.json` and `lane_column.r12.envelope.json`: `klt drc --engine klayout`
(klt 0.9.2 pin, packaged `asap7.drc` `fa303c03...`, the same 267-id expectation set as r11 — satisfied on
both runs, `missing_names`/`unexpected_names` empty — no waivers, no filtering, no `--rules`) on the
re-routed streams of issue #287 / decision 0014 (`constraints.dont_use` extended from 10 to 27 masters:
the 17 klt `KNOWN_UNSUPPORTED_ASAP7_CELLS` joined the ten #228 deviators; the 186 `AOI21x1` instances
re-mapped to `AOI21xp5`/`AOI21xp33`, core 937.786 -> 914.545 um²). The slice envelope serializes every
marker (as r11 did); the column envelope is summary-only (`--max-violations 0`, as r11 was). Both were
taken with klt and klayout on their pin files (`klt_version_mismatch: false`), and both re-verify
`klt drc --check` on this host (deck recorded by the worktree-relative `.venv/...` path).

- **Routed slice** (`layout/slice_routed.gds` `c848a459...`): `violations`, **893** violations across the
  same 8 rule families as r11's 975 — M1.S.2 16, M1.S.3 47, M1.S.4 109, M1.S.5 42, M3.S.2 14, M5.W.3 17,
  V4.M4.EN.1 636, V4.M5.EN.2 12. **`SDT.ACTIVE.AUX.2`: 0** (absent from `rule_counts`). No new family
  appears and none clears; the deltas are the re-route moving the route-dependent counts.
- **Lane column** (`layout/lane_column.gds` `94aef664...`): `violations`, **14,288** violations across the
  same 8 families — M1.S.2 256, M1.S.3 752, M1.S.4 1,744, M1.S.5 672, M3.S.2 224, M5.W.3 272,
  V4.M4.EN.1 10,176, V4.M5.EN.2 192 (r11: 15,600). **`SDT.ACTIVE.AUX.2`: 0**, from this fresh run.
- **Dispositions unchanged.** Every family's cause and open upstream issue is the r11 table above:
  `V4.M4.EN.1`/`V4.M5.EN.2`/`M3.S.2` recipe-inherent (#6909), `M1.S.*` the router's VIA_VIA12 landing pad
  (#6930/#6992), `M5.W.3` the deck's cross-polygon edge pair (#7226). Nothing was waived, filtered or
  re-scoped; r1-r11 are unedited.

**Signoff consequence.** The streams changed, so the netlist-bound chain moved with this pass (items 1, 2,
8 re-attested; LVS re-taken as r20; manifest re-pinned; verdict regenerated — see issue #287). `klt signoff`
item 3 stays **unmet** and the manifest still cites no record in this directory; the two r12 envelopes are
cited from no manifest entry, as before. Layout results against a predictive PDK, not measurements.

## r13: the committed streams and a 0.10.0 re-route on the released klt 0.10.0 deck (2026-12-06, issue #19)

Record: `lane_column.r13.drc.run-record.json`, with `slice_routed.r13.envelope.json` (the committed routed slice, every marker serialized),
`lane_column.r13.envelope.json` (the committed column, summary-only, `--max-violations 0`) and `tx_cell.r13.envelope.json`,
`rx_cell.r13.envelope.json`, `tx_clk_cell.r13.envelope.json`, `rx_clk_cell.r13.envelope.json`. klt **0.10.0** (published 2026-12-05; **not the
pin**: `.github/klt-version` is still 0.9.2; `klayout-tools==0.10.0` installed into a throwaway venv inside the issue worktree),
`--engine klayout`, the packaged `asap7.drc` of 0.10.0 (`82a03bff...`; the pin's deck is `fa303c03...`), KLayout 0.30.12 (the
`.github/klayout-version` pin; klt 0.10.0 reports it was tested against 0.30.13, so every r13 envelope records
`klayout_version_mismatch: true`), a **272**-id expectation set derived with `--list-rule-categories` at 0.10.0 (the r3-r12 267 plus
`V0.M1.EN.1`, `V1.M1.EN.1`, `V1.M2.EN.2`, `V2.M3.EN.2`, `V3.M4.AUX.2`), no `--rules`, no `--waivers`, nothing filtered or relaxed. All six
envelopes re-verify `klt drc --check` at 0.10.0 on this host: `match`, exit 0, input and deck legs both. Earlier records are unedited.
**No committed stream, pin, manifest entry or attestation changed in this pass.** Still **not clean**; layout results against a predictive
PDK, not measurements. **Measured twice.** r13 was first taken on 2026-12-06 on another fleet worker, whose commit never left that host;
every count, input, deck and expectation-file hash and repair counter below was then re-measured on a second worker and agreed, and the
committed envelopes are the second worker's (record, `remeasurement`). Wall times (slice 140 s, column 2,379 s, cells 3 s) were taken
single-threaded on a shared 16-vCPU host at load average 13-18 and are not comparable with earlier records.

**Why this run.** Every upstream issue this directory's dispositions named has closed (`2AMLogic/klayout-tools` #6909, #6992 and #7226 on
2026-11-23; the #7796 parent and its #7798 / #7799 children on 2026-11-24; the release tracker #6930 on 2026-12-06), v0.10.0 is on PyPI, and
#7796's closing note records that this design had no post-merge measurement on the repaired pin. This is that measurement. The pin itself was
not moved in this pass: r13 was taken with `.github/klt-version` at 0.9.2, and the bump to 0.10.0 (#274's step 2) landed afterwards in
PR #412 (merged 2026-12-08).

**The deck moved.** Diffing the two packaged decks (871 -> 913 lines): `W.3` on M4-M7 is now `Region#width` per polygon with `with_angle`
across the track, so the cross-polygon edge pair of r11 is gone (`2AMLogic/klayout-tools#7226`); five rules moved from `unmodeled_rules` to
modeled (the five named above; `unmodeled_rules` 67 -> 62); two helpers for the opposite-sides enclosure and end-cap rules were added.
`PAD.*` is still reported under `coverage.unchecked_rules` wherever the stream has shapes on 96/0 (the column does; the slice and the cells do
not). The 0.10.0 envelope also carries two new blocks, `environment` (the engine binary's hash) and `deck_output`.

**Committed streams on the 0.10.0 deck.** The column `1f6a5b83...` had not been through DRC at any pin: r12 measured `94aef664...`, before
the `tx_cell` resize.

| rule | slice, 0.9.2 deck (r12) | slice, 0.10.0 deck | column, 0.9.2 deck (r12) | column, 0.10.0 deck |
|---|---:|---:|---:|---:|
| `V4.M4.EN.1` | 636 | 636 | 10,176 | 10,176 |
| `V4.M5.EN.2` | 12 | 12 | 192 | 192 |
| `M3.S.2` | 14 | 14 | 224 | 224 |
| `M5.W.3` | 17 | **0** | 272 | **0** |
| `M1.S.2` | 16 | 16 | 256 | 256 |
| `M1.S.3` | 47 | 47 | 752 | 752 |
| `M1.S.4` | 109 | 109 | 1,744 | 1,744 |
| `M1.S.5` | 42 | 42 | 672 | 672 |
| `V1.M1.EN.1` | unmodeled | **7,096** | unmodeled | **116,389** |
| total | 893 / 8 rules | 7,972 / 8 rules | 14,288 / 8 rules | 130,405 / 8 rules |

Seven of the eight families are exactly 16 x the slice and equal to r12; `M5.W.3` is cleared by the deck fix on the untouched stream; and
`V1.M1.EN.1` is new only in the sense that the 0.9.2 deck could not see it.

**`V1.M1.EN.1` (Table 3.13.1, M1 enclosure of V1 on opposite sides, 5 nm and 2 nm), attributed in full.**

- *Routed slice.* 7,096 markers, each an 18 x 18 nm box, and 7,096 of 7,096 overlap the V1 cut of a placed `VIA_VIA12` instance (8,897 such
  landings among 111,869 V1 cuts; none overlaps any other cut). The family is the router's M1 landing pad, as the r11 `M1.S.*` split found.
- *Drawn cells.* `tx_cell` 56 of 56 V1 cuts, `rx_cell` 120 of 120, `tx_clk_cell` 21 of 21, `rx_clk_cell` 16 of 16. In all four every V1 cut
  is an 18 x 18 nm square at the end of an 18 nm-wide M1 vertical: 0 nm of M1 to its left and right and 0 nm beyond it at the wire's end,
  where the rule needs at least 5 nm on one side and 2 nm on the opposite side along one axis. The cause is `layout/gen_cells_gds.py`
  (`WIRE = 18`: the M1 vertical, V0 and V1 are all drawn at that width). This part is this repository's own drawing, not the router's, and
  no klt release changes it.
- *Column.* 116,389 = 16 x 7,096 + 2,853, and 2,853 = 16 x (56 + 120) + 21 + 16: the column's count is exactly the 16 routed slices plus the
  drawn cells, so the assembly itself contributes nothing.

**The committed request re-routed on 0.10.0 (scratch).** `layout/pnr/slice.pnr.json` unmodified (seed 1) through the same scratch harness
`regen.py` uses, `klt place-and-route` 0.10.0, routed to scratch: GDS `e1735f76...` (6,014,578 bytes; not committed, no envelope committed
for it). **Control:** the route stage reproduces the committed routed DEF (`86e61cc4...`) and post-route netlist (`cd4fe2e6...`) byte for
byte; the tied-netlist hash, the OpenROAD engine (`26Q3-1510-g6cb3f2b704`), fmax 3,923.93 MHz, setup/hold 0/0, clock skew 0.00933 ns, die
1,056.3 / core 914.545 um^2, utilization 40.28 %, 22,192 placed components (316 endcaps, 19,286 fillers), every PDN segment and via count
and power delivery `complete` equal the committed report, and `spef_sta` reports setup/hold 0/0 with 2,519 of 2,711 nets annotated, as
committed (worst slack 0.24001 ns against 0.24002). The SPEF and SDF sit outside the control and do differ from the committed ones: the
0.10.0 SPEF has 2,711 `*D_NET` blocks where the committed 0.9.2 file has 2,519 (82,961 lines against 79,002), and the SDF keeps its 60,729
lines with 15,232 of them differing in numbers only, by at most 1.85 ps. So the DEF->GDS merge and its post-merge passes are the only
difference in the routed stream, and they report `power_stack_repair` `repaired` (728 patches: `v4_m4_enclosure` 636/636,
`v4_m5_enclosure` 12/12, `m3_stub_spacing` 80/80), `m4_grid_repair` `clean`, and `via_pad_trim` with `m1_v1_enclosures_repaired` 6,798,
`m1_v1_enclosures_remaining` 269, `m1_landing_pad_wire_pairs_extended` 56 and `m1_landing_pairs_extended` 5.

| rule | committed slice, 0.10.0 deck | slice re-routed on 0.10.0 |
|---|---:|---:|
| `V4.M4.EN.1` | 636 | **0** |
| `V4.M5.EN.2` | 12 | **0** |
| `M3.S.2` | 14 | **0** |
| `M5.W.3` | 0 | 0 |
| `V1.M1.EN.1` | 7,096 | **269** |
| `M1.S.2` | 16 | 1 |
| `M1.S.3` | 47 | 47 |
| `M1.S.4` | 109 | 104 |
| `M1.S.5` | 42 | 1 |
| total | 7,972 / 8 rules | **422 / 5 rules** |

The deck agrees with the flow's own counters rule for rule: `tip_check` reports 1 / 47 / 104 / 1 for `M1.S.2`-`M1.S.5` and the deck's
`V1.M1.EN.1` equals `m1_v1_enclosures_remaining`. What remains is 269 landings that keep no 5 nm / 2 nm enclosure once clearance and
connectivity are preserved (the documented meaning of `remaining`), 104 `M1.S.4` pad-to-neighbour spacings (all 104 pad-attributed), 47
`M1.S.3` on the one tie-cell master r11 described (none pad-attributed, the same count as on the committed stream), and one `M1.S.2` and
one `M1.S.5`. The v0.10.0 request table has no field that reaches any of them. Filed as `2AMLogic/klayout-tools#9122`, with counts only; it
closed the same day as documentation only (klt PR #9126 records the 422-hit residual in the place-and-route guide and adds no repair), so
the remainder again has no open upstream tracker.

**Where each family stands after this pass.**

| Family | Column (r13, 0.10.0 deck) | After a 0.10.0 re-route (slice x 16) | Disposition |
|---|---|---|---|
| `V4.M4.EN.1` / `V4.M5.EN.2` / `M3.S.2` | 10,176 / 192 / 224 | 0 | released (`power_stack_repair`); reaches the committed stream through #394 part B |
| `M5.W.3` | 0 (272 at r12) | 0 | released (the deck's per-polygon `W.3`); gone at any pin >= 0.10.0 |
| `V1.M1.EN.1`, router landing pads | 113,536 | 4,304 | partly released; the remainder has no repair or request field (`2AMLogic/klayout-tools#9122`) |
| `V1.M1.EN.1`, drawn cells | 2,853 | not on the slice | in-repo: the drawn M1 must enclose the drawn V1 (#394 part A) |
| `M1.S.2` / `M1.S.3` / `M1.S.4` / `M1.S.5` | 256 / 752 / 1,744 / 672 | 16 / 752 / 1,664 / 16 | partly released; the remainder as above (`2AMLogic/klayout-tools#9122`) |

**The pin was not moved in this pass.** `klt signoff --check` on the committed manifest and verdict exits 0 at 0.9.2 (`match`) and 3 at 0.10.0
(`drifted`): a verdict regenerated at 0.10.0 keeps every item status and `t1_met_count` (11) but adds per-citation `content_hash` /
`input_verified` fields, reports `content_hash_pin: stale` details on the digital partitions of T1 items 4 and 5 (the drift paths read
`items.7` and `items.9`, positions in the verdict's item array, because their manifest pins are the evidence file's hash where 0.10.0
expects the recorded input hash), and `build.grading_ruleset_id` moved. The bump was to be a signoff-manifest migration with the item 9 and
10 re-attestations, #274's step 2; PR #412 completed it on 2026-12-08, re-attesting items 8, 9 and 10. `spec/ucie-phy.md` section 7 says
"67 other rules are unchecked"; the 0.10.0 deck lists 62, so that sentence moves with the pin; PR #412 did not edit it.

**Signoff consequence.** No file that an attestation or the manifest binds changed (`layout/`, `manifests/`, `sta/` and the item-10
inventory members are untouched), so the item 1, 2, 8, 9 and 10 attestations, the manifest pins, the verdict and the item-10 envelope stay
current. Six envelopes are added under `verification/drc/` and are cited from no manifest entry. `klt signoff` item 3 stays **unmet**.
Layout results against a predictive PDK, not measurements.

**What stood between this directory and a clean run at r13.** In order, as filed from this measurement: the pin bump with its manifest
migration, #274's step 2, completed by PR #412 (merged 2026-12-08); the in-repo layout work filed from the r13 measurement as #394 (enclose
every drawn V1 in M1, then re-route the committed request on klt >= 0.10.0 through the r8 chain), completed on 2026-12-13 (PR #415), which
took the column to 6,752 violations across 5 rules (r14, below); and the 422-per-slice remainder upstream (documented by klt PR #9126 for
`2AMLogic/klayout-tools#9122`; no fix in train at r13). r14-r16 below record the later DRC results on the committed streams, and #19 tracks
the remaining routing prerequisite and the item 3 clean-run evidence.

## r14: drawn-cell V1 enclosure fix and klt 0.10.0 slice re-route (2026-12-13, issue #394)

Record: `lane_column.r14.drc.run-record.json`, with `tx_cell.r14.envelope.json`, `rx_cell.r14.envelope.json`,
`tx_clk_cell.r14.envelope.json`, `rx_clk_cell.r14.envelope.json`, `slice_routed.r14.envelope.json` (every marker serialized), and
`lane_column.r14.envelope.json` (summary-only, `--max-violations 0`). Taken on the repo pin klt **0.10.0** (`.github/klt-version` = 0.10.0
since PR #412), `--engine klayout`, packaged `asap7.drc` (`82a03bff...`), standalone KLayout 0.30.12 (`.github/klayout-version`), full
**272**-id expectation set (satisfied on all six runs, `missing_names` and `unexpected_names` empty), no `--rules`, no `--waivers`, nothing
filtered or relaxed. All six envelopes re-verify `klt drc --check`: `match`, exit 0. Earlier records r1–r13 are unedited. Still **not
clean**; layout results against a predictive PDK, not measurements.

**What changed.**

1. **Part A — drawn TX/RX cells (`layout/gen_cells_gds.py`).** Each M1 vertical meeting a channel V1 cut now extends `V1_M1_ENDCAP = 2` nm
   past the V1 cut at its track end (the wire already provides >= 64 nm >= 5 nm on the opposite side), satisfying `V1.M1.EN.1` without
   introducing any `M1.S.*`, `M1.W.1`, or `M1.A.1` marker. All four cells regenerate deterministically (`gen_cells_gds.py --check` exit 0),
   pass `layout/selftest_cells.py` (which now asserts the 5 nm / 2 nm opposite-side M1 enclosure on every V1 cut), grade **0 violations
   (`status: clean`)** on the full 272-category 0.10.0 deck, and grade `status: match` (0 errors) in `klt lvs` (`tx_cell.r4`, `rx_cell.r3`,
   `tx_clk_cell.r3`, `rx_clk_cell.r3`).
2. **Part B — routed slice and re-assembled column (`layout/pnr/regen.py`, `layout/assemble_column.py`).** `layout/pnr/slice.pnr.json` adds
   `"post_route_sdf_time_unit": "1ns"` (for #274) and was re-routed at the klt 0.10.0 pin. The routed DEF (`86e61cc4...`) and post-route
   netlist (`cd4fe2e6...`) are byte-identical to pre-#394; `layout/slice_routed.gds` hashes `e1735f76...` (matching r13's scratch run byte
   for byte); `layout/slice_routed.sdf` carries `(TIMESCALE 1ns)`; power delivery stays `complete`; `regen.py --check`, `regen.py
   --check-input`, and `assemble_column.py --check` all exit 0; post-route STA (`sta/slice.sta.routed.r4.report.json`) closes 0 setup / 0
   hold violations at tt/ss/ff with `annotation_complete: true` (2,711/2,711 nets); routed-slice LVS was re-taken as
   `evidence/item4-lvs/slice_routed.r21.report.json` (28,784 == 28,784 devices, 6,020 errors — same well-tap residue).

### Per-rule totals (r12 -> r13 -> r14)

| Rule | Slice r12 (0.9.2) | Slice r13 (0.10.0) | Slice r14 (0.10.0) | Column r12 (0.9.2) | Column r13 (0.10.0) | Column r14 (0.10.0) | Disposition |
|---|---:|---:|---:|---:|---:|---:|---|
| `V4.M4.EN.1` | 636 | 636 | **0** | 10,176 | 10,176 | **0** | Cleared by 0.10.0 `power_stack_repair` (636/636) |
| `V4.M5.EN.2` | 12 | 12 | **0** | 192 | 192 | **0** | Cleared by 0.10.0 `power_stack_repair` (12/12) |
| `M3.S.2` | 14 | 14 | **0** | 224 | 224 | **0** | Cleared by 0.10.0 `power_stack_repair` (80/80) |
| `M5.W.3` | 17 | 0 | **0** | 272 | 0 | **0** | Cleared by 0.10.0 deck per-polygon `W.3` |
| `V1.M1.EN.1` | unmodeled | 7,096 | **269** | unmodeled | 116,389 | **4,304** | Drawn cells 2,853 -> **0**; router remainder upstream (`2AMLogic/klayout-tools#9122`, closed as docs) |
| `M1.S.2` | 16 | 16 | **1** | 256 | 256 | **16** | Router remainder upstream (`#9122`, closed as docs) |
| `M1.S.3` | 47 | 47 | **47** | 752 | 752 | **752** | Tie-cell remainder upstream (`#9122`, closed as docs) |
| `M1.S.4` | 109 | 109 | **104** | 1,744 | 1,744 | **1,664** | Router landing-pad remainder upstream (`#9122`, closed as docs) |
| `M1.S.5` | 42 | 42 | **1** | 672 | 672 | **16** | Router remainder upstream (`#9122`, closed as docs) |
| **Total** | **893 / 8** | **7,972 / 8** | **422 / 5** | **14,288 / 8** | **130,405 / 8** | **6,752 / 5** | **Not clean** |

### Drawn cells (r13 -> r14, 0.10.0 deck, 272 categories)

| Cell | r13 (`V1.M1.EN.1`) | r14 (total / rules) | Status | Envelope |
|---|---:|---:|---|---|
| `tx_cell` | 56 | **0 / 0** | `clean` | `tx_cell.r14.envelope.json` |
| `rx_cell` | 120 | **0 / 0** | `clean` | `rx_cell.r14.envelope.json` |
| `tx_clk_cell` | 21 | **0 / 0** | `clean` | `tx_clk_cell.r14.envelope.json` |
| `rx_clk_cell` | 16 | **0 / 0** | `clean` | `rx_clk_cell.r14.envelope.json` |

Every rule count on `layout/lane_column.gds` (`adc1eb86...`) is exactly **16 x** `layout/slice_routed.gds` (`e1735f76...`): 0 violations
from the four drawn cells and 0 from column assembly. `coverage.unmodeled_rules` lists 62 rules and `PAD.*` (96/0) stays unchecked on the
column.

**Signoff consequence.** Items 2 (`evidence/item2.r14.json`), 4 (drawn cell LVS `tx_cell.r4` / `rx_cell.r3` / `tx_clk_cell.r3` /
`rx_clk_cell.r3` and routed-slice LVS `slice_routed.r21`), and 8 (`manifests/evidence/item8.json`) are re-attested, the block manifest is
re-pinned, and the verdict is regenerated (`t1_met_count: 11` unchanged). `klt signoff` item 3 stays **unmet** and no record in this
directory is cited by the manifest: only the upstream 422-per-slice remainder separates this column from a clean run. Layout results against
a predictive PDK, not measurements.

## Issue #20 / decision 0016: re-taken DRC on the 38-excluded, feedthrough-inlined slice and column (r15, 2026-12-13)

Record: `lane_column.r15.drc.run-record.json`, with `slice_routed.r15.envelope.json` (all 406 markers) and `lane_column.r15.envelope.json`
(summary-only, `--max-violations 0`) committed beside it; the four drawn cells (`tx_cell`, `rx_cell`, `tx_clk_cell`, `rx_clk_cell`) did not
change and stay bound by their clean `r14` envelopes. Same pinned `klt 0.10.0` / `klayout 0.30.12` toolchain and full 272-category packaged
ASAP7 deck (`sha256:82a03bff...`), no `--rules`, no `--waivers`, nothing filtered. Earlier records stay untouched. Still **not clean**;
layout results against a predictive PDK, not measurements.

**Why this run exists.** Issue #20 / decision 0016 extended `constraints.dont_use` from 27 to 38 masters (adding klt 0.10.0's 11
`series-order-port-swap` `KNOWN_UNSUPPORTED_ASAP7_CELLS` masters) and expanded the pure-`assign` `lane_rx_des` feedthrough submodule in
`layout/pnr/regen.py`'s scratch staging netlist (under a Yosys formal equivalence gate) so OpenROAD `write_verilog` emits a fully connected
`layout/slice_routed.v` (`2AMLogic/klayout-tools#9892`). Re-synthesizing, re-routing, and re-assembling moved `layout/slice_routed.gds`
(`e1735f76...` -> `d6e2ca5b...`) and `layout/lane_column.gds` (`adc1eb86...` -> `e2d89686...`).

| Rule | Slice r14 (0.10.0) | Slice r15 (0.10.0) | Column r14 (0.10.0) | Column r15 (0.10.0) | Change (column) |
|---|---:|---:|---:|---:|---:|
| `V1.M1.EN.1` | 269 | **266** | 4,304 | **4,256** | −48 |
| `M1.S.4` | 104 | **105** | 1,664 | **1,680** | +16 |
| `M1.S.3` | 47 | **34** | 752 | **544** | −208 |
| `M1.S.2` | 1 | **1** | 16 | **16** | 0 |
| `M1.S.5` | 1 | **0** | 16 | **0** | −16 |
| **Total** | **422 / 5** | **406 / 4** | **6,752 / 5** | **6,496 / 4** | **−256** |

No new rule family appeared, `M1.S.5` cleared to 0, and every rule count on `layout/lane_column.gds` (`e2d89686...`) is again exactly
**16 x** `layout/slice_routed.gds` (`d6e2ca5b...`): 0 violations from the four drawn cells and 0 from column assembly. `klt signoff` item 3
stays **unmet** and no record in this directory is cited by the manifest.

## Issue #27: re-taken DRC after drawn well/substrate taps and column M1-M7 supply routing (r16, 2026-12-13)

Record: `lane_column.r16.drc.run-record.json`, with `tx_cell.r16.envelope.json`, `rx_cell.r16.envelope.json`,
`tx_clk_cell.r16.envelope.json`, `rx_clk_cell.r16.envelope.json`, and `lane_column.r16.envelope.json` (summary-only, `--max-violations 0`)
committed beside it; `layout/slice_routed.gds` (`d6e2ca5b...`) did not change and stays bound by `slice_routed.r15.envelope.json`. Same
pinned `klt 0.10.0` / `klayout 0.30.12` toolchain and full 272-category packaged ASAP7 deck (`sha256:82a03bff...`), no `--rules`, no
`--waivers`, nothing filtered. Earlier records stay untouched. Still **not clean**; layout results against a predictive PDK, not
measurements.

**Why this run exists.** Issue #27 added drawn N+ well-to-VDD and P+ substrate-to-VSS taps (and extended `WELL` to the top rail boundary) in
`layout/gen_cells_gds.py`, and added M1-M7 / V1-V6 column supply routing in `layout/assemble_column.py` joining all 16 slices and 34 drawn
cell instances onto single VDD and VSS electrical islands.

| Stream | sha256 | Status | Violations / rules | Coverage | Envelope |
|---|---|---|---|---|---|
| `layout/cells/tx_cell.gds` | `1d63e01c...` | `clean` | **0 / 0** | 272/272, 0 skipped, 62 unmodeled, 0 unchecked | `tx_cell.r16.envelope.json` |
| `layout/cells/rx_cell.gds` | `f9fdeec7...` | `clean` | **0 / 0** | 272/272, 0 skipped, 62 unmodeled, 0 unchecked | `rx_cell.r16.envelope.json` |
| `layout/cells/tx_clk_cell.gds` | `8d1d90b6...` | `clean` | **0 / 0** | 272/272, 0 skipped, 62 unmodeled, 0 unchecked | `tx_clk_cell.r16.envelope.json` |
| `layout/cells/rx_clk_cell.gds` | `7658f143...` | `clean` | **0 / 0** | 272/272, 0 skipped, 62 unmodeled, 0 unchecked | `rx_clk_cell.r16.envelope.json` |
| `layout/lane_column.gds` | `51a33909...` | `violations` | **6,496 / 4** (`V1.M1.EN.1` 4,256, `M1.S.4` 1,680, `M1.S.3` 544, `M1.S.2` 16) | 272/272, 0 skipped, 62 unmodeled, `PAD.*` (96/0) unchecked | `lane_column.r16.envelope.json` |

All four tapped drawn cells remain **0 violations (`status: clean`)**, and every rule count on `layout/lane_column.gds` (`51a33909...`)
stays exactly **16 x** `layout/slice_routed.gds` (`d6e2ca5b...`, 406 violations across 4 rules): 0 violations from the four drawn cells and
0 from the column M1-M7 supply grid. `klt signoff` item 3 stays **unmet** and no record in this directory is cited by the manifest.

## Issue #435: the released V1 landing wire-tip retraction measured on the routed slice at klt 0.10.9 (scratch, 2026-12-22)

Record: `slice_routed.klt-0-10-9-scratch.drc.compare-record.json`, with `slice_routed.klt-0-10-9-scratch.envelope.json` (all 406 markers) and
the 0.10.9 `place-and-route` report `slice_routed.klt-0-10-9-scratch.pnr.report.json` committed beside it. A **scratch comparison, not a run on
a changed stream**: no committed GDS, pin, manifest or signoff citation changed, and nothing here is T1 item 3 evidence. Earlier records stay
untouched. Layout results against a predictive PDK, not measurements.

**Why this run exists.** Upstream added a third, retracting pass for the paired `V1.M1.EN.1` + `M1.S.4` landing case
([`2AMLogic/klayout-tools#9345`](https://github.com/2AMLogic/klayout-tools/pull/9345), in the published 0.10.9 wheel): once the two add-only
repairs settle, it cuts back the short end of a **top-level wire** facing a landing whose enclosure repair the spacing check refused. Its
fixture clears both markers and reports `via_pad_trim.m1_landing_wire_tips_retracted`. Whether any landing on this slice qualifies was
unmeasured, and #19 leaves the repair of the 406-per-slice residue to separate work.

**What was run.** The scratch harness reused `layout/pnr/regen.py`'s staging functions and kept the outputs. The comparison record's
`inputs` hash for `verification/drc/pnr_at_pin.py` identifies the [harness used for both runs](https://github.com/2AMLogic/asap7-ucie-phy/blob/ebe2b450121854a06346af5497e0612cd3b30220/verification/drc/pnr_at_pin.py).
Tools: klt 0.10.9 (published wheel, `af4268097d...`), OpenROAD `26Q3-1510-g6cb3f2b704` (the
baseline build), the pinned lambdapdk v0.2.17 archive (`ac7e950c...`), the pinned standalone KLayout 0.30.12 binary and the `klayout` module
pinned to 0.30.12.

| Step | Result |
|---|---|
| Baseline reproduction: `layout/pnr/regen.py --check` at klt 0.10.0 | Exit 0. GDS, DEF, SPEF and netlist match the committed bytes. SDF matches after normalizing its `DATE` field. |
| `layout/pnr/regen.py` at klt 0.10.9, committed request unchanged | **exit 1**: `post_route_spef` fails (`klt extract --parasitics ... deck 'asap7' is a FinFET extraction deck; --abstract-cell-lef, --abstract-cells are not supported for FinFET extraction`) and no report is returned |
| Same staging at 0.10.9 with `post_route_spef`, `post_route_sdf` and `post_route_sdf_time_unit` removed from the request copy | exit 0; routed DEF `f9e5ad11...`, merged GDS `d6e2ca5b...`, post-route netlist `b8be98b7...`: **byte-identical to the committed r15 stream**, in two runs (module 0.30.14 and 0.30.12) |
| `klt drc` at 0.10.9, packaged `asap7.drc` (`sha256:82a03bff...`, the same bytes as the 0.10.0 deck), the 272-category assertion of r15 | **406 / 4**, unchanged |

The three removed options switch off only the trailing SPEF and SDF extraction, which runs after the DEF->GDS merge and reads the merged GDS,
so the routed DEF, the GDS and the repair counters do not depend on them. The `post_route_spef` failure is filed upstream as
[`2AMLogic/klayout-tools#10309`](https://github.com/2AMLogic/klayout-tools/issues/10309). It matters to the #417 pin bump: the committed
request sets `post_route_spef: true`, and `regen.py` exits without writing anything when the pass fails.

**Repair counters (klt 0.10.0 -> 0.10.9).** `via_pad_trim.m1_landing_wire_tips_retracted` absent -> **0**;
`m1_v1_enclosures_remaining` 266 -> 266; `m1_v1_enclosures_repaired` 6,857 -> 6,857; `m1_landing_pairs_extended` 1 -> 1;
`m1_landing_pad_wire_pairs_extended` 67 -> 67; `tip_check` 140 (all 105 `M1.S.4` pad-attributed) with an identical marker list;
`power_stack_repair` 728 patches and `m4_grid_repair` clean, both unchanged.

| Rule | Slice r15 (klt 0.10.0) | Slice at klt 0.10.9 | Change |
|---|---:|---:|---:|
| `V1.M1.EN.1` | 266 | **266** | 0 |
| `M1.S.4` | 105 | **105** | 0 |
| `M1.S.3` | 34 | **34** | 0 |
| `M1.S.2` | 1 | **1** | 0 |
| Other 268 categories | 0 | **0** | 0 |
| **Total** | **406 / 4** | **406 / 4** | **0** |

Before and after agree on every one of the 272 categories, and the 406 markers are the same multiset (`rule`, bbox, `source_cell`). The 0.10.9
grader was checked on the committed stream: it returns r15's markers exactly, so both sides are graded alike.

**Why no landing qualifies.** 102 of the 266 `V1.M1.EN.1` landings carry an `M1.S.4` marker abutting the cut; the other 164 carry none. At
all 102 the landing's M1 pad is flush with its 18 x 18 nm cut east and west. Read from the geometry (every M1 shape interacting each abutting
marker, classified by the cell holding the shape), all 102 face **library-cell M1**, a shape inside a standard-cell instance
(`AOI21xp5` 43, `OAI21xp5` 42, `TIEHIx1` 10, `BUFx5` 4, `OA21x2` 2, `BUFx3` 1), and none faces a top-level wire. The released pass cuts back
only the short end of a top-level wire that is a dangling tip and never touches library-cell M1, so the paired wire-tip case it fixes is
absent from this slice. One site to reproduce, in top-cell dbu (0.25 nm): `V1.M1.EN.1` bbox (75852, 9180)-(75924, 9252) on `VIA_VIA12`,
with the `M1.S.4` marker (75764, 9172)-(75852, 9212) west of it across a 22 nm gap, facing an `AOI21xp5_ASAP7_75t_R$VAR1` M1 shape whose
right edge is x = 75764.

**Consequences.** A zero retraction count and no new violation are the measured result: the released repair clears none of the routed-slice
residue, and the column stays at 16 x 406 = 6,496 (r16; not re-run, because the column did not change). LVS and supply connectivity: the
candidate GDS and netlist are the committed bytes, so `evidence/item4-lvs/slice_routed.r23.report.json` (`status: match`, 0 errors,
`power_connectivity.status: match`) already binds them and was not re-run. `klt signoff` item 3 stays **unmet** and no record in this
directory is cited by the manifest. Clearing the residue for #19 now needs a repair for a cut-flush `VIA_VIA12` landing that faces
library-cell M1, or a routing change that avoids one.

## Issue #444: the paired V1 landings traced to pin access, and what the routing flow can and cannot move (scratch, 2026-12-22)

Record: `slice_routed.v1-landing-route.drc.compare-record.json`, with the synthetic reproducer `v1-landing-fixtures.gds` and its
envelope `v1-landing-fixtures.envelope.json` committed beside it. A **scratch investigation, not a run on a changed stream**: no
committed GDS, DEF, pin, manifest or signoff citation changed, `layout/pnr/regen.py` and `slice.pnr.json` are untouched, and nothing
here is T1 item 3 evidence. Earlier records stay untouched. Layout results against a predictive PDK, not measurements.

**Why this run exists.** The #435 record left 102 paired sites: a `V1.M1.EN.1` marker on a `VIA_VIA12` cut abutted by an `M1.S.4`
marker, every one facing library-cell M1, with the released wire-tip retraction reaching none of them. This pass reproduces the
obstruction, names the repair owner, and measures two levers available to the routing flow. The scratch harness
`verification/drc/pnr_at_pin.py` gained two options for it, `--v1-pad-enclosure-um EAST_WEST NORTH_SOUTH` and `--m1-spacing-um`,
which edit the staged scratch copy of the archive's `asap7_tech.lef`; nothing in the repository is written.

**The obstruction, reproduced from the committed stream.** At the #435 example site (top-cell dbu, cut (75852, 9180)-(75924, 9252)),
the M1 and V1 shapes in nm are: the `AOI21xp5` A2 pin, an L whose arm ends at x = 18941 with an 18 nm tall east edge
(y = 2285–2303, top-cell dbu y = 9140–9212); the 10 nm span y = 2293–2303 faces the pad in the spacing marker; the A1 pin bar
(18972, 2230)-(18990, 2360), 18 nm wide, the landed pin; the `VIA_VIA12` pad (18963, 2293)-(18981, 2315), 18 x 22 nm, flush with the
cut west and east; the cut (18963, 2295)-(18981, 2313) on the M1 track x = 18972; and the 18 nm M2 wire ending at the cut's east edge.
The deck reports `V1.M1.EN.1` on the cut and `M1.S.4` (18941, 2293)-(18963, 2303), the 22 nm gap between the arm end and the pad's west
edge.

At all 266 `V1.M1.EN.1` sites, the via pad encloses its cut by 0 nm west and east and 2 nm north and south. Intersecting each cut
with placed standard-cell M1 in `layout/slice_routed.gds` (KLayout 0.30.12) gives 150 cuts with only the east half covered
(9 nm protrudes west) and 115 with only the west half covered (9 nm protrudes east). At the remaining `NAND2xp33_ASAP7_75t_R`
site, library M1 covers only the northwest corner. The cut is (39996, 146268)–(40068, 146340) and the overlap is
(39996, 146304)–(40056, 146340) in top-cell dbu. Of the 102 cuts abutted by an `M1.S.4` marker, 63 protrude west and 39 east.

**Reading.** The library site grid is 54 nm and the M1 track pitch is 36 nm. At the `AOI21xp5` example site, the cut is
centred on the pin bar's west edge at x = 75888 dbu (18972 nm). Its east half overlaps the bar. The gap from the bar to
the A2 arm is 31 nm, the deck's narrow-tip limit. The cut and pad extend 9 nm west into that gap, leaving the 22 nm
`M1.S.4` gap. On that west half, the pad alone supplies 2 nm to the north and south and 0 nm to the west. Neither axis
meets `V1.M1.EN.1`, which requires 5 nm along one complete side and 2 nm along its opposite. The pad
extended 5 nm toward the neighbour leaves 17 nm against the 31 nm limit. This explains the obstruction to the merge's
`via_pad_trim` at the example site. Both in-place pad extensions tested below leave spacing violations.

**Repair owner: the router's pin access, not the DEF->GDS merge.**

- `via_pad_trim` is deck-aware and repairs 6,857 landings by adding metal around cuts the router placed; the 102 paired sites face library-cell M1,
  and the tested in-place pad extensions at the example site leave spacing violations.
- The request exposes no access-point control: at 0.10.0 the generated route stage calls `detailed_route` with `-output_drc`,
  `-output_maze` and `-or_seed` only. OpenROAD `26Q3-1510-g6cb3f2b704` offers `-via_access_layer`,
  `-via_in_pin_bottom_layer`, `-via_in_pin_top_layer`, `-min_access_points` and `-no_pin_access`; none is a request field.
- Pin access is ruled by the tech LEF alone, measured below: an M1 `SPACING` edit changes which access points it accepts (candidate B
  fails at pin access, candidate C passes it). The LEF carries M1 `SPACING 0.018` against the deck's 25-31 nm tip limits and a cut-flush
  `VIA12` M1 rect.
- The merge draws `VIA_VIA12` from the same tech LEF (KLayout's LEF/DEF reader), so a pad edit reaches the merged GDS: candidate D's
  pad measures 18 x 28 nm.

**The legal landing, on a synthetic fixture.** `v1-landing-fixtures.gds` holds six variants of the example site's M1, V1 and M2 boxes
2 um apart in one top cell (generated with the klayout 0.30.12 module; the record lists every box). The committed envelope was written
by the 0.10.9 grader with `--portable-paths` (the 0.10.0 pin has no portable form and would record the deck's host path, decision 0012);
the same deck bytes (`sha256:82a03bff...`) at klt 0.10.0 give the same four markers.

| Variant (pad in nm) | `V1.M1.EN.1` | spacing |
|---|---|---|
| the committed landing (18 x 22, flush west) | flagged | `M1.S.4`, 22 nm |
| wider east and west in place (28 x 22) | clear | `M1.S.4`, 17 nm |
| 5 nm north and south in place (18 x 28) | clear | `M1.S.5`, 22 nm |
| moved one 36 nm M2 pitch north along the bar (18 x 28) | clear | none |
| moved north, LEF pad plus a 2 nm west extension (20 x 22) | clear | none |
| moved north (28 x 22) | clear | none |

The three clean variants of this example move the cut and its M2 landing one pitch along the bar and extend the M1 pad.
Variant v3 adds 3 nm north and south (5 nm enclosure on each side), v4 adds 2 nm west (the bar supplies the opposing
side's enclosure), and v6 adds 5 nm east and west. In a scratch control, restoring only v3's pad to the original 18 x 22 nm
at the moved location (M1 box (91852, 9316)–(91924, 9404) in top-cell dbu) adds a `V1.M1.EN.1` marker at
(91852, 9324)–(91924, 9396). The pinned klt 0.10.0 run satisfies the same 272-category assertion and reports five markers
across the fixture (two enclosure and three spacing). The clear variants demonstrate a local geometry option for the
synthetic example. Fit and connectivity across the 102 placed neighbourhoods remain unverified.

**What was tried.** Same seed, same request, klt 0.10.0 at the pin, the tech-LEF edits below, run through the harness
(`pnr_at_pin.py --v1-pad-enclosure-um ...`, `--m1-spacing-um ...`). Two runs at a time on a shared host.

| Candidate | Tech-LEF edit (scratch) | Outcome |
|---|---|---|
| A | `VIA12` M1 rect `-0.014 -0.011 0.014 0.011` | detailed routing did not converge; stopped by hand at the 16th stubborn-tiles iteration, 25 violations, 37 min (the committed stream converges in 7 iterations) |
| B | A's pad + `LAYER M1 SPACING 0.031` (both lines) | route stage failed in under a minute: `[ERROR DRT-0073] No access point` for **35 pins of 11 masters** |
| C | `LAYER M1 SPACING 0.031`, pad unchanged | pin access passed (no `DRT-0073`); detailed routing did not converge; stopped at the 17th optimization iteration, 767 violations, 30 min |
| D | `VIA12` M1 rect `-0.009 -0.014 0.009 0.014` (5 nm north and south, still flush) | **routed**: converged in 7 iterations, `route_drc_violation_count` 0, post-route netlist byte-identical to the committed `layout/slice_routed.v` |
| E | `LAYER M1 SPACING 0.025`, pad unchanged | pin access passed; detailed routing stalled at 33 violations from its 6th iteration; stopped by hand (see the record) |

B is the limit of an LEF clearance made deck-exact: no landing on those 35 pins satisfies it along the pin's whole length. C and E show
the other limit: an access point is validated against its own instance's shapes, then the route worker measures the placed
neighbourhood (adjacent cells, followpin rails) at the same value and is left with violations no access point can remove.

**Candidate D graded** with the full packaged deck and the 272-name assertion of r15 (`coverage_assertion.satisfied: true`, 0 skipped,
0 unchecked, the same 272 names in the same order):

| Rule | Slice r15 (committed) | Candidate D (scratch) | Change |
|---|---:|---:|---:|
| `V1.M1.EN.1` | 266 | **0** | -266 |
| `M1.S.4` | 105 | **4** | -101 |
| `M1.S.3` | 34 | **36** | +2 |
| `M1.S.2` | 1 | **166** | +165 |
| `M1.S.5` | 0 | **149** | +149 |
| `M1.S.6` | 0 | **1,464** | +1,464 |
| Other 266 categories | 0 | **0** | 0 |
| **Total** | **406 / 4** | **1,819 / 5** | **+1,413 / +1 rule** |

`via_pad_trim` has nothing left to repair (`m1_v1_enclosures_remaining` 266 -> 0, `m1_v1_enclosures_repaired` 6,857 -> 0), and
`power_stack_repair` (728 patches) and `m4_grid_repair` are unchanged. But the 6 nm taller pad brings its corners within the deck's
20 nm corner-to-corner limit of neighbouring M1 and its 28 nm edges into the tip classes. Within 35 nm of the 102 original paired
cut positions, 82 have a candidate-D `M1.S.5` marker (38 of those also have `M1.S.6`), one more has only `M1.S.6`, and 19 have no
marker within that search radius. This is a proximity count across a fresh route; matching the marker to the original gap would require
a geometric comparison. Across the slice, M1 spacing markers rise from 140 to 1,819 (+1,679), including 1,464 `M1.S.6` markers.
**Candidate D is rejected.** Two spacing rule families appear, one enclosure family clears, and total violations rise from 406 to 1,819.

**LVS and supply connectivity of candidate D** (`klt lvs` at 0.10.0, the `evidence/item4-lvs/slice_routed.r23.request.json` request with
the layout and reference pointing at the scratch GDS and netlist): `status: match`, 0 errors, `mismatch_count` 269, nets 15,419 /
15,419 / 15,419 matched, devices 28,826 / 28,826 / 28,826, pins 268 / 266 / 268, `power_connectivity.status: match`,
`body_verification.status: verified` -- the same figures as the committed r23. The report names scratch paths and is not committed;
its fields are copied into the record.

**Consequences.** Nothing is adopted: the pin stays 0.10.0, the committed stream stays at 406 per slice and 16 x 406 = 6,496 on the
column (not re-run, because nothing changed), and `klt signoff` item 3 stays **unmet** with no record here cited by the manifest. The
102 paired sites are attributed to cut-flush landings facing library-cell M1. The example fixture clears the two markers
with a one-pitch move and an extended pad; the routed experiments yielded no acceptable repair. Selecting and enclosing a legal landing
in the placed neighbourhood is router work, filed upstream as
[`2AMLogic/klayout-tools#10349`](https://github.com/2AMLogic/klayout-tools/issues/10349) with the fixture as the reproducer. For #19
the next eligible step is that upstream outcome, or a post-route pass of our own that re-picks access points; neither is measured here.


## Issue #455: klt's `route_pin_access` controls measured on the routed slice (scratch, 2026-12-25)

Record: `slice_routed.route-pin-access.drc.compare-record.json`, with the markers of the one better variant in
`slice_routed.route-pin-access-vip-m1-m2.envelope.json`. A **scratch comparison, not a run on a changed stream**: no committed GDS, pin,
manifest or signoff citation changed, and nothing here is T1 item 3 evidence. Earlier records stay untouched. Layout results against a
predictive PDK, not measurements.

**What was run.** [`2AMLogic/klayout-tools#10349`](https://github.com/2AMLogic/klayout-tools/issues/10349) (the #444 request) added a
`route_pin_access` request field. No release carries it yet, so klt was built from commit `9606caf2` in a throwaway environment and
`pnr_at_pin.py` gained `--route-pin-access JSON`. OpenROAD `26Q3-1510-g6cb3f2b704`, KLayout 0.30.12 (module and binary), the pinned
lambdapdk v0.2.17 archive. The committed request ran unchanged apart from the added field, with no field dropped (the 0.10.9
`post_route_spef` failure of #435 does not occur at this build). Every variant routed to 0 router violations and was graded with the
packaged `asap7.drc` (`sha256:82a03bff...`, the deck behind the committed 406) and the 272-name assertion, satisfied on all five.

**Control (no field).** The GDS, DEF and post-route netlist are byte-identical to the committed stream, the SDF matches after
normalizing `DATE`, and the count is 406 / 4. The SPEF differs from the committed one; the cause was not investigated. So every GDS
difference below is the field's.

| Rule (the other 267 are 0 in every run) | Committed | Control | via-in-pin M1-M2 | `via_access_layer` M1 | `min_access_points` 1 | `min_access_points` 8 |
|---|---:|---:|---:|---:|---:|---:|
| `V1.M1.EN.1` | 266 | 266 | **0** | 266 | 297 | 284 |
| `M1.S.4` | 105 | 105 | **0** | 105 | 112 | 106 |
| `M1.S.3` | 34 | 34 | **85** | 34 | 34 | 36 |
| `M1.S.2` | 1 | 1 | **0** | 1 | 1 | 1 |
| `M1.S.5` (new family) | 0 | 0 | 0 | 0 | 0 | 1 |
| **Total** | **406 / 4** | **406 / 4** | **85 / 1** | **406 / 4** | **444 / 4** | **428 / 5** |
| Against 406 | | same | **better** | same stream | worse | worse |

Field values, in column order: `{"via_in_pin_bottom_layer": "M1", "via_in_pin_top_layer": "M2"}`, `{"via_access_layer": "M1"}`,
`{"min_access_points": 1}`, `{"min_access_points": 8}`.

- **Via-in-pin limited to M1-M2** clears `V1.M1.EN.1`, `M1.S.4` and `M1.S.2`; total violations fall from 406 to 85 and no rule family
  appears. `M1.S.3` rises from 34 to 85 (33 markers shared with the control, 52 new). All 52 new markers touch only the M1 of
  `TIEHIx1` instances, with no via or top-level wire M1 in the marker box. Both `TIEHIx1` variant cells graded alone show 0 violations;
  why the markers appear in context was not determined.
- **`via_access_layer` M1** reaches `detailed_route` (checked in the generated script) and produces the control's GDS byte for byte.
- **`min_access_points`** changes the route and makes the count worse at both values.

**LVS and supply connectivity.** `klt lvs` at the same build, the `evidence/item4-lvs/slice_routed.r23.request.json` request pointed at
each changed scratch stream (via-in-pin and both `min_access_points` runs): `status: match`, 0 errors, nets 15,419 / 15,419 / 15,419,
devices 28,826 / 28,826 / 28,826, `power_connectivity: match`, `body_verification: verified`.

**Consequences.** Nothing is adopted. The pin stays at `.github/klt-version`, the committed stream stays at 406 per slice, and `klt signoff`
item 3 stays **unmet**: the best variant is not clean. Unlike the tech-LEF experiments of #444, the via-in-pin control is a usable lever
for #19; adopting it needs a klt release that carries the field, and the `M1.S.3` residue needs its own explanation. Not done here: the
lane column (no variant was assembled or graded at column level), STA on any variant, and combinations of the controls.

## Issue #438: every DRC invocation from here on takes `--portable-paths` (2026-12-28)

The record gate no longer admits an absolute top-level `deck` in a changed envelope (decision 0012, dated section of the same day).
From this date the invocation of record is the r13–r16 one plus `--portable-paths`:

```
klt drc <gds> --engine klayout --deck-file <asap7.drc> --expect-rule-categories-file <272 ids> \
    --min-klayout-version 0.30.12 --portable-paths -o <envelope> --format json
```

**Measured at the pin** (klt 0.10.12, standalone KLayout 0.30.12, scratch, nothing committed): `layout/cells/tx_clk_cell.gds` against
the packaged deck passed by absolute path. With the flag the envelope records `deck: klayout_tools/decks/asap7.drc`,
`environment.klayout_binary: klayout` and `portable_paths: true`, and both provenance legs exit 0 (`klt drc --check`: `match`, exit 0).
Without the flag the same run records the deck's absolute venv path, `lint-envelope` exits 3 on `deck`, and the changed-record gate
fails — the form r3–r10 were committed in, which passed only on the now-removed exception. Either way the verdict is the same:
`status: clean`, 0 violations, 272 of 272 categories. A deck path relative to the checkout, as r11–r16 recorded, still passes the gate;
the flag is the simpler form, and the one the tool's own report recommends.

**Scope.** No committed stream, envelope or run record changed and no DRC run was taken on a committed layout; item 3 stays **unmet**.
Earlier records are unedited.

## Issue #476: the via-in-pin `M1.S.3` residue explained, and two scratch remedies that grade clean (2026-12-29)

Record: `slice_routed.tie-pin.drc.compare-record.json`, with the envelopes `slice_routed.tie-pin.envelope.json` (the better remedy, slice),
`slice_routed.tie-tielo.envelope.json` (the other), the reproducer `tie-pin-landing-fixtures.gds` / `.envelope.json` and the marker sorter
`sort_tie_markers.py`. A **scratch investigation, not a run on a changed stream**: no committed GDS, DEF, netlist, pin, manifest or signoff
citation changed, and nothing here is T1 item 3 evidence. Layout results against a predictive PDK, not measurements.

**Tools.** klt 0.10.12 (the pin) in a throwaway environment, OpenROAD `26Q3-1510-g6cb3f2b704`, KLayout 0.30.12 (module and binary), the
pinned lambdapdk v0.2.17 archive, the packaged `asap7.drc` (`sha256:82a03bff...`) with all 272 rule names asserted. The via-in-pin M1-M2 run
reproduces #455: the same GDS and DEF bytes and 85 `M1.S.3`.

**The 85 markers, sorted.**

- **Cell pair.** All 85 are inside one `TIEHIx1` instance: the output pin's bottom arm against the cell's own supply-side L. No second cell
  takes part.
- **Orientation and site.** 40 in `r0`, 45 in `m0`, all 85 on even-numbered placement sites (54 nm grid), none on an odd one.
- **Neighbour.** No dependence. Mostly fillers abut the marked cells, and the fixture reproduces the marker with no neighbour at all.
- **Landing.** All 85 marked instances have a via M1 pad at the same cell-local place, (99, 61)-(117, 83) nm; no unmarked instance does.
  The committed stream's 34 markers have the same signature (33 shared with the 85). Via-in-pin picks that landing more often: 85 against
  34, which is the 52 new and 1 gone.

**Cause.** The pin arm's lower edge is long, so it sits legally 25 nm (tip-to-side, `M1.S.2`) from the 32 nm edge of the supply-side L.
The 22 nm tall via pad protrudes below the 18 nm arm and cuts that long edge to 32 nm. Both edges are now in the 24-36 nm tip class, which
needs 27 nm (`M1.S.3`). The marker box holds only cell M1 because the pad is off to one side. It is site-parity dependent because the
36 nm routing tracks meet the 54 nm sites at this offset only on even sites.

**Small example** (`tie-pin-landing-fixtures.gds`, top cell named `slice`, one M1 box per variant, left to right):

| Variant | M1 result |
|---|---|
| `TIEHIx1` alone | clean |
| pad centred at x = 72 nm, at x = 90 nm | `M1.S.5` |
| pad centred at x = 108 nm (the routed landing) | `M1.S.3`, the routed marker |
| pad centred at x = 126 nm | clean |
| `TIELOx1` alone | clean |
| `TIELOx1` with the mirrored pad | `M1.S.3` |

**Remedies.** Both were routed with via-in-pin M1-M2 and graded with the full deck. Each is a new option of `pnr_at_pin.py` that edits
scratch copies only.

- `--tie-hi-pin no-bottom-arm`: the staged LEF moves `TIEHIx1`'s bottom pin arm to `OBS`. The GDS cell is unchanged. **Clean by
  construction** for this trap: all 179 ties are landed on the vertical bar.
- `--tie-hi-via-tielo`: every `TIEHIx1` becomes `TIELOx1` + `INVx1` (the library has no other tie-high cell). Clean, but **by router
  choice**: `TIELOx1` carries the mirrored trap (last fixture row) and nothing keeps the router off it. The rewrite is outside the Yosys
  proof, which reads cells as blackboxes; it rests on the cells' Liberty functions and on the LVS match against the rewritten netlist.

Filler or spacing between tie cells was not routed: both markers' edges belong to one cell, so a neighbour cannot be the cause.
`--tie-hi-pin bar-only` exists in the harness and was not routed.

| | Committed (re-run) | Via-in-pin only | + no-bottom-arm | + `TIELOx1`/`INVx1` |
|---|---:|---:|---:|---:|
| Slice DRC violations | 406 | 85 | **0** | **0** |
| LVS | match | match (#455) | match | match |
| Matched nets / devices | 15,419 / 28,826 | 15,419 / 28,826 | 15,415 / 28,818 | 15,596 / 29,180 |
| SS setup slack at 0.5 ns (ns) | 0.098 | 0.098 | 0.110 | not run |
| SS hold slack (ns) | 0.075 | 0.075 | 0.075 | not run |

LVS has 0 errors and `power_connectivity: match` throughout. The STA is `klt sta` on each variant's DEF and SPEF at tt/ss/ff with the
`sta/slice.sta.routed.json` constraints: no setup, hold or electrical violation at any corner. Its `constraint_completeness` is
`incomplete` (528 unclocked registers, 665 unconstrained endpoints) in all three runs alike, so this is **not timing closure**, and 0.5 ns
is not the 16 GT/s target's sign-off. The no-bottom-arm LEF edit also changes placement and clock-tree buffering (hence the different net
and device counts), so it is a different layout, not a re-route of the same one. The `TIELOx1` run dropped post-route extraction, so it has
no SPEF or STA.

**Lane column: assembled, not fully graded.** The no-bottom-arm slice was routed a second time and matched the recorded GDS, DEF and
post-route netlist byte for byte. `layout/assemble_column.py`, run from a scratch copy of `layout/`, built the 17-lane-cell column (16 data
lanes and the clock lane; GDS `sha256:830020591ce7...`), and `check_pads.py` matches all 34 bump pads. **The full 272-rule deck did not
finish on it**, so there is no column violation count and no column-clean claim:

- Unmodified deck through `klt drc`: stopped at the 4,000 s engine limit on a loaded shared host. A 3-lane column (two data lanes and the
  clock lane) stopped at 1,400 s.
- Partial check with a modified scratch deck (`deep` and `threads(2)` added after `report(...)`): 171 rule categories were reported before
  the 2,400 s limit, all with 0 markers. The committed column under the same deck and limit reported `M1.S.2` 1, `M1.S.3` 34, `M1.S.4` 105
  (the committed slice's counts, since this mode reports a repeated cell once). `V1.M1.EN.1`, the fourth family, and the later rules were
  not reached. This is not a full-deck grade.

**Consequences.** Nothing is adopted and `klt signoff` item 3 stays **unmet**. Adoption for #19 is a follow-up: decide between a LEF edit
carried by `layout/pnr/regen.py` and an upstream control, then re-run the committed stream, column, LVS, STA and SDF. The full-deck column grade is still owed. The tool gap is filed
as [`2AMLogic/klayout-tools#12102`](https://github.com/2AMLogic/klayout-tools/issues/12102).

## Issue #480: the via-in-pin scratch column graded with the full deck (2026-12-30)

Record: `lane_column.tie-pin.drc.run-record.json`, envelope `lane_column.tie-pin.envelope.json`. This closes the column grade that the #476
section above left open. **Nothing is adopted**: no committed GDS, DEF, netlist, pin, manifest or signoff citation changed, the candidate
stayed in scratch, and this is not T1 item 3 evidence. Layout results against a predictive PDK, not measurements.

**Result: `status: clean`, 0 violations (no per-rule counts)**, against 6,496 on the committed column in `lane_column.r16.envelope.json`
(klt 0.10.0, same deck bytes and 272-name expectation).

| Item | Value |
|---|---|
| Slice GDS (rebuilt) | `sha256:db91e240005d28b26a355d7100e3e9bfcdb32f8b3c6a12f46c9e641326d52c4d`, equal to the #476 record (so are DEF, Verilog, SDF and prepared netlist) |
| Column GDS (16 data lanes + clock) | `sha256:830020591ce73606dbd06a042d9f765bbbd043485bdac587ee0897f3a5bd301b`, equal to the #476 scratch column |
| Pads (`check_pads.py`, `lane_column`, `bump_map_target.csv`) | pass, 34/34 |
| Tools | klt 0.10.12 (`90e4f507`), KLayout 0.30.12 (module and binary), OpenROAD `26Q3-1510-g6cb3f2b704` |
| Deck | packaged `asap7.drc`, unmodified, `sha256:82a03bff...` |
| Expectation file | 272 names, `sha256:efc329ab...` |
| Coverage assertion | `satisfied: true`; `missing_names` and `unexpected_names` empty; 272 rules checked, 0 skipped; no layer in the stream without rules |
| DRC wall time | 2,313 s |

Commands (the record has them in full): `pnr_at_pin.py` with via-in-pin M1-M2 and `--tie-hi-pin no-bottom-arm`, then
`layout/assemble_column.py` from a scratch copy of `layout/`, then `klt drc ... --engine klayout --deck-file <asap7.drc>
--expect-rule-categories-file <272 names> --min-klayout-version 0.30.12 --portable-paths --max-violations 0 --timeout-s 6600`
(no `--rules`, no waivers).

**Deck coverage gaps reported by the engine** (so "clean" is limited to what the deck checks): `PAD.*` on 96/0 is unchecked (the DRM
has no rule for that layer), 62 rules are `unmodeled_rules`, and 5 rules are listed `isolation_only_rules`; the lists are in the record.
klt also warns that it was tested against KLayout 0.30.14, not the pinned 0.30.12.

**Run environment note.** The host disk was too full for docker to unpack the OpenROAD image. The pinned image digest was streamed into
scratch instead and its `openroad` binary run directly. The route outputs match the recorded bytes.
