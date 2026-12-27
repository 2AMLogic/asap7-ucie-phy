# layout

Bump map and pad-centre check for the lane column (spec section 3, decision 0002).
**This is a layout check, not a DRC claim.** ASAP7 is predictive; nothing here is fabricated.

## Bump-map conventions

- `bump_map_target.csv` (34 bumps, 45 um pitch, 16 data lanes + clock) and
  `bump_map_fallback.csv` (18 bumps, 55 um pitch, 8 data lanes + clock) are the output of
  `gen_bump_map.py`; regenerate with `gen_bump_map.py [--slice fallback]`. Output is byte-identical across runs.
- Columns: `lane,signal,x_um,y_um`; the lane column is the lane-cell index.
- One column, x = 0. Bump k (k = 0 at the top) is at y = -pitch * k um, so y decreases downward.
- Two bumps per lane cell, TX then RX, top to bottom. Lane cells run top to bottom with the
  clock lane at the centre index (8 of 17 target, 4 of 9 fallback), so the clock bumps are symmetric
  about the column midpoint.
- Signals: `d<i>_tx`, `d<i>_rx`, `clk_tx`, `clk_rx`. Values are `%.3f` um, i.e. whole nm; the layouts are written at dbu 0.00025 um (4 dbu = 1 nm), the
  dbu klt's asap7 deck requires.
- Bumps are shapes on `Pad`, stream layer 96/0.

## Pad-centre check

```
python3 layout/check_pads.py --gds F.gds --top CELL --map layout/bump_map_target.csv --out record.json
```

Centres are bounding-box centres of every 96/0 shape in the flattened top cell. A pad within 1 nm
(inclusive; 4 dbu at the 0.00025 um layout dbu, derived from the layout) of a map entry matches. The JSON record has `status`, `counts` (map, drawn, matched) and
`missing`, `extra`, `misplaced`. Exit 0 on pass only; an unreadable file, missing top cell or zero
96/0 shapes is `fail`.

## Self-test

```
python3 layout/selftest.py
```

Needs `klayout.db` (e.g. the klt tool interpreter or a venv). Builds pads-only GDS files from both
maps: the good layout and a pad moved 1 nm must pass; a pad moved 2 nm (`misplaced`), a deleted pad
(`missing`), an extra pad (`extra`) and an empty layout must fail; pads in a subcell are found.
Exits 0 only if every outcome occurs.

## Drawn TX/RX cells

`gen_cells_gds.py` writes `cells/{tx,rx,tx_clk,rx_clk}_cell.gds` from the device lists in
`design/netlist/*.sp` (which `design/gen_cells.py` renders), so port names and widths follow
`rtl/README.md`. Serializer boundary (spec section 4): `tx_cell` holds the last 2:1 stages and the
output driver, `rx_cell` the input stage and sampler.

```
python3 layout/gen_cells_gds.py [--check | --report]   # needs klayout.db; --check exits 0 / 3 on drift
python3 layout/selftest_cells.py                       # run from layout/ or with it on the path
```

It is run with plain `python3`, not `-I`, because `-I` hides the user-site `klayout` package on
the worker. `selftest_cells.py` also imports `klayout_tools` (it runs klt's asap7 extraction, with the well
or a route layer deleted as negative controls), so run it in the klt tool interpreter. Output is byte-identical across runs (no GDS timestamps).

