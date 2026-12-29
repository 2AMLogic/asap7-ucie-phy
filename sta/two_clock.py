#!/usr/bin/env python3
"""Route the slice twice in scratch and time both routes at the target clock (issue #456; stdlib
only; run as `python3 -I`).

`control` is the committed layout/pnr/slice.pnr.json (`clk` alone at 0.5 ns). `two_clock` is that
request with only `constraints` replaced: `clk` and `rx_clk` both at 0.25 ns, in separate
asynchronous groups. Netlist, floorplan, power grid and seed are the committed ones, staged by
layout/pnr/regen.py's own functions. Both routes are timed with the constraints of
sta/slice.sta.target.json over the pinned RVT Liberty staged by sta/regen.py. Nothing under
layout/ is written.

    two_clock.py route  --work DIR [--pdk-archive A]   both place-and-route runs into a new DIR
    two_clock.py record --work DIR [--pdk-archive A] [--record R]   time both and write R
                                                       (default: a new revision; refuses an existing path)
    two_clock.py check  [--record R]                   pure-python check of a record's entries

`route` needs `openroad` and `yosys`; `record` needs `openroad`. $KLT names the klt command
(default: `uvx --from klayout-tools==<KLT_PIN> klt`). RECORD is r2, the issue #467 re-run of both
routes at the klt 0.10.12 pin over the regenerated SPEF; r1 (klt 0.10.0) stays as history and
`--record sta/slice.two_clock.r3.record.json` names a new measurement.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
RECORD = HERE / "slice.two_clock.r2.record.json"
TARGET_REQUEST = HERE / "slice.sta.target.json"
SCHEMA = "asap7-ucie-phy.sta.two-clock-route/1"
KLT_PIN = "klayout-tools==0.10.12"
TARGET_NS = 0.25
ROUTES = ("control", "two_clock")
ROLES = {"control": "control", "two_clock": "treatment"}
TWO_CLOCKS = {
    "clocks": [{"port": "clk", "period_ns": TARGET_NS}, {"port": "rx_clk", "period_ns": TARGET_NS}],
    "clock_groups": [["clk"], ["rx_clk"]],
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def klt():
    return shlex.split(os.environ["KLT"]) if "KLT" in os.environ else ["uvx", "--from", KLT_PIN, "klt"]


def two_clock_request(committed):
    """The committed place-and-route request with only its constraints replaced."""
    return {**committed, "constraints": TWO_CLOCKS}


def clock_ports(constraints):
    """{port: period_ns} of a request's constraints, either spelling."""
    if "clocks" in constraints:
        return {c["port"]: c["period_ns"] for c in constraints["clocks"]}
    return {constraints["clock_port"]: constraints["clock_period_ns"]}


def asynchronous(constraints):
    return sorted(map(sorted, constraints.get("clock_groups") or [])) == [["clk"], ["rx_clk"]]


def check_entry(entry):
    """Reasons to refuse a record entry; empty when it may stand in the comparison.

    A treatment entry needs `rx_clk` in its place-and-route request, in the report's clock_roots
    and in the generated constraint script. A control entry must lack it in all three. Either
    must be timed with `rx_clk` declared, asynchronous to `clk`."""
    bad = []
    role = entry.get("role")
    if role not in ("control", "treatment"):
        return [f"unknown role {role!r}"]
    pnr = entry["place_and_route"]
    constraints = pnr["request"]["constraints"]
    requested = clock_ports(constraints)
    roots = {r["port"]: r["period_ns"] for r in pnr["clock_roots"]}
    sdc = pnr["constraint_script"]
    in_script = any(re.match(r"create_clock -name \{?rx_clk\}? -period ", line) for line in sdc)
    grouped = any(line.startswith("set_clock_groups -asynchronous") for line in sdc)
    if role == "treatment":
        if requested != {"clk": TARGET_NS, "rx_clk": TARGET_NS} or not asynchronous(constraints):
            bad.append("treatment place-and-route request lacks rx_clk (two asynchronous 0.25 ns clocks)")
        if roots != requested:
            bad.append(f"treatment clock_roots {sorted(roots)} do not match the requested clocks")
        if not (in_script and grouped):
            bad.append("treatment constraint script lacks rx_clk or the asynchronous grouping")
    elif "rx_clk" in requested or "rx_clk" in roots or in_script:
        bad.append("control place-and-route declares rx_clk")
    timing = entry["timing"]
    if (clock_ports(timing["constraints"]) != {"clk": TARGET_NS, "rx_clk": TARGET_NS}
            or not asynchronous(timing["constraints"])
            or not any(c["port"] == "rx_clk" for c in timing["clock_targets"]["clocks"])):
        bad.append("timing constraints lack rx_clk")
    return bad


