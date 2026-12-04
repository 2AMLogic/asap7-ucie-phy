#!/usr/bin/env python3
"""Regenerate the design/sim/<cell>.osdi.sp netlists with klt's BSIM-CMG adapter.

Re-runs the OSDI adaptation decision 0010 records for each of the four drawn
cells (`klayout_tools.asap7_bsimcmg.adapt_extracted_netlist`, the same call
that produced the committed files): design/netlist/<cell>.sp in,
design/sim/<cell>.osdi.sp out. Without it an adapted netlist would keep an
outdated topology if its cell moved while `sim/<cell>.batch.report.json`
still reads as recorded evidence: `gen_cells.py` writes design/netlist/ only
-- this script is the writer and the byte-for-byte gate for design/sim/.

The adapter copies each source netlist's comment header verbatim, so line 2
of every adapted file still names gen_cells.py. That line is false for these
files and is left as-is because the bytes are pinned evidence; see
design/sim/README.md.

Needs `klayout_tools` importable: run as plain `python3`, not `-I` (-I hides
the package, on the worker and in the klt interpreter alike; see
layout/README.md).

    regen.py            overwrite design/sim/<cell>.osdi.sp for all four cells
    regen.py --check    exit 0 if all four reproduce byte-for-byte, 3 if any drifted
"""
import argparse
import pathlib
import sys

from klayout_tools.asap7_bsimcmg import adapt_extracted_netlist

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
CELLS = ("tx_cell", "rx_cell", "tx_clk_cell", "rx_clk_cell")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    fresh = {}
    for cell in CELLS:
        source = REPO / "design" / "netlist" / f"{cell}.sp"
        target = HERE / f"{cell}.osdi.sp"
        text = adapt_extracted_netlist(source.read_text(encoding="utf-8"))
        fresh[target] = text.encode("utf-8")
    drift = 0
    for target, data in fresh.items():
        if args.check:
            if not target.is_file() or target.read_bytes() != data:
                print(f"drifted: {target}", file=sys.stderr)
                drift += 1
        else:
            target.write_bytes(data)
    return 3 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
