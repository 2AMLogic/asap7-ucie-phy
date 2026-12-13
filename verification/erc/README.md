# Supply ERC (T1 item 11, ERC half)

`klt erc` supply-spec runs for the drawn TX/RX cells and the assembled lane column. Every figure is a
tool result against the predictive ASAP7 model: layout and ERC only, nothing fabricated or measured.

- Specs, append-only:
  - [`supply.r1.json`](supply.r1.json) (historical: one `ties[]` entry, `nwell_tie` on VDD, M1..M6).
  - [`supply.r2.json`](supply.r2.json) (historical: both `nwell_tie` and `substrate_tie`, M1..M6, before drawn taps and column supply routing).
  - [`supply.r3.json`](supply.r3.json) (current): declares VDD and VSS `kind: "supply"`, stackup Gate (`7/0`), LISD (`17/0`),
    M1..M7 with their `*/251` label layers (covering all P&R strap layers M1/M2/M5/M6 plus the column M7 supply trunks),
    vias V0..V6, both physical tap classes in `ties[]`:
    - `nwell_tie` (Well `1/0`; tap = Active `11/0` inside Nselect `12/0` and SDT `88/0`; connected through LISD to VDD),
    - `substrate_tie` (`well_layer: null`, `well_complement_of: ["1/0"]`, i.e. the die outside the N-well; tap = Active `11/0` inside Pselect `13/0` and SDT `88/0`; connected through LISD to VSS),
    and `"common_native_substrate": true`.
- Pins: klt **0.10.0** (`.github/klt-version`) and KLayout **0.30.12** (`.github/klayout-version`), run from the repo root
  with repo-relative inputs and `--deck asap7`.

```
K="uv run --no-project --with klayout-tools==$(cat .github/klt-version) --with klayout==$(cat .github/klayout-version) klt"
$K erc --validate-spec verification/erc/supply.r3.json
$K erc layout/lane_column.gds verification/erc/supply.r3.json --deck asap7 --findings-only --omit-antenna-tables --format json > verification/erc/lane_column.r3.report.json
$K erc layout/cells/tx_cell.gds verification/erc/supply.r3.json --deck asap7 --findings-only --omit-antenna-tables --format json > verification/erc/tx_cell.r3.report.json
# likewise rx_cell, tx_clk_cell, rx_clk_cell
$K erc --check verification/erc/<stream>.r3.report.json --rerun   # status: match for all five
```

The `r1` and `r2` specs and ten historical reports are preserved untouched as append-only evidence. The `r3`
reports below are the current evidence cited by `manifests/asap7-ucie-phy.json`; each replays `status: match`
at the pinned toolchain.

## Physical basis for `common_native_substrate: true`

ASAP7 (lambdapdk `v0.2.17`, predictive 7 nm FinFET DRM 1p7, `asap7.lyp`) is a single-well bulk FinFET
process with no deep N-well or buried substrate-isolation layer (`klayout_tools/decks/asap7.py` leaves
`substrate_isolation` unset). All PMOS devices sit inside drawn N-well (`1/0`), junction-isolated from
the substrate and tied to `VDD` through drawn N+ well taps (`nwell_tie`: `Active 11/0 & Nselect 12/0 & SDT 88/0`
inside `well 1/0`, connected via `LISD -> V0 -> M1`). All NMOS devices sit outside `well 1/0` in a single
shared native p-substrate, tied to `VSS` through drawn P+ substrate taps (`substrate_tie`:
`Active 11/0 & Pselect 13/0 & SDT 88/0` outside `well 1/0`, connected via `LISD -> V0 -> M1`, plus the
316 `TAPCELL_ASAP7_75t_R` instances per routed slice).

Because ASAP7's extraction deck defines no substrate-isolation layer, `klt erc` cannot derive isolation
islands from the stream alone and requires either `ties[].isolation_boxes` (for isolated tubs, which
ASAP7 does not have) or `common_native_substrate: true` (asserting that all non-well substrate taps
share one common native substrate body `vsubs`). With qualifying drawn taps present in every stream,
`klt erc` runs the substrate body-merge short pass (`erc.supply_short.substrate` in `erc_coverage.checked`),
verifies zero cross-supply shorts across every well body and `vsubs`, and honestly records the assertion
in `erc_coverage.checked_by_assertion` (`["erc.supply_short.substrate"]`) and `provenance.common_native_substrate: true`.

## Results (`r3`, current)

| Stream | VDD islands | VSS islands | `missing_tie` (`nwell_tie` / `substrate_tie`) | `unconnected_net` | `supply_short` (metal / substrate) | `floating_gate` | Substrate bodies checked |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `layout/cells/tx_cell.gds` | 1 of 1 | 1 of 1 | 0 (0 / 0) | 0 | 0 / 0 | 44 | 2 (1 well + `vsubs`) |
| `layout/cells/rx_cell.gds` | 1 of 1 | 1 of 1 | 0 (0 / 0) | 0 | 0 / 0 | 104 | 2 (1 well + `vsubs`) |
| `layout/cells/tx_clk_cell.gds` | 1 of 1 | 1 of 1 | 0 (0 / 0) | 0 | 0 / 0 | 20 | 2 (1 well + `vsubs`) |
| `layout/cells/rx_clk_cell.gds` | 1 of 1 | 1 of 1 | 0 (0 / 0) | 0 | 0 / 0 | 16 | 2 (1 well + `vsubs`) |
| `layout/lane_column.gds` | 1 of 1 | 1 of 1 | 0 (0 / 0) | 0 | 0 / 0 | 8740 | 1299 (1298 wells + `vsubs`) |

