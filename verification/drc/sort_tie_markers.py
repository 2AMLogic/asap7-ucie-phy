#!/usr/bin/env python3
"""Sort a slice's M1.S.3 markers against its TIEHIx1 instances (issue #476; needs klayout.db).

    sort_tie_markers.py SLICE.gds ENVELOPE.json

Prints which TIEHIx1 instance owns each marker, by orientation and placement-site parity, the
cells abutting the marked instances, and the router M1 landing on every instance's output pin in
cell-local dbu (0.25 nm). Writes nothing."""
import collections
import json
import sys

import klayout.db as db

SITE = 216      # dbu, 54 nm
TIE_WIDTH = 648  # dbu, three sites
ROW = 1080      # dbu, 270 nm
PIN_LEFT = 268  # dbu, the left end of the output pin's bottom arm


def main(gds, envelope):
    ly = db.Layout()
    ly.read(gds)
    top, m1 = ly.cell("slice"), ly.layer(19, 0)
    with open(envelope) as f:
        marks = [v for v in json.load(f)["violations"] if v["rule"] == "M1.S.3"]

    # Router M1: top-level shapes plus the M1 of the VIA_* cells.
    router = db.Region(top.shapes(m1))
    rows = collections.defaultdict(list)
    for inst in top.each_inst():
        name, t = inst.cell.name, inst.trans
        if name.startswith("VIA"):
            router += db.Region(inst.cell.begin_shapes_rec(m1)).transformed(t)
        else:
            # a mirrored placement's origin is the top of its row
            rows[t.disp.y - (ROW if t.is_mirror() else 0)].append((t.disp.x, name, inst))
    router.merge()

    def width(cell):  # from the 18 nm tall supply rails
        return max(s.bbox().width() for s in cell.shapes(m1).each()
                   if not s.is_text() and s.bbox().height() == 72)

    table, neighbours, landings = (collections.Counter() for _ in range(3))
    assigned = set()
    for row in rows.values():
        row.sort(key=lambda r: r[0])
        for j, (x, name, inst) in enumerate(row):
            if not name.startswith("TIEHI"):
                continue
            t = inst.trans
            mine = [i for i, v in enumerate(marks)
                    if v["bbox"]["left"] == x + PIN_LEFT
                    and inst.bbox().bottom <= v["bbox"]["bottom"] <= inst.bbox().top]
            assigned.update(mine)
            parity = "even" if (x // SITE) % 2 == 0 else "odd"
            table["m0" if t.is_mirror() else "r0", parity, len(mine)] += 1
            if mine:
                for side, k in (("left", j - 1), ("right", j + 1)):
                    if not 0 <= k < len(row):
                        neighbours[side, "row end", None] += 1
                        continue
                    x2, name2, other = row[k]
                    gap = x - (x2 + width(other.cell)) if side == "left" else x2 - (x + TIE_WIDTH)
                    neighbours[side, name2.split("$")[0].replace("_ASAP7_75t_R", ""), gap] += 1
            pin = max((s.polygon for s in inst.cell.shapes(m1).each()
                       if not s.is_text() and s.bbox().left == PIN_LEFT),
                      key=lambda p: p.bbox().right).transformed(t)
            local = [p.bbox().transformed(t.inverted())
                     for p in router.interacting(db.Region(pin)).each()]
            landings[len(mine), tuple(sorted((b.left, b.bottom, b.right, b.top) for b in local))] += 1

    print(f"markers {len(marks)}, on a TIEHIx1 pin arm {len(assigned)}")
    print("(orientation, site parity, markers) -> instances")
    for key, n in sorted(table.items()):
        print("  ", key, n)
    print("(side, neighbour, gap dbu) of marked instances -> count")
    for key, n in neighbours.most_common():
        print("  ", key, n)
    print("(markers, router M1 boxes on the output pin) -> instances")
    for key, n in landings.most_common():
        print("  ", key, n)


if __name__ == "__main__":
    main(*sys.argv[1:])