- **What is drawn**: per device a footprint (Fin 2/0, Active 11/0, N/P select 12/0 and 13/0, Gate 7/0) with
  its own active island (islands never abut, so no diffusion is shared), a dummy gate one 54 nm pitch to the
  left of the gate (the deck wants every gate to have a neighbour), 7 nm fins on a 27 nm pitch, one N or P
  select per row, S/D trench contact SDT 88/0 inside LISD 17/0, and a LIG 16/0 gate contact in the gate
  stripe's extension, offset right so the three M1 verticals keep a 36 nm pitch. NMOS and PMOS rows sit between VSS
  and VDD M1 rails, one Well 1/0 rectangle covers the PMOS row through the VDD rail (leaving one contiguous
  substrate region below), and a right-hand tap column carries drawn substrate-to-VSS (P+ Active/Pselect/SDT/LISD/V0/M1)
  and well-to-VDD (N+ Active/Nselect/SDT/LISD/V0/M1) taps (#27). Every net is routed: V0 18/0 and an M1
  vertical per terminal, V1 21/0 to one M2 20/0 track per multi-terminal net in the channel between the rows;
  VSS/VDD terminals go straight to their rail on M1. Each boundary port and rail is named by a text label on
  M1 text 19/251, the layer klt's deck reads net names from (19/0 text is not read).
- **What is not**: no sizing (cell dimensions are a placement choice, not tuned), and no signal routing from the
  drawn cells to the slice in the column (supply rails are joined in `assemble_column.py`, #27). In LVS, PMOS
  bulk is now verified from drawn n-well tap geometry; NMOS bulk still uses `options.finfet_bulk: {"nmos": "VSS"}`
  because klt's ASAP7 FinFET extractor ties NMOS bulk to its synthesized `vsubs` global.
- **DRC (#64, #394, #27)**: the four cells originally ran clean (0 violations) against the klt 0.8.0 packaged ASAP7 deck
  (263-id expectation file, `verification/drc/components.r2.drc.run-record.json`), where `V1.M1.EN.1` was unmodeled;
  on the klt 0.10.0 deck (`r13`), every drawn V1 cut was flagged (56 / 120 / 21 / 16). `gen_cells_gds.py` now extends
  each channel M1 vertical by `V1_M1_ENDCAP = 2` nm past its V1 cut at the track end (`r14`) and draws N+ well and P+
  substrate taps (`r16`, #27); all four cells grade **0 violations (`status: clean`)** on the pinned klt 0.10.0 packaged
  deck (272-id expectation file, nothing waived, `verification/drc/{tx,rx,tx_clk,rx_clk}_cell.r16.envelope.json`). That is
  a rule check on these cells standing alone, not a column-level or LVS claim; the deck does not check `Pad`, and 62
  rules are listed `unmodeled_rules` in the 0.10.0 run's `coverage` block.
- **Budget**: `--report` prints each cell's bounding box against the spec section 4 lane-cell rows
  (45 x 90 um target, 55 x 110 um fallback). Those are geometric bounding-box areas only; the
  routed-slice share from the sibling P&R issue (#33) is not included. No sizing, rate or
  performance figure is implied (decision 0003).

All drawn streams (`cells/*.gds`, `lane_column.gds`) are at dbu 0.00025 um, which `klt lvs --deck asap7`
requires. The routed slice below is klt output at 0.001 um; `assemble_column.py` converts it on import
(physical geometry preserved) and `slice_routed.gds` itself is not edited.

## LVS of the drawn cells (issue #55)

`klt lvs --deck asap7` of each cell GDS against its committed `design/netlist/*.sp`, one local run per cell
(klt 0.8.1.dev511, KLayout 0.30.12). Requests and reports are in `evidence/item4-lvs/`; each request carries
`options.finfet_bulk {nmos: VSS, pmos: VDD}`.

| cell | status | devices (layout/reference/matched) | nets (layout/reference/matched) |
|---|---|---|---|
| `rx_clk_cell` | match | 8/8/8 | 7/7/7 |
| `tx_clk_cell` | match | 10/10/10 | 9/9/9 |
| `tx_cell` | match | 22/22/22 | 16/16/16 |
| `rx_cell` | match | 52/52/52 | 29/29/29 |

The only mismatch entries are two `device.finfet_bulk_tied` warnings per report: the bulk connectivity is a
caller assertion, not drawn geometry. `power_connectivity` is `unchecked`. No netlist or deck was edited to get
here. This is a tool result for the four cells alone: no DRC claim (#19), no LVS of the routed datapath
(2AMLogic/klayout-tools#4462), and nothing fabricated or measured.

Area (`gen_cells_gds.py --report`, geometric bounding boxes, with drawn taps): `tx_cell` 4.358 um^2, `rx_cell` 10.257 um^2,
`tx_clk_cell` 1.966 um^2, `rx_clk_cell` 1.591 um^2, about 0.11 + 0.25 + 0.05 + 0.04 percent of the 4050 um^2
target lane cell; the 2961 um^2 left after the routed slice is not overrun.

## Routed `slice` (place and route)

`klt place-and-route` of the synthesized `design/netlist/slice_asap7.v` against ASAP7 RVT TT, through
OpenROAD (`openroad` here is the klt Docker wrapper, pinned by image digest). **Layout geometry only:
ASAP7 is predictive and nothing here is fabricated.**

- `pnr/slice.pnr.json` is the request: floorplan, tapcell/endcap, PDN (`M1`/`M2` followpins only), CTS, route
  `M2`-`M7`, seed 1. The `library` block carries what klt has no built-in ASAP7 table for. The M4-M7 track
  offsets (12 nm for M4/M5, 16 nm for M6/M7) put the routed wires on the grid the deck checks
  (2AMLogic/klayout-tools#4493); with offset 0 they sit 12/16 nm off it.
- `pnr/regen.py` rebuilds `slice_routed.gds`, `slice_routed.v`, `slice_routed.sdf` and `pnr/slice.pnr.report.json` from the committed netlist and the
  pinned lambdapdk archive (`spec/asap7-bringup.md`); `regen.py --check` gates the routed GDS, DEF and SPEF
  and the post-route netlist and SDF: exit 0 if all five reproduce byte-for-byte, 3 if any drifted. The one
  exception is the SDF's wall-clock `(DATE ...)` stamp from STA — the only line a two-run measurement showed
  varying (issue #235) — compared with that line normalized and the rest byte-exact
  (`sdf_without_date`; self-test `python3 -I layout/pnr/test_sdf_normalize.py`). Run it as
  `python3 -I layout/pnr/regen.py`; it takes about 10 minutes, nearly
  all in the route stage. It stages the pinned `asap7.layermap` so klt's DEF->GDS merge puts routing on the ASAP7
  stream numbers (without it: sequential numbers on top of Gate/Gcut/Active; `verification/drc/README.md`). Run from the repo root with `$TMPDIR` under a path the `openroad` wrapper mounts.
- `pnr/regen.py --check-input` is the cheap staleness check: pure Python, no klt, OpenROAD, KLayout or PDK, a
  second or so. It hashes `tie_constants(<netlist>)` and compares it with `slice.pnr.report.json`
  `provenance.input.content_hash`: exit 0 on a match, 3 if the netlist changed since the stream was routed (both
  hashes printed, remedy `python3 -I layout/pnr/regen.py`), 2 on missing or unparseable input. Self-test: `python3 -I layout/pnr/test_check_input.py`.
- Result (report `slice.pnr.report.json`, klt 0.10.12, OpenROAD 26Q3-1510, regenerated from the netlist re-synthesized in
  `6f8f329`): stage reached `route`, `route_drc_violation_count` 0 (detailed route converged in 7 iterations at 0.10.12,
  1286 / 166 / 170 / 3 / 1 / 1 / 0 violations, to the DEF the 0.10.0 run reached in 4, 1237 / 114 / 118 / 0 -- byte-identical,
  #467), `antenna_violation_count` 0, 316 tapcells
  and 316 endcaps, power delivery **`complete`** since #66 (the `M5`/`M6` straps the earlier `partial` verdict had
  dropped are in the request; `power.placed.status: complete`).
  Footprint 23.835 um x 45.670 um (`klt stats` bbox), 1088.5 um^2 (report `die_area_um2`), against the 45 um x 90 um / 4050 um^2 lane-cell budget (spec section 4): about
  2961 um^2 is left for the drawn TX/RX cells. The stream is 6,089,122 bytes, sha256
  `d6e2ca5bb89cddd2c3c48f1da3dc740d03f72985d8338e746c3bcb3d6cc623c7` (the decision-0016 stream, unchanged by
  #417 and #467; the `27dbfd1d...` figure quoted here before was record r8's, #149); `regen.py --check` reproduces it
  byte-for-byte. Cell census (method in `spec/asap7-bringup.md`, #20): 2594 logic cells in the layout against
  2743 in `design/netlist/slice_asap7.v`, summed absolute per-cell difference **221** (previous stream: 2211),
  the residue being clock-tree and repair buffer sizing that place-and-route adds. The earlier stream's hash
  (`b264dd56...`) and the pre-#149 stream's (`eae888dc...`) remain cited by the append-only `attest/` and
  `evidence/` records of runs made on them. `layout/lane_column.gds` instances the routed slice and was
  re-assembled for this stream, so `assemble_column.py --check` exits 0.
- **Pin geometry (issue #149).** `regen.py` stages the pinned lambdapdk `base/apr/asap7.layermap` through
  `pin_geometry_on_drawing()`, which adds a `<M> PIN <layer> 0` entry for every routing metal that declares
  both a `NET` and a `PIN` purpose. The pinned map sends the top-level DEF `PINS` rectangle *and* its name
  label to the metal's pin purpose alone (`M4 PIN 40 251`, `NAME M4/PIN 40 251`), which klt's ASAP7
  extraction deck reads as a label layer only -- so no top-level pin label sat on a conductor and `klt lvs`
  extracted 2 top-level pins against 266 in the reference. With the entry the rectangle is also real routing
  metal under its own label and all 268 extract. It only adds geometry; the pin-purpose entry stays, and
  placement, routing and the P&R report's violation counts are unchanged. Self-test: `python3 -I
  layout/pnr/test_layermap.py`. Mechanism, measurements and the upstream filing: `spec/asap7-bringup.md`.

Assumptions and workarounds, all inputs to the flow and none a PDK-supplied value or a sign-off claim:

- **Wire RC** is ORFS's published ASAP7 signal-layer figure (`flow/platforms/asap7/setRC.tcl`, master as of
  2026-10-27: 2.65684e-2 kohm/um, 1.6579e-1 fF/um, entered as pF), because the pinned tech LEF has no `RESISTANCE`.
  It steers placement-time repair only; timing numbers come from post-route STA (#21), not from this report.
- **Antenna diode**: the ASAP7 LEF has no antenna data and no `ANTENNACELL`, but klt requires one and OpenROAD
  rejects a zero-area diode. `regen.py` names `TIEHIx1` and gives it a placeholder `ANTENNADIFFAREA` in a scratch
  copy of the LEF. With no antenna rules no net can violate, so no diode is inserted; the committed stream
  contains no PDK change.
- **Tie cells**: klt synthesize has no ASAP7 tie-cell entry, so the committed netlist ties 102 async-set pins to
  `1'h1`, which TritonRoute will not route. `regen.py` rewrites them to `TIEHIx1`/`TIELOx1` in a scratch copy;
  the committed netlist is unchanged, so the routed stream's netlist differs from it by those tie cells.
- **Liberty**: the merge in `design/synth/regen.py` drops the SEQ group's `delay_template_7x7` and
  `power_template_7x7`, so OpenSTA discards every flop timing arc. `pnr/regen.py` adds the missing templates.
  The synthesis merge is left as is (it does not read those tables).
- Tapcell distance 25 um, filler `FILLER`/`FILLERxp5` and CTS buffer `BUFx4` are ORFS's ASAP7 choices; none is tuned.

Tool gaps filed at `2AMLogic/klayout-tools`: no ASAP7 tie-cell entry (#4273), no way to route a library with no
antenna cell (#4274), `wire_rc` capacitance unit documented wrongly (#4275), Liberty template loss on a hand merge
(comment on #4242), no ASAP7 track offsets matching the deck grid (#4493), PDN straps that fail the deck (#4494),
router V1 pads that fail the M1 tip rules (#4495), `SDT.ACTIVE.AUX.2` inside shipped cells (#4496).

## Lane column (assembly and item-2 attestation)

`assemble_column.py` writes `lane_column.gds` (top `lane_column`): 17 lane cells at 90 um pitch
(16 data lanes plus the clock lane at index 8), 34 pads of 25 um on `Pad` 96/0 at the
`bump_map_target.csv` centres (45 um bump pitch). A data lane cell holds the routed `slice` and the
`tx_cell`/`rx_cell`; the clock lane cell holds `tx_clk_cell`/`rx_clk_cell`. Pads live inside the lane
cells, so `check_pads.py` finds them only by flattening. Each data lane cell (`lane_cell_<i>`) places the slice
on a multiple of 192 nm (lcm of the 48 nm and 64 nm M4-M7 pitches) in x and y, so the router metal keeps the
deck's grid origin: the 90 um lane pitch is not a multiple of 192 nm, so the slice sits up to 96 nm from its
nominal spot in some lanes. `--check` exits 0 / 3 on drift; run it with
`python3` (needs `klayout.db`), output is byte-identical across runs.

**Layout geometry only.** The slice and the drawn cells are placed, not connected to each other, and no DRC-clean
or column-level LVS result is claimed (the cell-level LVS is above; the DRC record is
`verification/drc/lane_column.r2.drc.run-record.json`: 8,208 violations remain). The 34-pad `pad_check_record.json`
(`status: pass`) is a pad-centre comparison against the bump map, not a rule check: klt's ASAP7 deck
does not check `Pad` (2AMLogic/klayout-tools#3807), and abutment of the lane-cell seam is not DRC-checked
(2AMLogic/klayout-tools#4226 covers a single tileable cell, not this column). Nothing is fabricated.

```
python3 layout/check_pads.py --gds layout/lane_column.gds --top lane_column \
  --map layout/bump_map_target.csv --out layout/pad_check_record.json
klt signoff --attest 2 --input layout/lane_column.gds --generator "python3 layout/assemble_column.py" \
  --regenerated-hash sha256:<hash of a fresh assemble> -o evidence/item2.json
```

`attest/item2.json` pins the column and its input streams by sha256. `evidence/item2.json` was produced
with klt `0.8.1.dev497+g74e41260c360`: the pinned `0.8.0` has no `--attest 2` producer, but it grades the
envelope (`klt signoff --manifest`) the same way, and the committed verdict was rendered with `0.8.0`.

**Record r6 (issue #93).** The routed slice was regenerated at `output_dbu_um` 0.00025 um from the current netlist, so
`layout/lane_column.gds` changed. `attest/item2.r6.json` / `evidence/item2.r6.json` supersede r5 (kept as history) and
are the records cited by the manifest. `evidence/slice_routed.dbu-control.json` records a same-netlist control (with and
without `output_dbu_um`): the flattened geometry is identical on all 29 layers after rescaling. The change from the r5
stream is regenerated routing from the newer netlist, not the dbu. DRC figures are not re-measured here.

**Record r7 (issue #114).** The routed slice was re-routed (issues #109, #115; `layout/slice_routed.gds` sha256
`eae888dc...`), so `layout/lane_column.gds` was regenerated with `assemble_column.py` (`--check` exits 0, output
byte-identical across two runs); `check_pads.py` still passes on 34 pads and `selftest.py` passes.
`attest/item2.r7.json` / `evidence/item2.r7.json` supersede r6 (kept as history, untouched) and are the records cited by
the manifest. DRC and LVS figures are not re-measured here. Layout geometry only; ASAP7 is predictive.

**Record r8 (issue #149).** The routed slice was re-generated with the pin-geometry layer-map fix
(`layout/slice_routed.gds` sha256 `27dbfd1d...`), so `layout/lane_column.gds` was re-assembled with
`assemble_column.py` (`--check` exits 0); `check_pads.py` still passes on 34 pads (record byte-identical to
r7's) and `selftest.py` passes. `attest/item2.r8.json` / `evidence/item2.r8.json` supersede r7 (kept as
history, untouched) and are the records cited by the manifest. Placement and routing did not change -- only
the DEF->GDS merge -- so the P&R report's `route_drc_violation_count` 0, `antenna_violation_count` 0 and
clock skew 0.00771 ns are unchanged. DRC figures are not re-measured here; the LVS re-run on this stream is
`evidence/item4-slice-attempt.r12.json` (still `mismatch`). Layout geometry only; ASAP7 is predictive.

**Record r9 (issue #66).** The M5/M6 power grid was restored in `layout/pnr/slice.pnr.json` (the klt
`asap7sc7p5t` recipe transcribed explicitly, M5 strap offset 0.306 um -- see
`verification/drc/lane_column.r5.drc.run-record.json` for why the preset form is unreachable here and why
the offset deviates), so `layout/slice_routed.gds` was regenerated (`regen.py --check` reproduces it
byte-for-byte; power delivery in `slice.pnr.report.json` is now `complete`, 1,016/1,021 `STRIPE`
segments) and `layout/lane_column.gds` was re-assembled (`--check` exits 0; `layout/slice_routed.gds`
sha256 `cc4a7c72...`, column sha256 `66179d88...`). Placement is unchanged: the tied netlist hash in the
P&R report is byte-identical and so is the committed routed netlist `slice_routed.v`. `check_pads.py`
still passes on 34 pads (record byte-identical to r8's). `attest/item2.r9.json` /
`evidence/item2.r9.json` supersede r8 (kept as history, untouched) and are the records cited by the
manifest. The routed metal moved around the new straps, so the post-route SDF changed with this
regeneration; the DRC re-measurement on both streams is the r5 record above (still not clean; the
grid's residual families are reported there). The routed-slice LVS was re-taken on the regenerated
stream as `evidence/item4-lvs/slice_routed.r15.report.json` (the path-gate-clean r15 of the re-take;
8,043 errors, still `mismatch`), and the PDK provenance that the portable-path form drops is
reconstructed in the r15 addendum of `verification/drc/README.md`. Layout geometry only; ASAP7 is
predictive.

**Record r17 (issue #417, klt 0.10.12).** The pin moved to klt 0.10.12, which withholds item 2 unless every layout
stream the cited LVS and ERC reports ran on is attested ([klayout-tools#9884](https://github.com/2AMLogic/klayout-tools/issues/9884)):
the r16 single-stream envelope over `layout/lane_column.gds` conflicted with the per-cell and routed-slice reports.
`evidence/item2.r17.json` therefore attests the set of six streams — `lane_column.gds`, `slice_routed.gds` and the
four drawn cells, the same six `attest/item2.r16.json` lists — each with the three built-in checks (18/18 at
klt 0.10.12 and KLayout 0.30.12), and `attest/item2.r17.json` is its companion inventory. No stream changed (the six
hashes are r16's). A set attestation carries no regeneration claim, so r16's `assemble_column.py` claim is not
repeated; `assemble_column.py --check` still exits 0 and remains the column's reproduction gate. r16 is kept as
history. `layout/pnr/regen.py` completes at 0.10.12, `post_route_spef` included: the routed GDS, DEF and post-route netlist
reproduce byte for byte, and the post-route SPEF but for its `*VERSION` header line (`0.10.0` → `0.10.12`;
[klayout-tools#11544](https://github.com/2AMLogic/klayout-tools/issues/11544)). The post-route
SDF klt 0.10.12 writes differs from the committed one
([klayout-tools#11545](https://github.com/2AMLogic/klayout-tools/issues/11545)), so `regen.py --check` exits 3 at this pin: 4,183 `IOPATH` lines
differ (96% of them by under 1 ps at typ, the largest by about 9 ps) and every `TIMINGCHECK` line differs (min, typ and
max are now distinct where 0.10.0 wrote them equal), from the same netlist, DEF and parasitics. At r17 the committed
`slice_routed.sdf` and `slice_routed.spef` therefore stayed the 0.10.0 artifacts that the routed STA records and the item 7
loopback were taken on; record r18 regenerates them at the pin.

**Record r18 (issue #467, klt 0.10.12).** `layout/pnr/regen.py` was re-run at the pin and the routed artifacts were
regenerated together: `slice_routed.sdf`, `slice_routed.spef` and `slice.pnr.report.json`. The routed DEF (`f9e5ad11...`),
post-route netlist (`b8be98b7...`) and merged GDS (`d6e2ca5b...`) are byte-identical to r17's; the SPEF differs only in its
`*VERSION` header (`97fe8374...` -> `ed0d5570...`); the SDF is `7721bef8...` (was `4d468af8...`). Before the regeneration
`regen.py --check` exited 3 at the pin (the first drift it reported: the SPEF); after it a fresh check exits 0, so the five
artifacts reproduce byte for byte at klt 0.10.12 (the SDF with its `(DATE ...)` line normalized). The initial check, the
regeneration and the confirming check were three independent runs (klt 0.10.12, OpenROAD `26Q3-1510-g6cb3f2b704`,
KLayout 0.30.12), and the #456 control route re-run at the pin a fourth: every one produced the same DEF, netlist and GDS.
The route stage converged in 7 iterations where the 0.10.0 run took 4, to the same DEF. No layout stream changed, so
r17 stands as the item-2 record and the DRC and LVS records that bind `slice_routed.gds` stand.

The SDF change is the propagated clock (klayout-tools#10681, first in v0.10.11): after `cts`, klt declares the `route`,
corner-sweep and `post_route_spef` sessions' clocks propagated, and `write_sdf` runs in the last. Measured with one
engine, DEF, SPEF and Liberty per corner ([`sta/README.md`](../sta/README.md), #467;
[`evidence/sdf-clock-mode.r1.json`](../evidence/sdf-clock-mode.r1.json)): the ideal-clock SDF reproduces all 23,012
entries of the 0.10.0 file and the propagated-clock SDF all 23,012 of this one; the 163 `CLK -> QN` arcs of the
`clk`-domain flops move by +8.46 to +9.07 ps at typ, 4,020 `IOPATH` entries downstream of them by under 0.5 ps, and the
2,640 `SETUP` / `HOLD` / `REMOVAL` / `RECOVERY` entries of those flops by up to 13.19 ps; the 512 `rx_clk`-domain flops
and every `WIDTH` are unchanged. The P&R report's in-flow timing moved with the clock mode -- setup 0.24328 -> 0.23863 ns,
hold 0.05125 -> 0.04949 ns, Fmax 3895.33 -> 3826.02 MHz, power 0.645 -> 0.6279 mW, clock skew 0.00948 -> 0.00597 ns, and
its `spef_sta` block 0.23909 -> 0.2339 ns (`clock_mode: propagated` is now recorded at report, stage and `spef_sta`
level) -- while the standalone `klt sta` records over the same DEF and SPEF, which declare ideal clocks, are unchanged
(`sta/README.md`). The report also carries 0.10.12's additive fields (`timing_coverage.unclocked_registers` 528 with
its warning, the `power.straps[]` echo, `clock_mode` per stage) and records KLayout 0.30.14, the module the pinned wheel
resolves (0.30.12 at r17). The result bullet above also drops three figures that had outlived their stream: the tapcell
and endcap counts were 316 / 316, power delivery `complete` (#66) and the stream `d6e2ca5b...` (#20) already in the
r17 report.
