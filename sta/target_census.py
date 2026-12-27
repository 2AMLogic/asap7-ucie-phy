#!/usr/bin/env python3
"""Census of the post-route target-clock STA record and the netlist it times (stdlib only; run as
`python3 -I`).

Reads sta/slice.sta.target.r2.report.json (or --report) and layout/slice_routed.v (or --netlist), and prints what
sta/README.md's target-clock section cites: per corner and per path group the violating endpoints,
their startpoints and endpoint classes, the register census by clock domain and class, the logic
depth of the worst paths, and the endpoints the record leaves unconstrained. Path group, slack and
pin names come from the record; cell type, clock net and register class come from the netlist. An
`rx_clk` register is a `mem` bit when it has no reset, a `sync1` or `sync2` stage when its next
value is one flop of the other domain or of its own, a `pointer` bit when its next value feeds
back on itself, and `input_only` when no flop launches its next value.

    python3 -I sta/target_census.py [--report slice.sta.target.r2.report.json] [--netlist routed.v]
"""
import argparse
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
REPORT = HERE / "slice.sta.target.r2.report.json"
NETLIST = REPO / "layout" / "slice_routed.v"
INSTANCE = re.compile(r"^\s*([A-Za-z0-9_]+)_ASAP7_75t_R\s+(\\?[^\s(]+)\s*\((.*?)\);", re.M | re.S)
OUTPUTS = ("QN", "Q", "Y", "X")


def load_netlist(path):
    text = path.read_text()
    inst = {}
    for m in INSTANCE.finditer(text):
        pins = {p.strip(): n.strip().lstrip("\\") for p, n in re.findall(r"\.(\w+)\(([^)]*)\)", m.group(3))}
        inst[m.group(2).lstrip("\\")] = (m.group(1), pins)
    driver, loads = {}, defaultdict(list)
    for name, (_, pins) in inst.items():
        for pin, net in pins.items():
            if pin in OUTPUTS:
                driver[net] = (name, pin)
            else:
                loads[net].append((name, pin))
    ports = {"output": [], "input": []}
    for direction, bus, name in re.findall(r"^\s*(output|input)\s+(?:\[(\d+):0\]\s+)?(\w+);", text, re.M):
        ports[direction] += [f"{name}[{b}]" for b in range(int(bus) + 1)] if bus else [name]
    return inst, driver, loads, ports


def domain(inst, driver, name):
    """The clock port a register's CLK net comes from, followed back through the clock-tree
    buffers: after clock-tree synthesis both trees' nets are named `clknet_*`, so the net name
    does not tell the domains apart. None for a cell with no CLK pin."""
    net = inst[name][1].get("CLK")
    seen = set()
    while net in driver and net not in seen:
        seen.add(net)
        net = inst[driver[net][0]][1].get("A")
    return net if net in ("clk", "rx_clk") else None


def launching_flops(inst, driver, net, depth=40):
    """(kind, name, domain) of the flops and input ports whose launches reach `net`."""
    found, stack, seen = set(), [(net, 0)], set()
    while stack:
        n, d = stack.pop()
        if n in seen or d > depth:
            continue
        seen.add(n)
        src, pin = driver.get(n, ("PORT", n))
        if src == "PORT":
            found.add(("PORT", n, None))
        elif pin in ("QN", "Q"):
            found.add(("FLOP", src, domain(inst, driver, src)))
        else:
            stack += [(up, d + 1) for p, up in inst[src][1].items() if p not in OUTPUTS]
    return found


def register_classes(inst, driver, loads):
    """flop name -> (clock domain, class)."""
    out = {}
    for name, (cell, pins) in inst.items():
        dom = domain(inst, driver, name)
        if dom is None:
            continue
        if dom == "clk":
            module = name.rsplit("/", 1)[0] if "/" in name else "top"
            if not {f for f in launching_flops(inst, driver, pins["D"]) if f[0] == "FLOP"}:
                out[name] = (dom, "input_only")
            else:
                out[name] = (dom, "lane_tx_ser" if module.startswith("g_lane") else module)
            continue
        if cell == "DFFHQNx1":
            out[name] = (dom, "mem")
            continue
        fan = launching_flops(inst, driver, pins["D"])
        flops = {f[1] for f in fan if f[0] == "FLOP"}
        if not flops:
            out[name] = (dom, "input_only")
        elif len(flops) == 1 and len(fan) == 1:
            out[name] = (dom, "sync1" if domain(inst, driver, next(iter(flops))) == "clk" else "sync2")
        else:
            out[name] = (dom, "pointer")
    inverter = driver.get("rx_overflow")
    if inverter and inverter[0] in inst:
        flop = driver.get(inst[inverter[0]][1].get("A", ""), ("", ""))[0]
        if flop in out:
            out[flop] = (out[flop][0], "overflow")
    return out


