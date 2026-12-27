#!/usr/bin/env python3
"""Self-test of the post-route target-clock STA record (stdlib only; run as `python3 -I sta/test_target_record.py`).

Checks sta/slice.sta.target.r2.report.json against what it claims: the request it was run from, the
committed DEF and SPEF it times (by content hash; no klt, OpenROAD or PDK), the Liberty of the
0.5 ns comparison record r6, its own agreement (violating-endpoint lists against the counts, worst
paths against the aggregate slack, untruncated lists), the register census sta/target_census.py
derives from the routed netlist, and the figures sta/README.md quotes from it."""
import hashlib
import importlib.util
import json
import pathlib
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
REQUEST = HERE / "slice.sta.target.json"
RECORD = HERE / "slice.sta.target.r2.report.json"
COMPARISON = HERE / "slice.sta.routed.r6.report.json"
#: Per corner, what sta/README.md quotes from the record: setup and hold violation counts, the
#: worst setup and hold slack (ns), the setup violators by group, and the worst clk setup slack.
CITED = {
    "tt": dict(setup=521, hold=0, worst=-0.36202, worst_hold=0.04707, rx_clk=520, clk=1, clk_setup=-0.02616),
    "ss": dict(setup=676, hold=0, worst=-0.68361, worst_hold=0.06799, rx_clk=520, clk=156, clk_setup=-0.16326),
    "ff": dict(setup=520, hold=0, worst=-0.21882, worst_hold=0.03057, rx_clk=520, clk=0, clk_setup=0.04055),
}
UNCONSTRAINED = 133
REGISTER_CLASSES = {
    "clk/input_only": 1, "clk/lane_tx_ser": 64, "clk/top": 1, "clk/u_cdc": 97,
    "rx_clk/mem": 512, "rx_clk/overflow": 1, "rx_clk/pointer": 7, "rx_clk/sync1": 4, "rx_clk/sync2": 4,
}
RX_CLK_ENDPOINT_CLASSES = {"mem": 512, "overflow": 1, "pointer": 7}
RX_CLK_LAUNCH = "u_cdc/_4420_/QN"

fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def content_hash(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


census = load_module("target_census")
replay = load_module("regen_target")

request = json.loads(REQUEST.read_text())
report = json.loads(RECORD.read_text())
comparison = json.loads(COMPARISON.read_text())
cons = request["constraints"]

expect("clocks", [(c["port"], c["period_ns"]) for c in cons["clocks"]], [("clk", 0.25), ("rx_clk", 0.25)])
expect("asynchronous groups", cons["clock_groups"], [["clk"], ["rx_clk"]])
expect("setup and hold uncertainty", cons["clock_uncertainty_ns"], {"setup_ns": 0.0125, "hold_ns": 0.005})
expect("clock transition", cons["clock_transition_ns"], 0.02)
expect("record echoes the clocks", report["clock_targets"], {"clocks": cons["clocks"], "clock_groups": cons["clock_groups"]})
expect("record echoes the uncertainty", report["clock_uncertainty"], {"applied": True, "setup_ns": 0.0125, "hold_ns": 0.005})
expect("record echoes the transition", report["clock_transition"], {"applied": True, "ns": 0.02})
expect("clock mode", report["clock_mode"], "ideal")
expect("geometry source", report["geometry_source"], "routed")
for key, recorded_hash in (
    ("def", report["provenance"]["input"]["content_hash"]),
    ("spef", report["spef_content_hash"]),
):
    label = key.upper()
    recorded = report[f"{key}_path"]
    requested = REQUEST.parent / request[key]
    expect(f"{label} path scope", recorded["scope"], "repo")
    expect(f"{label} request path", requested.resolve(), (REPO / recorded["path"]).resolve())
    try:
        expect(f"{label} content hash", content_hash(requested), recorded_hash)
    except OSError as exc:
        fails.append(f"{label} requested input cannot be read: {exc}")
expect("recorded klt version", report["provenance"]["klt_reinstall_spec"], replay.KLT_REINSTALL_SPEC)
expect("corners", [c["corner"] for c in report["corners"]], ["tt", "ss", "ff"])
expect("Liberty is the comparison record's",
       [c["deck"]["content_hash"] for c in report["corners"]],
       [c["deck"]["content_hash"] for c in comparison["corners"]])

inst, driver, loads, ports = census.load_netlist(census.NETLIST)
classes = census.register_classes(inst, driver, loads)
expect("register census", dict(sorted(Counter(f"{d}/{c}" for d, c in classes.values()).items())), REGISTER_CLASSES)
input_only = sorted(n for n, (_, c) in classes.items() if c == "input_only")
expect("input-only registers", input_only, ["_07_"])
expect("unconstrained endpoints accounted for", len(ports["output"]) + len(input_only), UNCONSTRAINED)

for corner in report["corners"]:
    name = corner["corner"]
    cited = CITED[name]
    complete = corner["constraint_completeness"]
    expect(f"{name} unclocked registers", complete["unclocked_registers"]["count"], 0)
    expect(f"{name} unconstrained endpoints", complete["unconstrained_endpoints"]["count"], UNCONSTRAINED)
    expect(f"{name} completeness status", complete["status"], "incomplete")
    ann = corner["spef_annotation"]
    expect(f"{name} SPEF annotation", (ann["annotation_complete"], ann["design_nets_annotated"]),
           (True, ann["design_nets_total"]))
    expect(f"{name} timing status", corner["timing_status"], "constrained")
    viol = corner["violating_endpoints"]
    expect(f"{name} violating list status", viol["status"], "ok")
    for side in ("setup", "hold"):
        expect(f"{name} {side} list length is the count", len(viol[side]), corner[f"{side}_violation_count"])
        expect(f"{name} {side} list untruncated", viol[f"{side}_truncated"], False)
        expect(f"{name} {side} rows all violate", all(r["slack_ns"] < 0 for r in viol[side]), True)
        expect(f"{name} {side} worst path is the aggregate", corner["worst_paths_by_group"][side][0]["slack_ns"],
               corner["worst_slack_ns" if side == "setup" else "worst_hold_slack_ns"])
        expect(f"{name} {side} worst path stages", corner[f"worst_{side}_path"]["stages"]["status"], "ok")
    rx = [r for r in viol["setup"] if r["path_group"] == "rx_clk"]
    expect(f"{name} rx_clk setup violators", len(rx), cited["rx_clk"])
    expect(f"{name} clk setup violators", sum(1 for r in viol["setup"] if r["path_group"] == "clk"), cited["clk"])
    clk_setup = [
        r["slack_ns"] for r in corner["worst_paths_by_group"]["setup"]
        if classes.get(r["endpoint"].rsplit("/", 1)[0], (None, None))[0] == "clk"
    ]
    expect(f"{name} worst clk setup slack", min(clk_setup, default=None), cited["clk_setup"])
    expect(f"{name} rx_clk endpoint classes", dict(Counter(census.endpoint_class(classes, r["endpoint"]) for r in rx)),
           RX_CLK_ENDPOINT_CLASSES)
    expect(f"{name} rx_clk launch", {r["startpoint"] for r in rx}, {RX_CLK_LAUNCH})
    expect(f"{name} worst rx_clk path", (rx[0]["slack_ns"], rx[0]["startpoint"], rx[0]["endpoint"]),
           (cited["worst"], RX_CLK_LAUNCH, "u_cdc/_4578_/D"))
    expect(f"{name} cited figures", (corner["setup_violation_count"], corner["hold_violation_count"],
                                     corner["worst_slack_ns"], corner["worst_hold_slack_ns"]),
           (cited["setup"], cited["hold"], cited["worst"], cited["worst_hold"]))
    expect(f"{name} hold has no violators", corner["hold_violation_count"], 0)

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