def check_record(record):
    bad = []
    if record.get("schema") != SCHEMA:
        bad.append(f"schema is {record.get('schema')!r}")
    routes = record.get("routes", {})
    if sorted(routes) != sorted(ROUTES):
        return bad + [f"routes are {sorted(routes)}"]
    for name in ROUTES:
        if routes[name].get("role") != ROLES[name]:
            bad.append(f"{name}: role is {routes[name].get('role')!r}")
        bad += [f"{name}: {reason}" for reason in check_entry(routes[name])]
    hashes = {routes[n]["place_and_route"]["netlist_hash"] for n in ROUTES}
    if len(hashes) != 1:
        bad.append("the two routes were not given the same netlist")
    return bad


def stage(work, pdk_archive):
    """The new scratch directory `work` with the P&R PDK root; returns (pnr module, root, liberty)."""
    pnr = load(REPO / "layout" / "pnr" / "regen.py")
    work.mkdir(parents=True, exist_ok=False)
    archive = pnr.L.fetch(work, pdk_archive)
    root = work / "pdk"
    liberty = root / "lib" / "asap7sc7p5t_rvt_TT.lib"
    liberty.parent.mkdir(parents=True)
    liberty.write_text(pnr.mark_dont_use(pnr.L.merged_liberty(archive), pnr.dont_use_masters()))
    pnr.unpack(archive, root)
    (root / "klt-pdk.json").write_text(json.dumps({
        "schema_version": 1, "variant": "asap7",
        "assets": {"klayout": "klayout"},
        "liberty": {"asap7sc7p5t_rvt": {"tt": "lib/asap7sc7p5t_rvt_TT.lib"}},
        "views": {"asap7sc7p5t_rvt": {
            "cell_lef": "lef/asap7sc7p5t_28_R.lef",
            "tech_lef": {"nom": "lef/asap7_tech.lef"},
            "gds": "gds/asap7sc7p5t_28_R.gds"}}}))
    return pnr, root, liberty


def prepare(out_dir, pnr, liberty, raw, top):
    """Tie and prove the synthesized netlist `raw` into new directory `out_dir`; returns
    (netlist path, staging record)."""
    drc = load(REPO / "verification" / "drc" / "pnr_at_pin.py")
    tied = pnr.tie_constants(raw)
    prepared = pnr.inline_feedthroughs(tied)
    proof_dir = out_dir / "proof"
    proof_dir.mkdir(parents=True)
    proof = pnr.prove_feedthrough_equivalence(
        proof_dir, os.path.relpath(liberty, proof_dir), top, tied, prepared)
    netlist = out_dir / "slice_tied.v"
    netlist.write_text(prepared)
    return netlist, {"feedthrough_equivalence": proof, "netlist_hash": drc.sha256(netlist)}


def place_and_route(run, request, netlist, root):
    """`klt place-and-route` of `request` over `netlist` in new directory `run`."""
    run.mkdir()
    (run / "request.json").write_text(json.dumps({**request, "netlist": str(netlist)}))
    cp = subprocess.run(
        klt() + ["place-and-route", str(run / "request.json"), "--pdk-root", str(root),
                 "--format", "json"], capture_output=True, text=True, cwd=REPO)
    (run / "report.json").write_text(cp.stdout)
    (run / "stderr.log").write_text(cp.stderr)
    if cp.returncode != 0:
        sys.exit(f"{run.name}: klt place-and-route exited {cp.returncode}:\n{cp.stdout}{cp.stderr}")
    print(f"{run.name}: routed", flush=True)


def route(work, pdk_archive):
    if load(REPO / "layout" / "pnr" / "regen.py").check_input() != 0:
        sys.exit("the netlist drifted since the committed stream was routed")
    pnr, root, liberty = stage(work, pdk_archive)
    committed = json.loads(pnr.REQUEST.read_text())
    netlist, staging = prepare(work, pnr, liberty, (pnr.HERE / committed["netlist"]).read_text(),
                               committed["hdl_toplevel"])
    (work / "staging.json").write_text(json.dumps(staging))
    requests = {"control": committed, "two_clock": two_clock_request(committed)}
    for name in ROUTES:
        place_and_route(work / name, requests[name], netlist, root)
    return 0


def constraint_script(run):
    """The distinct clock commands of the generated place-and-route scripts, in first-seen order."""
    lines = []
    for path in sorted((run / ".klt" / "place-and-route").rglob("*")):
        if path.suffix not in (".tcl", ".sdc"):
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if line.startswith(("set klt_root ", "create_clock ", "set_clock_", "set_propagated_clock")) and line not in lines:
                lines.append(line)
    return lines


