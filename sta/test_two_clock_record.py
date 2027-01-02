#!/usr/bin/env python3
"""Self-test of the two-route record and of the refusals that guard it (issue #456; stdlib only;
run as `python3 -I sta/test_two_clock_record.py`).

Checks sta/slice.two_clock.r2.record.json: both entries pass sta/two_clock.py's check, the control
reproduces the committed route and the committed target-clock record's per-domain census, the
counts agree with the listed rows, the figures sta/README.md quotes hold, and a treatment entry
whose place-and-route request or constraint script lacks `rx_clk` is refused. Also checks that
sta/target_census.py follows a buffered clock net back to its own port, and that timing the same
scratch routes again stages the pinned Liberty afresh (issue #494)."""
import copy
import hashlib
import importlib.util
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
#: Per route and corner, what sta/README.md quotes: clk and rx_clk setup violators, then worst clk
#: and rx_clk setup slack and worst clk and rx_clk hold slack (ns).
CITED = {
    "control": {"tt": (1, 520, -0.02616, -0.36202, 0.04728, 0.04707),
                "ss": (156, 520, -0.16326, -0.68361, 0.07109, 0.06799),
                "ff": (0, 520, 0.04055, -0.21882, 0.03057, 0.03125)},
    "two_clock": {"tt": (0, 520, 0.02746, -0.093, 0.04691, 0.04684),
                  "ss": (156, 520, -0.08649, -0.27193, 0.07052, 0.06761),
                  "ff": (0, 504, 0.08025, -0.01166, 0.03034, 0.03109)},
}

fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


two_clock = load("two_clock")
census = load("target_census")

record = json.loads(two_clock.RECORD.read_text())
target = json.loads((HERE / "slice.sta.target.r2.report.json").read_text())
pnr_report = json.loads((REPO / "layout" / "pnr" / "slice.pnr.report.json").read_text())
committed_request = json.loads((REPO / "layout" / "pnr" / "slice.pnr.json").read_text())
timing_request = json.loads(two_clock.TARGET_REQUEST.read_text())

expect("record check", two_clock.check_record(record), [])
control, treatment = (record["routes"][n] for n in two_clock.ROUTES)

# The requests: the committed one, and the committed one with only its constraints replaced.
for name, entry, want in (
        ("control", control, committed_request),
        ("two_clock", treatment, two_clock.two_clock_request(committed_request))):
    sent = dict(entry["place_and_route"]["request"], netlist=committed_request["netlist"])
    expect(f"{name} request", sent, want)
    expect(f"{name} netlist hash", entry["place_and_route"]["netlist_hash"],
           pnr_report["provenance"]["input"]["content_hash"])
    expect(f"{name} timing constraints", entry["timing"]["constraints"], timing_request["constraints"])
    expect(f"{name} timed DEF is the routed DEF", entry["timing"]["def_hash"],
           entry["place_and_route"]["outputs"]["def"])
    expect(f"{name} timed SPEF is the routed SPEF", entry["timing"]["spef_hash"],
           entry["place_and_route"]["outputs"]["spef"])
    expect(f"{name} timing decks", [c["deck_hash"] for c in entry["timing"]["corners"]],
           [c["deck"]["content_hash"] for c in target["corners"]])
    expect(f"{name} corners", [c["corner"] for c in entry["timing"]["corners"]], ["tt", "ss", "ff"])

# The control reproduces the committed route, so its census is the committed record's.
for key, path in (("def", "slice_routed.def"), ("spef", "slice_routed.spef"), ("verilog", "slice_routed.v")):
    expect(f"control {key} is the committed file", control["place_and_route"]["outputs"][key],
           "sha256:" + hashlib.sha256((REPO / "layout" / path).read_bytes()).hexdigest())
for got, want in zip(control["timing"]["corners"], target["corners"]):
    for domain in ("clk", "rx_clk"):
        for side in ("setup", "hold"):
            expect(f"control {got['corner']} {domain} {side} rows are the target record's",
                   got["domains"][domain][side]["rows"],
                   [[r["slack_ns"], r["startpoint"], r["endpoint"]]
                    for r in want["violating_endpoints"][side] if r["path_group"] == domain])

for name, entry in record["routes"].items():
    expect(f"{name} registers by domain", entry["timing"]["registers_by_domain"], {"clk": 163, "rx_clk": 528})
    for corner in entry["timing"]["corners"]:
        where = f"{name} {corner['corner']}"
        for side in ("setup", "hold"):
            rows = [corner["domains"][d][side] for d in ("clk", "rx_clk")]
            expect(f"{where} {side} count", sum(r["violators"] for r in rows), corner[f"{side}_violation_count"])
            for r in rows:
                expect(f"{where} {side} rows", len(r["rows"]), r["violators"])
        d = corner["domains"]
        expect(f"{where} cited figures",
               (d["clk"]["setup"]["violators"], d["rx_clk"]["setup"]["violators"],
                d["clk"]["setup"]["worst"]["slack_ns"], d["rx_clk"]["setup"]["worst"]["slack_ns"],
                d["clk"]["hold"]["worst"]["slack_ns"], d["rx_clk"]["hold"]["worst"]["slack_ns"]),
               CITED.get(name, {}).get(corner["corner"]))