On every `r3` stream:

- Both tie classes (`erc.missing_tie:["nwell_tie"]`, `erc.missing_tie:["substrate_tie"]`), both supply
  connectivity checks (`erc.net_connectivity:["VDD"]`, `erc.net_connectivity:["VSS"]`), and both halves of
  supply-short checking (`erc.supply_short`, `erc.supply_short.substrate`) appear in `erc_coverage.checked`.
- `erc_coverage.skipped` is `[]` and `erc_coverage.inapplicable` is `[]`.
- `erc_coverage.checked_by_assertion` is `["erc.supply_short.substrate"]` (disclosing the
  `common_native_substrate: true` assertion above; neither tie uses `tap_boxes`), and
  `erc_coverage.checked_by_well_assertion` is `["erc.missing_tie:[\"substrate_tie\"]"]` (disclosing that
  `substrate_tie` uses `well_layer: null` + `well_complement_of: ["1/0"]` for the native p-substrate,
  since ASAP7 draws no substrate layer).
- `provenance.deck` binds the pinned `asap7` extraction deck by content hash.
- `erc_coverage.layers_in_stream_without_declaration` (narrowed by `--deck asap7` to conducting and texted
  layers): `[]` on all four standalone drawn cells, and `["1/251", "3/251"]` on `layout/lane_column.gds`
  (the well/pwell pin text layers inside shipped ASAP7 standard cells; zero undeclared conducting layers).
- `erc.floating_gate` findings (44, 104, 20, 16, and 8,740) remain because `klt erc`'s spec model cannot
  express LIG (`16/0`) landing directly on Gate (`7/0`) on ASAP7 (`docs/cli/erc.md`). They are signal-side
  findings, not waived (`floating_gate_allowed` is not set), and item 11 grades supply continuity/shorts/ties
  only.
- **Textless label-layer warnings (stderr disclosure)**: `klt erc` warns on stderr when a declared
  `label_layer` carries no text anywhere in the analysed top cell (not carried in the report JSON). At klt
  0.10.0 + KLayout 0.30.12:
  - Standalone drawn cells (`tx_cell`, `rx_cell`, `tx_clk_cell`, `rx_clk_cell`): 6 warnings each (`M2` `20/251`,
    `M3` `30/251`, `M4` `40/251`, `M5` `50/251`, `M6` `60/251`, `M7` `70/251`; only `M1` `19/251` carries
    the cell rail and port text).
  - `layout/lane_column.gds`: 2 warnings (`M3` `30/251` and `M5` `50/251`; `M1`, `M2`, `M4`, `M6`, and `M7`
    all carry text in the column).
  No committed number is affected: VDD and VSS match through the texted layers and resolve 1 of 1 island on
  every stream.

## Historical baseline (`r1` / `r2`, preserved)

| Stream (`r2`, klt 0.9.2) | VDD islands | VSS islands | `missing_tie` (`nwell_tie` / `substrate_tie`) | `unconnected_net` | `floating_gate` |
| --- | --- | --- | --- | --- | --- |
| `layout/cells/tx_cell.gds` | 1 of 1 | 1 of 1 | 3 (1 / 2) | 0 | 44 |
| `layout/cells/rx_cell.gds` | 1 of 1 | 1 of 1 | 3 (1 / 2) | 0 | 104 |
| `layout/cells/tx_clk_cell.gds` | 1 of 1 | 1 of 1 | 3 (1 / 2) | 0 | 20 |
| `layout/cells/rx_clk_cell.gds` | 1 of 1 | 1 of 1 | 3 (1 / 2) | 0 | 16 |
| `layout/lane_column.gds` | 50 (expected 1) | 50 (expected 1) | 34 (34 / 0) | 2 (VDD, VSS) | 8836 |

(`r1` declared only `nwell_tie`: 1 `missing_tie` per cell, 34 on the column; island and `unconnected_net` counts
were identical. On `r1` and `r2`, `erc.supply_short` carried `substrate_isolation_undecidable`.)

## Grading (T1 item 11)

`manifests/asap7-ucie-phy.json` cites the `r3` ERC reports under item 11:

- **`11.digital`**: `verification/erc/lane_column.r3.report.json`, `layout/pnr/slice.pnr.report.json`
  (`power.pdn: true`, `power.tapcell_master: TAPCELL_ASAP7_75t_R`, strap layers `M1`, `M2`, `M5`, `M6` all in
  `supply.r3.json`), and `evidence/item4-lvs/slice_routed.r23.report.json` (`status: match`,
  `power_connectivity.status: match`). Grades **`met`**.
- **`11.analog`**: four grouped `[erc, lvs]` citations pairing each drawn cell's `r3` ERC report with its
  refreshed item-4 LVS report (`tx_cell.r5`, `rx_cell.r4`, `tx_clk_cell.r4`, `rx_clk_cell.r4`; each LVS
  matches with both `VDD` and `VSS` paired in `net_correspondence`). All 4/4 groups pass; grades **`met`**.