def clock_tree(inst, driver, port):
    """Buffers between clock port `port` and the CLK pins it feeds, from the routed netlist."""
    buffers, depths, registers = {}, Counter(), 0
    for _, (_, pins) in inst.items():
        net = pins.get("CLK")
        chain = []
        while net in driver:
            name = driver[net][0]
            chain.append(name)
            net = next(n for p, n in inst[name][1].items() if p == "A")
        if net == port:
            registers += 1
            depths[len(chain)] += 1
            buffers.update({name: inst[name][0] for name in chain})
    return {"registers": registers, "buffers": len(buffers),
            "buffer_masters": dict(sorted(Counter(buffers.values()).items())),
            "registers_by_buffer_depth": {str(d): n for d, n in sorted(depths.items())}}


def path_summary(census, inst, classes, record):
    stages = (record.get("stages") or {}).get("stages") or []
    logic = stages[1:-1]
    return {
        "slack_ns": record["slack_ns"], "startpoint": record["startpoint"], "endpoint": record["endpoint"],
        "logic_stages": len(logic),
        "buffer_stages": sum(1 for s in logic if s["cell"].startswith(("BUF", "HB"))),
        "stages": [[s["pin"], s["cell"].rsplit("_ASAP7", 1)[0], s["incr_ns"]] for s in stages],
        "endpoint_class": census.endpoint_class(classes, record["endpoint"]),
    }


def domain_summary(census, classes, corner, group):
    out = {}
    for side in ("setup", "hold"):
        rows = [r for r in corner["violating_endpoints"][side] if r["path_group"] == group]
        # These rows carry no path_group: the group is the capturing register's clock domain.
        worst = [r for r in corner["worst_paths_by_group"][side]
                 if classes.get(r["endpoint"].rsplit("/", 1)[0], (None, None))[0] == group]
        out[side] = {
            "violators": len(rows),
            "worst": min(worst, key=lambda r: r["slack_ns"]),
            "endpoint_classes": dict(sorted(Counter(
                census.endpoint_class(classes, r["endpoint"]) for r in rows).items())),
            "rows": [[r["slack_ns"], r["startpoint"], r["endpoint"]] for r in rows],
        }
    return out


def summarise(census, netlist, sta):
    inst, driver, loads, _ = census.load_netlist(netlist)
    classes = census.register_classes(inst, driver, loads)
    corners = []
    for corner in sta["corners"]:
        viol = corner["violating_endpoints"]
        if viol["status"] != "ok" or viol["setup_truncated"] or viol["hold_truncated"]:
            sys.exit(f"{corner['corner']}: violating-endpoint listing is not complete")
        for side in ("setup", "hold"):
            if len(viol[side]) != corner[f"{side}_violation_count"]:
                sys.exit(f"{corner['corner']}: {side} listing disagrees with its count")
        keys = ("corner", "setup_violation_count", "hold_violation_count", "worst_slack_ns",
                "worst_hold_slack_ns", "total_negative_slack_ns", "fmax_mhz", "clock_skew_ns",
                "estimated_power_mw", "timing_status")
        out = {k: corner[k] for k in keys}
        out["deck_hash"] = corner["deck"]["content_hash"]
        cc = corner["constraint_completeness"]
        out["unclocked_registers"] = cc["unclocked_registers"]["count"]
        out["unconstrained_endpoints"] = cc["unconstrained_endpoints"]["count"]
        ann = corner["spef_annotation"]
        out["spef_annotation"] = {k: ann[k] for k in (
            "annotation_complete", "design_nets_annotated", "design_nets_total", "floating_driver_count")}
        out["domains"] = {g: domain_summary(census, classes, corner, g) for g in ("clk", "rx_clk")}
        out["worst_setup_path"] = path_summary(census, inst, classes, corner["worst_setup_path"])
        corners.append(out)
    return {
        "registers": dict(sorted(Counter(f"{d}/{c}" for d, c in classes.values()).items())),
        "registers_by_domain": dict(sorted(Counter(d for d, _ in classes.values()).items())),
        "clock_trees": {port: clock_tree(inst, driver, port) for port in ("clk", "rx_clk")},
        "corners": corners,
    }


def stage_sta(work, pdk_archive):
    """The `klt sta` PDK root under `work` (the pinned RVT Liberty, as sta/regen.py stages it)."""
    sta_regen = load(HERE / "regen.py")
    libs, others = sta_regen.read_members(sta_regen.L.fetch(work, pdk_archive))
    root = work / "sta_pdk"
    if not root.exists():
        sta_regen.stage_pdk(root, libs, others)
    return root


