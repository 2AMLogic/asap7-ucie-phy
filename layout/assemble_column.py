#!/usr/bin/env python3
"""Assemble the lane column GDS (needs klayout.db; run as `python3`).

Instances the routed `slice` (layout/slice_routed.gds) and the drawn TX/RX cells
(layout/cells/*.gds) into one lane cell per bump-map lane index, and draws the
bump pads on Pad (stream layer 96/0) at the centres in layout/bump_map_target.csv.

    assemble_column.py              write layout/lane_column.gds
    assemble_column.py --new-slice  write using the producer's new layout/slice_routed.gds
    assemble_column.py --check      verify slice and column, exit 3 on drift

Layout geometry only: a placement of committed streams under a bump grid with
M1-M7 column supply routing connecting every slice and drawn cell onto unified
VDD and VSS nets. Signal routing between the slice and drawn cells is out of
scope, and no DRC-clean or column-level LVS claim is made (spec section 3).
ASAP7 is predictive.

Lane cell i is 45 um wide and 90 um tall (spec section 4 target row); its two
pads (TX at local y 0, RX at local y -45 um) are drawn inside the lane cell, so
the pad check must flatten the hierarchy. Lane i is placed at y = -90 um * i.
The clock lane (index 8) holds the clock cells only, no slice.
"""
import argparse
import csv
import pathlib
import sys
import tempfile

import klayout.db as db

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layout_store

MAP = HERE / "bump_map_target.csv"
OUT = HERE / "lane_column.gds"
TOP = "lane_column"
DBU_UM = 0.00025  # klt's asap7 deck requires this dbu
SLICE_DBU_UM = 0.00025  # klt place-and-route output (request field output_dbu_um); no rescale on import
UM = 4000  # dbu per um
NM = UM // 1000  # dbu per nm
PITCH = 45 * UM
CELL_H = 2 * PITCH
CELL_W = 45 * UM
PAD = 25 * UM
PAD_LAYER = (96, 0)
M1, M1_LABEL = (19, 0), (19, 251)
V1, M2, V2, M3, V3 = (21, 0), (20, 0), (25, 0), (30, 0), (35, 0)
M4, V4, M5, V5, M6, M6_LABEL = (40, 0), (45, 0), (50, 0), (55, 0), (60, 0), (60, 251)
V6, M7, M7_LABEL = (65, 0), (70, 0), (70, 251)
CLOCK_INDEX = 8
LANES = 17

# Placement inside a lane cell, lower-left corners in dbu, local frame where the
# lane's TX pad is at (0, 0) and its RX pad at (0, -PITCH).
# The routed slice's M4-M7 sit on the deck's metal grid (tracks at 48/48/64/64 nm pitch from the
# slice origin, regen.py), so the slice origin must land on a multiple of lcm(48, 64) = 192 nm in
# the stream. Lane cells are 90 um apart, which is not a multiple of 192 nm, so the slice is
# placed at the multiple nearest its nominal spot (at most 96 nm away) in each lane cell.
METAL_GRID = 192 * NM  # dbu
SLICE_NOMINAL = (-22 * UM, -66 * UM)
TX_AT = (2 * UM, -22 * UM)
RX_AT = (2 * UM, -50 * UM)
CLK_TX_AT = (-20 * UM, -40 * UM)
CLK_RX_AT = (2 * UM, -40 * UM)

# Column M7 vertical supply trunks in global nm (width 96 nm = 3 * 32 nm, on 32 nm M7 grid).
# Left pair runs over every data lane's slice M6 straps and lane 8's tx_clk_cell;
# right pair runs over every lane's tx_cell, rx_cell, and lane 8's rx_clk_cell.
LEFT_TRUNKS = {"VSS": (-19712, -19616), "VDD": (-19456, -19360)}
RIGHT_TRUNKS = {"VSS": (2304, 2400), "VDD": (2560, 2656)}


def box_nm(shapes, x0, y0, x1, y1):
    shapes.insert(db.Box(x0 * NM, y0 * NM, x1 * NM, y1 * NM))