# The two-clock route's trees and its worst forwarded-clock paths, as quoted.
expect("two_clock clock_roots", [(r["port"], r["clocked_registers"]) for r in
                                 treatment["place_and_route"]["clock_roots"]], [("clk", 163), ("rx_clk", 528)])
expect("rx_clk tree", [(e["timing"]["clock_trees"]["rx_clk"]["buffers"],
                        e["timing"]["clock_trees"]["rx_clk"]["registers"]) for e in (control, treatment)],
       [(0, 528), (74, 528)])
expect("two_clock worst rx_clk paths",
       [(w["startpoint"], w["endpoint"], w["logic_stages"], w["buffer_stages"])
        for w in (c["worst_setup_path"] for c in treatment["timing"]["corners"])],
       [("u_cdc/_4419_/QN", "u_cdc/_4421_/D", 9, 3), ("u_cdc/_4419_/QN", "u_cdc/_4421_/D", 9, 3),
        ("u_cdc/_4419_/QN", "u_cdc/_4515_/D", 8, 2)])

# Negative controls: each mutation of a real entry must be refused.
ONE_CLOCK = control["place_and_route"]


def mutated(entry, change):
    bad = copy.deepcopy(entry)
    change(bad)
    return bad


def refused(name, entry, needle):
    reasons = two_clock.check_entry(entry)
    if not any(needle in r for r in reasons):
        fails.append(f"negative control {name}: not refused for {needle!r}, got {reasons}")


refused("treatment with the single-clock request",
        mutated(treatment, lambda e: e["place_and_route"].update(request=ONE_CLOCK["request"])),
        "request lacks rx_clk")
refused("treatment with the single-clock constraint script",
        mutated(treatment, lambda e: e["place_and_route"].update(constraint_script=ONE_CLOCK["constraint_script"])),
        "constraint script lacks rx_clk")
refused("treatment with the single-clock clock_roots",
        mutated(treatment, lambda e: e["place_and_route"].update(clock_roots=ONE_CLOCK["clock_roots"])),
        "clock_roots")
refused("control relabelled as treatment", mutated(control, lambda e: e.update(role="treatment")),
        "request lacks rx_clk")
refused("treatment relabelled as control", mutated(treatment, lambda e: e.update(role="control")),
        "control place-and-route declares rx_clk")
for name, entry in (("control", control), ("treatment", treatment)):
    refused(f"{name} timed without rx_clk",
            mutated(entry, lambda e: e["timing"].update(constraints=ONE_CLOCK["request"]["constraints"])),
            "timing constraints lack rx_clk")

# Both clock trees' nets are named clknet_* after CTS: the domain follows the buffers, not the name.
INST = {
    "a": ("BUFx3", {"A": "rx_clk", "Y": "clknet_0_rx_clk"}),
    "b": ("BUFx3", {"A": "clknet_0_rx_clk", "Y": "clknet_1_0__leaf_x"}),
    "c": ("BUFx3", {"A": "clk", "Y": "clknet_0_clk"}),
    "r": ("DFFHQNx1", {"CLK": "clknet_1_0__leaf_x"}),
    "s": ("DFFHQNx1", {"CLK": "clknet_0_clk"}),
    "g": ("INVx1", {"A": "d"}),
}
DRIVER = {pins["Y"]: (name, "Y") for name, (_, pins) in INST.items() if "Y" in pins}
expect("census domain through an rx_clk tree", census.domain(INST, DRIVER, "r"), "rx_clk")
expect("census domain through a clk tree", census.domain(INST, DRIVER, "s"), "clk")
expect("census domain of a non-register", census.domain(INST, DRIVER, "g"), None)

# A second staging in the same work directory gets the pinned bytes, whatever the first now holds.
# The archive reader is a stub; sta/regen.py's own staging writes the files.
regen = load("regen")
LIBS = {(c, g): f"library ({g}_{c}) {{\n  cell ({g}_{c}) {{\n  }}\n}}\n"
        for c in regen.CORNERS for g in regen.L.GROUPS}
regen.L.fetch = lambda scratch, given: given
regen.read_members = lambda archive: (LIBS, {name: name.encode() for name in regen.LEFS.values()})


def contents(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


load_module = two_clock.load
two_clock.load = lambda path: regen
try:
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        first = two_clock.stage_sta(work, "archive")
        pinned = contents(first)
        expect("staged files", len(pinned), len(regen.CORNERS) + len(regen.LEFS) + 1)
        lib = first / "lib"
        (lib / "asap7sc7p5t_rvt_TT.lib").write_bytes((lib / "asap7sc7p5t_rvt_SS.lib").read_bytes())
        altered = contents(first)
        expect("the first staging was altered", altered != pinned, True)
        second = two_clock.stage_sta(work, "archive")
        expect("second staging holds the pinned bytes", contents(second) == pinned, True)
        expect("first staging is left alone", contents(first) == altered, True)
        expect("both stagings are under the work directory", {first.parent, second.parent}, {work})
finally:
    two_clock.load = load_module

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