def time_route(run, role, root):
    """Time the route in `run` with sta/slice.sta.target.json; returns its record entry."""
    drc = load(REPO / "verification" / "drc" / "pnr_at_pin.py")
    census = load(HERE / "target_census.py")
    name = run.name
    pnr = json.loads((run / "report.json").read_text())
    spef = pnr.get("spef_path") or str(pathlib.Path(pnr["verilog_path"]).with_name("slice_route.spef"))
    request = {**json.loads(TARGET_REQUEST.read_text()), "def": pnr["def_path"], "spef": spef}
    (run / "sta.json").write_text(json.dumps(request))
    cp = subprocess.run(klt() + ["sta", str(run / "sta.json"), "--pdk-root", str(root), "--format", "json"],
                        capture_output=True, text=True, cwd=REPO)
    if not cp.stdout.strip():
        sys.exit(f"{name}: klt sta exited {cp.returncode} with no report:\n{cp.stderr}")
    (run / "sta.report.json").write_text(cp.stdout)
    sta = json.loads(cp.stdout)
    sent = json.loads((run / "request.json").read_text())
    sent["netlist"] = "<prepared netlist, netlist_hash>"
    prov = pnr["provenance"]
    entry = {
        "role": role,
        "place_and_route": {
            "request": sent,
            "netlist_hash": prov["input"]["content_hash"],
            "constraint_script": constraint_script(run),
            "clock_roots": pnr["clock_roots"],
            "klt_version": prov["klt_version"], "klt_git_commit": prov["klt_git_commit"],
            "openroad_version": pnr["engine_version"], "klayout_version": prov["klayout_version"],
            "liberty_hash": prov["deck"]["content_hash"],
            "status": pnr["status"], "stage_reached": pnr["stage_reached"],
            "results": {k: pnr[k] for k in (
                "core_area_um2", "die_area_um2", "utilization_pct", "wirelength_um",
                "route_drc_violation_count", "antenna_violation_count", "clock_skew_ns",
                "worst_setup_slack_ns", "worst_hold_slack_ns", "setup_violation_count",
                "hold_violation_count", "estimated_power_mw", "warnings")},
            "outputs": {"def": drc.sha256(pnr["def_path"]), "spef": drc.sha256(spef),
                        "verilog": drc.sha256(pnr["verilog_path"])},
        },
        "timing": {
            "constraints": request["constraints"],
            "clock_targets": sta["clock_targets"],
            "clock_mode": sta["clock_mode"],
            "klt_version": sta["provenance"]["klt_version"],
            "openroad_version": sta["engine_version"],
            "klayout_version": sta["provenance"]["klayout_version"],
            "def_hash": sta["provenance"]["input"]["content_hash"],
            "spef_hash": sta["spef_content_hash"],
            **summarise(census, pathlib.Path(pnr["verilog_path"]), sta),
        },
    }
    print(f"{name}: timed (klt sta exit {cp.returncode})", flush=True)
    return entry


def record(work, pdk_archive, out):
    if os.path.lexists(out):
        sys.exit(f"record already exists: {out}")
    staging = json.loads((work / "staging.json").read_text())
    root = stage_sta(work, pdk_archive)
    routes = {name: time_route(work / name, ROLES[name], root) for name in ROUTES}
    doc = {"schema": SCHEMA, "issue": 456, "feedthrough_equivalence": staging["feedthrough_equivalence"],
           "routes": routes}
    bad = check_record(doc)
    if bad:
        sys.exit("refusing to write the record:\n" + "\n".join(bad))
    with open(out, "x") as f:
        f.write(dumps(doc) + "\n")
    print(f"wrote {out.name}")
    return 0


def dumps(value, indent=0):
    """Indented JSON that keeps each violating-endpoint row and path stage on one line."""
    if isinstance(value, list) and value and not any(isinstance(v, (dict, list)) for v in value):
        return json.dumps(value)
    if not isinstance(value, (dict, list)) or not value:
        return json.dumps(value)
    pad, inner = " " * indent, " " * (indent + 1)
    if isinstance(value, dict):
        body = [f"{inner}{json.dumps(k)}: {dumps(v, indent + 1)}" for k, v in sorted(value.items())]
        return "{\n" + ",\n".join(body) + f"\n{pad}}}"
    return "[\n" + ",\n".join(inner + dumps(v, indent + 1) for v in value) + f"\n{pad}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("route", "record", "check"))
    ap.add_argument("--work", type=pathlib.Path)
    ap.add_argument("--pdk-archive")
    ap.add_argument("--record", type=pathlib.Path, default=RECORD)
    args = ap.parse_args()
    if args.mode == "check":
        bad = check_record(json.loads(args.record.read_text()))
        for reason in bad:
            print(reason, file=sys.stderr)
        return 1 if bad else 0
    if args.work is None:
        ap.error(f"{args.mode} needs --work")
    if args.mode == "route":
        return route(args.work.resolve(), args.pdk_archive)
    return record(args.work.resolve(), args.pdk_archive, args.record)


if __name__ == "__main__":
    sys.exit(main())