def slice_m6_straps(ly, slice_c):
    """Return {net: [(y0_nm, y1_nm), ...]} for VDD/VSS M6 power straps in slice_c."""
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(ly, slice_c, []))
    m6 = l2n.make_polygon_layer(ly.layer(*M6), "m6")
    m5 = l2n.make_polygon_layer(ly.layer(*M5), "m5")
    v5 = l2n.make_polygon_layer(ly.layer(*V5), "v5")
    txt = l2n.make_text_layer(ly.layer(*M6_LABEL), "m6_txt")
    for layer in (m6, m5, v5):
        l2n.connect(layer)
    l2n.connect(m6, v5)
    l2n.connect(v5, m5)
    l2n.connect(m6, txt)
    l2n.extract_netlist()
    circuit = l2n.netlist().circuit_by_name(slice_c.name)
    out = {}
    for net_name in ("VSS", "VDD"):
        nets = [n for n in circuit.each_net() if net_name in n.expanded_name().split(",")]
        if len(nets) != 1:
            raise SystemExit("slice %s: expected 1 M6 cluster, found %d" % (net_name, len(nets)))
        polys = l2n.polygons_of_net(nets[0], l2n.layer_of(m6)).merged()
        ys = []
        for p in polys.each():
            b = p.bbox()
            if (b.left % NM) or (b.bottom % NM) or (b.right % NM) or (b.top % NM):
                raise SystemExit("slice %s M6 strap not on whole nm" % net_name)
            ys.append((b.bottom // NM, b.top // NM))
        out[net_name] = sorted(ys)
    return out


def cell_m1_rails(ly, cell):
    """Return {net: (x0_nm, y0_nm, x1_nm, y1_nm)} for VDD/VSS M1 rails in a drawn cell."""
    li_m1 = ly.layer(*M1)
    li_lbl = ly.layer(*M1_LABEL)
    m1_boxes = [s.bbox() for s in cell.shapes(li_m1).each() if s.is_box() or s.is_polygon()]
    out = {}
    for s in cell.shapes(li_lbl).each():
        if s.is_text() and s.text.string in ("VDD", "VSS"):
            pt = db.Point(s.text.x, s.text.y)
            hits = [b for b in m1_boxes if b.contains(pt)]
            if len(hits) != 1:
                raise SystemExit("%s: expected 1 M1 rail under %s label, found %d"
                                 % (cell.name, s.text.string, len(hits)))
            b = hits[0]
            out[s.text.string] = (b.left // NM, b.bottom // NM, b.right // NM, b.top // NM)
    if set(out) != {"VDD", "VSS"}:
        raise SystemExit("%s: missing VDD/VSS M1 rails" % cell.name)
    return out


def add_power_grid(ly, top, slice_c, cells, slice_at):
    """Route DRC-clean M1..M7 supply connections joining every slice and drawn cell."""
    sh = {ld: top.shapes(ly.layer(*ld))
          for ld in (V1, M2, V2, M3, V3, M4, V4, M5, V5, M6, V6, M7, M7_LABEL)}
    slice_straps = slice_m6_straps(ly, slice_c)
    rails = {name: cell_m1_rails(ly, cell) for name, cell in cells.items()}

    trunk_y_top = -9000
    trunk_y_bot = -(CELL_H // NM) * (LANES - 1) - 67000
    for trunks in (LEFT_TRUNKS, RIGHT_TRUNKS):
        for net, (tx0, tx1) in trunks.items():
            box_nm(sh[M7], tx0, trunk_y_bot, tx1, trunk_y_top)
    for net, (tx0, tx1) in LEFT_TRUNKS.items():
        sh[M7_LABEL].insert(db.Text(net, db.Trans(((tx0 + tx1) // 2) * NM, -9500 * NM)))

    def via_tower(rail_nm, tx0, tx1):
        rx0, ry0, rx1, ry1 = rail_nm
        if tx0 < rx0 + 200 or tx1 > rx1 - 200 or (ry1 - ry0) < 40:
            raise SystemExit("cell rail %r cannot host tower under trunk (%d, %d)"
                             % (rail_nm, tx0, tx1))
        m5_x0 = ((tx0 + 12 + 47) // 48) * 48
        if m5_x0 < tx0 or m5_x0 + 24 > tx1:
            raise SystemExit("M5 track %d outside M7 trunk (%d, %d)" % (m5_x0, tx0, tx1))
        xv = m5_x0 + 12
        yv = (ry0 + ry1) // 2
        m4_y0 = round((yv - 12) / 48) * 48
        m6_y0 = round((yv - 48) / 32) * 32
        box_nm(sh[V1], xv - 9, yv - 9, xv + 9, yv + 9)
        box_nm(sh[M2], xv - 18, yv - 18, xv + 18, yv + 18)
        box_nm(sh[V2], xv - 9, yv - 9, xv + 9, yv + 9)
        box_nm(sh[M3], m5_x0 - 8, min(yv - 9, m4_y0) - 8, m5_x0 + 32, max(yv + 9, m4_y0 + 24) + 8)
        box_nm(sh[V3], m5_x0, m4_y0, m5_x0 + 24, m4_y0 + 24)
        box_nm(sh[M4], m5_x0 - 24, m4_y0, m5_x0 + 48, m4_y0 + 24)
        box_nm(sh[V4], m5_x0, m4_y0, m5_x0 + 24, m4_y0 + 24)
        box_nm(sh[M5], m5_x0, min(m4_y0, m6_y0) - 24, m5_x0 + 24, max(m4_y0 + 24, m6_y0 + 96) + 24)
        box_nm(sh[V5], m5_x0, m6_y0, m5_x0 + 24, m6_y0 + 96)
        box_nm(sh[M6], tx0 - 32, m6_y0, tx1 + 32, m6_y0 + 96)
        box_nm(sh[V6], tx0, m6_y0 + 32, tx1, m6_y0 + 64)

    for i in range(LANES):
        lane_y_nm = -(CELL_H // NM) * i
        y_vss_m6 = round((lane_y_nm - 10240) / 32) * 32
        y_vdd_m6 = y_vss_m6 + 256
        for net, ym6 in (("VSS", y_vss_m6), ("VDD", y_vdd_m6)):
            lx0, lx1 = LEFT_TRUNKS[net]
            rx0, rx1 = RIGHT_TRUNKS[net]
            box_nm(sh[M6], lx0 - 32, ym6, rx1 + 32, ym6 + 96)
            box_nm(sh[V6], lx0, ym6 + 32, lx1, ym6 + 64)
            box_nm(sh[V6], rx0, ym6 + 32, rx1, ym6 + 64)
        if i != CLOCK_INDEX:
            _, sy = slice_at(i)
            sy_nm = lane_y_nm + sy // NM
            for net in ("VSS", "VDD"):
                tx0, tx1 = LEFT_TRUNKS[net]
                for y0_nm, y1_nm in slice_straps[net]:
                    yc = sy_nm + (y0_nm + y1_nm) // 2
                    box_nm(sh[V6], tx0, yc - 16, tx1, yc + 16)
            for cell_name, (ox, oy) in (("tx_cell", TX_AT), ("rx_cell", RX_AT)):
                ox_nm, oy_nm = ox // NM, lane_y_nm + oy // NM
                for net in ("VSS", "VDD"):
                    rx0, ry0, rx1, ry1 = rails[cell_name][net]
                    via_tower((ox_nm + rx0, oy_nm + ry0, ox_nm + rx1, oy_nm + ry1), *RIGHT_TRUNKS[net])
        else:
            for cell_name, (ox, oy), trunks in (
                ("tx_clk_cell", CLK_TX_AT, LEFT_TRUNKS),
                ("rx_clk_cell", CLK_RX_AT, RIGHT_TRUNKS),
            ):
                ox_nm, oy_nm = ox // NM, lane_y_nm + oy // NM
                for net in ("VSS", "VDD"):
                    rx0, ry0, rx1, ry1 = rails[cell_name][net]
                    via_tower((ox_nm + rx0, oy_nm + ry0, ox_nm + rx1, oy_nm + ry1), *trunks[net])


def load(path, dbu_um):
    ly = db.Layout()
    ly.read(str(path))
    if abs(ly.dbu - dbu_um) > 1e-12:
        raise SystemExit("%s: dbu %g, expected %g" % (path, ly.dbu, dbu_um))
    return ly


def import_tree(dst, path, name, dbu_um=DBU_UM):
    src = load(path, dbu_um)
    top = src.cell(name)
    new = dst.create_cell(name)
    new.copy_tree(top)  # rescales physical geometry when dbu differs
    return new


def build(slice_path):
    entries = list(csv.DictReader(open(MAP, newline="")))
    if len(entries) != 2 * LANES:
        raise SystemExit("bump map has %d rows, expected %d" % (len(entries), 2 * LANES))
    ly = db.Layout()
    ly.dbu = DBU_UM
    slice_c = import_tree(ly, slice_path, "slice", SLICE_DBU_UM)
    cells = {n: import_tree(ly, HERE / "cells" / (n + ".gds"), n)
             for n in ("tx_cell", "rx_cell", "tx_clk_cell", "rx_clk_cell")}
    pad = ly.layer(*PAD_LAYER)

    def lane_cell(name, parts):
        c = ly.create_cell(name)
        for cell, (x, y) in parts:
            c.insert(db.CellInstArray(cell.cell_index(), db.Trans(x, y)))
        h = PAD // 2
        for y in (0, -PITCH):
            c.shapes(pad).insert(db.Box(-h, y - h, h, y + h))
        return c

    def slice_at(i):
        """Slice origin in lane i's local frame: the nominal one, moved onto the metal grid."""
        lane_y = -CELL_H * i
        snap = lambda v: round(v / METAL_GRID) * METAL_GRID
        return (snap(SLICE_NOMINAL[0]), snap(lane_y + SLICE_NOMINAL[1]) - lane_y)

    data = {i: lane_cell("lane_cell_%d" % i, [(slice_c, slice_at(i)), (cells["tx_cell"], TX_AT),
                                              (cells["rx_cell"], RX_AT)])
            for i in range(LANES) if i != CLOCK_INDEX}
    clk = lane_cell("lane_cell_clk", [(cells["tx_clk_cell"], CLK_TX_AT),
                                      (cells["rx_clk_cell"], CLK_RX_AT)])
    top = ly.create_cell(TOP)
    for i in range(LANES):
        c = clk if i == CLOCK_INDEX else data[i]
        top.insert(db.CellInstArray(c.cell_index(), db.Trans(0, -CELL_H * i)))
    add_power_grid(ly, top, slice_c, cells, slice_at)
    # The bump map is the authority: every pad drawn must sit on a map row.
    want = sorted((round(float(e["x_um"]) * UM), round(float(e["y_um"]) * UM)) for e in entries)
    got = []
    it = top.begin_shapes_rec(pad)
    while not it.at_end():
        c = it.shape().bbox().transformed(it.trans()).center()
        got.append((c.x, c.y))
        it.next()
    if sorted(got) != want:
        raise SystemExit("assembled pads do not match %s" % MAP.name)
    return ly


def write(ly, path):
    opt = db.SaveLayoutOptions()
    opt.format = "GDS2"
    opt.gds2_write_timestamps = False
    opt.gds2_libname = "asap7_ucie_phy_lane_column"
    ly.write(str(path), opt)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify the selected slice and assembled column")
    mode.add_argument("--new-slice", action="store_true",
                      help="write from a new layout/slice_routed.gds before recording its manifest")
    args = parser.parse_args(argv)
    try:
        if args.new_slice:
            path = layout_store.ROOT / layout_store.SLICE
        else:
            path = layout_store.slice_input(check=args.check)
        ly = build(path)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 3
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp) / OUT.name
            write(ly, t)
            if not layout_store.matches(OUT, t.read_bytes()):
                print("drifted: %s" % OUT, file=sys.stderr)
                return 3
        return 0
    write(ly, OUT)
    bb = ly.cell(TOP).bbox()
    print("%s: %d lane cells, bbox %.3f x %.3f um" % (OUT.name, LANES, bb.width() * DBU_UM, bb.height() * DBU_UM))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
