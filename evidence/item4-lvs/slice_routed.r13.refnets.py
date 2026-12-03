#!/usr/bin/env python3
"""r13 trace, netlist half: one-pin-net statistics for structural gate netlists.

The flawed r13 record cited reference-side figures ("6 nets with exactly one
cell pin", "1649 with exactly two") that this script cannot reproduce from the
committed netlist; the review asks for a committed counting script and a
committed extract netlist, so both sides are re-derived here. The script reads
structural Verilog (the committed reference layout/slice_routed.v) and SPICE
(the klt extract output, whose top circuit uses X-card instances).

Counting domain, stated explicitly:
- "cell pins" are instance connections (Verilog .P(NET), SPICE X-card nodes);
  module/subckt ports are not cell pins. A port bit that reaches no cell is a
  net with zero cell pins.
- vector ports/wires are expanded into one net per bit.
- `assign` aliasing, if a netlist contains any, is reported and its member
  nets are unioned before counting. SPICE has no assigns.
- the SPICE top circuit is the .SUBCKT with the most X-cards (at least three
  tokens once continuation lines are joined).

The parsers are slice_routed.r13.netdiff.py's, loaded by file path; this
script only counts, over that parser's pin-occurrence counter and instance
list (the netdiffs pair on a per-port map that keeps a connection's last
token, the counter keeps every token). A matched empty named port is an
instance with zero pins; an instance with no named port is none.

Usage: python3 slice_routed.r13.refnets.py <netlist> [<netlist2> ...]
Writes one JSON object per netlist to stdout.
"""

from __future__ import annotations

import collections
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R13_NETDIFF = os.path.join(HERE, "slice_routed.r13.netdiff.py")


def _load_r13():
    spec = importlib.util.spec_from_file_location("netdiff_r13", R13_NETDIFF)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_R13 = _load_r13()


def finish(path: str, fmt: str, top: str | None, instances: int,
           ports: set[str], cell_pins: collections.Counter, nets: set[str],
           assigns: list[tuple[str, str]]) -> dict:
    """Union assign aliases, then canonically count one/two/zero-pin nets."""
    alias: dict[str, str] = {}

    def find(x: str) -> str:
        alias.setdefault(x, x)
        while alias[x] != x:
            alias[x] = alias[alias[x]]
            x = alias[x]
        return x

    for a, b in assigns:
        ra, rb = find(a), find(b)
        if ra != rb:
            alias[rb] = ra
    pins: collections.Counter[str] = collections.Counter()
    for name, n in cell_pins.items():
        pins[find(name)] += n
    port_roots = {find(p) for p in ports}

    def canon_count(pred) -> tuple[int, int]:
        total = portbits = 0
        seen: set[str] = set()
        for name in nets:
            root = find(name)
            if root in seen or not pred(pins[root]):
                continue
            seen.add(root)
            total += 1
            if root in port_roots:
                portbits += 1
        return total, portbits

    one_cell_pin, one_cell_pin_port = canon_count(lambda n: n == 1)
    two_cell_pins, _ = canon_count(lambda n: n == 2)
    zero_cell_pins, zero_cell_pins_port = canon_count(lambda n: n == 0)

    return {
        "netlist": path,
        "format": fmt,
        "top": top,
        "instances": instances,
        "nets_total": len({find(n) for n in nets}),
        "port_bits": len(ports),
        "assign_statements": len(assigns),
        "nets_with_exactly_one_cell_pin": one_cell_pin,
        "of_which_port_bits": one_cell_pin_port,
        "nets_with_exactly_two_cell_pins": two_cell_pins,
        "nets_with_zero_cell_pins": zero_cell_pins,
        "zero_pin_of_which_port_bits": zero_cell_pins_port,
        "rx_clk_cell_pins": pins[find("rx_clk")],
    }


def parse_verilog(path: str) -> dict:
    parsed = _R13.parse_verilog(path)
    return finish(path, "verilog", parsed["module"],
                  len(parsed["instances"]) + parsed["connectionless_instances"],
                  parsed["ports"], parsed["cell_pins"], parsed["nets"],
                  parsed["assigns"])


def parse_spice(path: str) -> dict:
    subs = _R13.parse_spice(path)
    eligible = {name: [tok for tok in sub["xcards"] if len(tok) >= 3]
                for name, sub in subs.items()}
    eligible = {name: cards for name, cards in eligible.items() if cards}
    top = max(eligible, key=lambda name: len(eligible[name]))
    cell_pins: collections.Counter[str] = collections.Counter()
    nets: set[str] = set()
    for tok in eligible[top]:
        for node in tok[1:-1]:
            nets.add(node)
            cell_pins[node] += 1
    nets.update(subs[top]["ports"])
    return finish(path, "spice", top, len(eligible[top]), set(subs[top]["ports"]),
                  cell_pins, nets, [])


def main() -> int:
    for path in sys.argv[1:]:
        probe = open(path).read(4096)
        if re.search(r"^\.subckt\b", probe, re.I | re.M) or re.match(r"^\*", probe):
            result = parse_spice(path)
        else:
            result = parse_verilog(path)
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
