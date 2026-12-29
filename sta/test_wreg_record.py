#!/usr/bin/env python3
"""Self-test of the registered-full FIFO experiment record (issue #477; stdlib only; run as
`python3 -I sta/test_wreg_record.py`).

Checks sta/slice.wreg.r1.record.json: it passes sta/wreg_experiment.py's check, its default route
is byte-for-byte the two_clock route of sta/slice.two_clock.r2.record.json, the figures
sta/README.md quotes hold, and a record whose two sides differ in constraints or sources is
refused. Also checks that the variant's read side is still the default's, verbatim."""
import copy
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
#: Per configuration and corner: clk and rx_clk setup violators, then worst clk and rx_clk setup
#: slack and worst clk and rx_clk hold slack (ns).
CITED = {
    "default": {"tt": (0, 520, 0.02746, -0.093, 0.04691, 0.04684),
                "ss": (156, 520, -0.08649, -0.27193, 0.07052, 0.06761),
                "ff": (0, 504, 0.08025, -0.01166, 0.03034, 0.03109)},
    "wreg": {"tt": (0, 0, 0.03468, 0.04225, 0.04721, 0.04911),
             "ss": (136, 542, -0.07233, -0.06286, 0.071, 0.07191),
             "ff": (0, 0, 0.0864, 0.10005, 0.03053, 0.03316)},
}
#: Worst memory-bit and write-control setup slack of rx_clk (ns).
CLASS_CITED = {
    "default": {"tt": (-0.092703, -0.092998), "ss": (-0.263683, -0.271935), "ff": (-0.011658, -0.008964)},
    "wreg": {"tt": (0.05696, 0.042247), "ss": (-0.038649, -0.062862), "ff": (0.105161, 0.100054)},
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


experiment = load("wreg_experiment")
record = json.loads(experiment.RECORD.read_text())
r2 = json.loads((HERE / "slice.two_clock.r2.record.json").read_text())["routes"]["two_clock"]

expect("record check", experiment.check_record(record), [])
default, wreg = (record["configs"][n] for n in experiment.CONFIGS)
expect("default netlist", default["synthesis"]["netlist_hash"], record["committed_netlist_hash"])
for key in ("netlist_hash", "outputs"):
    expect(f"default {key} against r2", default["route"]["place_and_route"][key], r2["place_and_route"][key])

for name, entry in record["configs"].items():
    for corner in entry["route"]["timing"]["corners"]:
        tag = corner["corner"]
        clk, rx = corner["domains"]["clk"], corner["domains"]["rx_clk"]
        expect(f"{name} {tag}",
               (clk["setup"]["violators"], rx["setup"]["violators"], clk["setup"]["worst"]["slack_ns"],
                rx["setup"]["worst"]["slack_ns"], clk["hold"]["worst"]["slack_ns"],
                rx["hold"]["worst"]["slack_ns"]), CITED[name][tag])
        expect(f"{name} {tag} hold violations", corner["hold_violation_count"], 0)
        expect(f"{name} {tag} listed rows",
               len(clk["setup"]["rows"]) + len(rx["setup"]["rows"]), corner["setup_violation_count"])
        paths = entry["rx_clk_class_paths"][tag]
        expect(f"{name} {tag} classes",
               (paths["memory"]["slack_ns"], paths["control"]["slack_ns"]), CLASS_CITED[name][tag])


def refused(label, mutate):
    bad = copy.deepcopy(record)
    mutate(bad["configs"]["wreg"])
    if not experiment.check_record(bad):
        fails.append(f"a record with {label} was accepted")


refused("another timing period",
        lambda e: e["route"]["timing"]["constraints"]["clocks"][0].update(period_ns=0.5))
refused("other synthesis constraints", lambda e: e["synthesis"]["constraints"].update(dont_use=[]))
refused("the default FIFO source",
        lambda e: e["synthesis"]["sources"].update({experiment.DEFAULT_FIFO: "sha256:0"}))
refused("a netlist other than the staged one", lambda e: e["staging"].update(netlist_hash="sha256:0"))

read_side = [(REPO / p).read_text().partition("    // read side\n")[2]
             for p in (experiment.DEFAULT_FIFO, experiment.VARIANT_FIFO)]
if not read_side[0] or read_side[0] != read_side[1]:
    fails.append("the variant's read side is no longer the default's")

for failure in fails:
    print(failure, file=sys.stderr)
sys.exit(1 if fails else 0)