def endpoint_class(classes, pin):
    if "/" not in pin:
        return "output_port"
    return classes.get(pin.rsplit("/", 1)[0], ("", "?"))[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=None)
    ap.add_argument("--netlist", type=pathlib.Path, default=NETLIST, help="routed netlist the report times")
    args = ap.parse_args()
    report = json.loads((HERE / (args.report or REPORT.name)).read_text())
    inst, driver, loads, ports = load_netlist(args.netlist)
    classes = register_classes(inst, driver, loads)
    print("registers by clock domain and class:",
          dict(sorted(Counter(f"{d}/{c}" for d, c in classes.values()).items())))
    print("input-only flop D pins:", sorted(n for n, (_, c) in classes.items() if c == "input_only"))
    print("output ports:", len(ports["output"]), "input ports:", len(ports["input"]))
    domains = Counter(domain(inst, driver, name) for name, (_, pins) in inst.items() if pins.get("CLK"))
    print("registers per clock root: rx_clk", domains["rx_clk"], "| clk", domains["clk"])
    inserted = Counter(cell for name, (cell, _) in inst.items() if name.startswith("u_cdc/place"))
    print("inserted u_cdc/place* buffers:", sum(inserted.values()), dict(sorted(inserted.items())))
    for corner in report["corners"]:
        print(f"\ncorner {corner['corner']}: setup {corner['setup_violation_count']},"
              f" hold {corner['hold_violation_count']} violations;"
              f" worst slack {corner['worst_slack_ns']}, hold {corner['worst_hold_slack_ns']} ns;"
              f" TNS {corner['total_negative_slack_ns']} ns; fmax {corner['fmax_mhz']} MHz;"
              f" clock skew {corner['clock_skew_ns']} ns")
        cc = corner["constraint_completeness"]
        print(f"  unclocked registers {cc['unclocked_registers']['count']},"
              f" unconstrained endpoints {cc['unconstrained_endpoints']['count']} ({cc['status']})")
        ann = corner["spef_annotation"]
        print(f"  spef: {ann['design_nets_annotated']}/{ann['design_nets_total']} design nets annotated,"
              f" complete {ann['annotation_complete']}, floating clock-load drivers {ann['floating_driver_count']}")
        viol = corner.get("violating_endpoints") or {}
        status = viol.get("status")
        if status == "inconsistent":
            print(f"  endpoint listing inconsistent ({viol.get('reason') or 'no reason recorded'})")
        for side in ("setup", "hold"):
            total = corner[f"{side}_violation_count"]
            rows = viol.get(side)
            if status not in ("ok", "inconsistent") or rows is None:
                reason = viol.get("reason") or status or "listing absent"
                print(f"  {side}: endpoint listing unavailable ({reason}, {total} violations reported)")
                continue
            if viol.get(f"{side}_truncated") is True:
                print(f"  {side}: endpoint listing truncated ({len(rows)} listed, {total} violations reported)")
            elif viol.get(f"{side}_truncated") is not False or len(rows) != total:
                print(f"  {side}: endpoint listing incomplete ({len(rows)} listed, {total} violations reported)")
            elif status == "ok" and total == 0:
                print(f"  {side}: no violating endpoints")
            for group in sorted({r["path_group"] for r in rows}):
                rs = [r for r in rows if r["path_group"] == group]
                starts = Counter(r["startpoint"] for r in rs)
                ends = Counter(endpoint_class(classes, r["endpoint"]) for r in rs)
                print(f"  {side} path group {group}: {len(rs)} endpoints, worst {rs[0]['slack_ns']} ns"
                      f" {rs[0]['startpoint']} -> {rs[0]['endpoint']}")
                print(f"     startpoints {len(starts)}: {starts.most_common(4)}{' ...' if len(starts) > 4 else ''}")
                print(f"     endpoint classes {dict(sorted(ends.items()))}")
                if len(starts) > 1:
                    by_start = defaultdict(Counter)
                    for r in rs:
                        by_start[r["startpoint"]][endpoint_class(classes, r["endpoint"])] += 1
                    ranked = sorted(by_start.items(), key=lambda kv: -sum(kv[1].values()))
                    print("     startpoint -> endpoint classes:",
                          {s: dict(sorted(c.items())) for s, c in ranked[:8]})
        for side in ("setup", "hold"):
            for row in corner["worst_paths_by_group"][side]:
                dom = classes.get(row["endpoint"].rsplit("/", 1)[0], ("", "?"))[0] if "/" in row["endpoint"] else "port"
                print(f"  worst {side} path ({dom}): {row['slack_ns']} ns {row['startpoint']} -> {row['endpoint']}")
            record = corner[f"worst_{side}_path"]
            stages = (record.get("stages") or {}).get("stages") or []
            logic = stages[1:-1]
            buffers = sum(1 for s in logic if s["cell"].startswith(("BUF", "HB")))
            cells = [s["cell"].rsplit("_ASAP7", 1)[0] for s in stages]
            print(f"     {len(logic)} logic stages, {buffers} of them buffers: {' > '.join(cells)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
