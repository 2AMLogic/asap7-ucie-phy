#!/usr/bin/env python3
"""Synthesize, route and time the slice with the opt-in registered-full FIFO variant beside the
default, at the target clock (issue #477; stdlib only; run as `python3 -I`).

Both routes are sta/two_clock.py's `two_clock` request (`clk` and `rx_clk` at 0.25 ns) and both are
timed by it, with the constraints of sta/slice.sta.target.json. `default` routes the netlist
synthesized from the committed sources, which must be byte-identical to
design/netlist/slice_asap7.v; `wreg` routes the netlist synthesized with
rtl/variants/rx_cdc_fifo_wreg.v in place of rtl/rx_cdc_fifo.v. Nothing under design/ or layout/ is
written.

    wreg_experiment.py route  --work DIR [--pdk-archive A]   synthesize and route both into a new DIR
    wreg_experiment.py record --work DIR [--pdk-archive A] [--record R]  time both and write R
                                                             (refuses an existing path)
    wreg_experiment.py check  [--record R]                   pure-python check of a record

`route` needs `openroad` and `yosys`; `record` needs `openroad`. $KLT names the klt command
(default: `uvx --from klayout-tools==<pin> klt`, sta/two_clock.py's pin).
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
RECORD = HERE / "slice.wreg.r1.record.json"
SCHEMA = "asap7-ucie-phy.sta.wreg-experiment/1"
CONFIGS = ("default", "wreg")
DEFAULT_FIFO = "rtl/rx_cdc_fifo.v"
VARIANT_FIFO = "rtl/variants/rx_cdc_fifo_wreg.v"
NETLIST = "design/netlist/slice_asap7.v"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


two_clock = load(HERE / "two_clock.py")


def sha256(path):
    return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def sources(config):
    """Repo-relative synthesis sources of `config`, from design/synth/slice.synth.json."""
    request = json.loads((REPO / "design" / "synth" / "slice.synth.json").read_text())
    listed = [s.removeprefix("../../") for s in request["sources"]]
    if config == "wreg":
        listed = [VARIANT_FIFO if s == DEFAULT_FIFO else s for s in listed]
    return request, listed


def synthesize(out_dir, config, root):
    """(netlist path, record) of `config` synthesized over the PDK root `root`."""
    request, listed = sources(config)
    out_dir.mkdir()
    request = {**request, "sources": [str(REPO / s) for s in listed],
               "outputs": {"dir": str(out_dir / "run")}}
    (out_dir / "request.json").write_text(json.dumps(request))
    cp = subprocess.run(two_clock.klt() + ["synthesize", str(out_dir / "request.json"),
                        "--pdk-root", str(root), "--format", "json"],
                        capture_output=True, text=True, cwd=REPO)
    (out_dir / "report.json").write_text(cp.stdout)
    netlist = out_dir / "run" / "slice_synth.v"
    if cp.returncode != 0:
        sys.exit(f"{config}: klt synthesize exited {cp.returncode}:\n{cp.stdout}{cp.stderr}")
    report = json.loads(cp.stdout)
    return netlist, {
        "parameters": request["parameters"],
        "constraints": request["constraints"],
        "sources": {s: sha256(REPO / s) for s in listed},
        "klt_version": report["provenance"]["klt_version"],
        "yosys_version": report["engine_version"],
        "liberty_hash": report["provenance"]["deck"]["content_hash"],
        "netlist_hash": sha256(netlist),
        "instance_count": report["instance_count"],
        "sequential_area_um2": report["sequential_area_um2"],
        "area_um2": report["area_um2"],
    }


def route(work, pdk_archive):
    pnr, root, liberty = two_clock.stage(work, pdk_archive)
    synth = load(REPO / "design" / "synth" / "regen.py")
    synth_root = work / "synth_pdk"
    synth.stage_pdk(synth_root, synth.L.fetch(work, pdk_archive))
    committed = json.loads(pnr.REQUEST.read_text())
    staged = {}
    for config in CONFIGS:
        netlist, entry = synthesize(work / f"synth-{config}", config, synth_root)
        if config == "default" and netlist.read_bytes() != (REPO / NETLIST).read_bytes():
            sys.exit(f"default synthesis does not reproduce {NETLIST}")
        prepared, staging = two_clock.prepare(work / f"prepared-{config}", pnr, liberty,
                                              netlist.read_text(), committed["hdl_toplevel"])
        staged[config] = {"synthesis": entry, "staging": staging}
        two_clock.place_and_route(work / config, two_clock.two_clock_request(committed), prepared, root)
    (work / "staging.json").write_text(json.dumps(staged))
    return 0


def check_record(record):
    """Reasons to refuse a record; empty when its two routes may be compared."""
    if record.get("schema") != SCHEMA:
        return [f"schema is {record.get('schema')!r}"]
    configs = record.get("configs", {})
    if sorted(configs) != sorted(CONFIGS):
        return [f"configs are {sorted(configs)}"]
    bad = []
    for name in CONFIGS:
        entry = configs[name]
        bad += [f"{name}: {reason}" for reason in two_clock.check_entry(entry["route"])]
        if entry["route"]["place_and_route"]["netlist_hash"] != entry["staging"]["netlist_hash"]:
            bad.append(f"{name}: routed netlist is not the staged one")
        fifo = VARIANT_FIFO if name == "wreg" else DEFAULT_FIFO
        other = DEFAULT_FIFO if name == "wreg" else VARIANT_FIFO
        listed = entry["synthesis"]["sources"]
        if fifo not in listed or other in listed:
            bad.append(f"{name}: synthesis sources do not select {fifo}")
    a, b = (configs[n] for n in CONFIGS)
    for what, get in (
            ("place-and-route requests", lambda e: e["route"]["place_and_route"]["request"]),
            ("timing constraints", lambda e: e["route"]["timing"]["constraints"]),
            ("synthesis constraints", lambda e: e["synthesis"]["constraints"]),
            ("synthesis parameters", lambda e: e["synthesis"]["parameters"])):
        if get(a) != get(b):
            bad.append(f"the two {what} differ")
    return bad


def class_paths(run, netlist):
    """{corner: {class: worst setup path}} of the rx_clk registers of each class.

    `klt sta` details only the worst path of each clock group, so the deck it wrote for each
    corner is re-run up to its `read_spef`, followed by one `report_checks` per class."""
    census = load(HERE / "target_census.py")
    inst, driver, loads, _ = census.load_netlist(netlist)
    classes = census.register_classes(inst, driver, loads)
    pins = {}
    for name, (domain, cls) in classes.items():
        if domain == "rx_clk":
            pins.setdefault("memory" if cls == "mem" else "sync" if cls.startswith("sync") else "control",
                            []).append(f"{name}/D")
    out = {}
    for corner in ("tt", "ss", "ff"):
        deck = (run / ".klt" / "sta" / f"sta_slice__{corner}.tcl").read_text().splitlines()
        end = next(i for i, line in enumerate(deck) if line.startswith("read_spef "))
        script = [line for line in deck[:end]
                  if line.startswith(("read_", "set_cmd_units ", "create_clock ", "set_clock_"))]
        script.append(deck[end])
        for cls, names in sorted(pins.items()):
            listed = " ".join("{%s}" % n for n in sorted(names))
            script += [f'puts "===CLASS {cls}==="',
                       f"report_checks -path_delay max -digits 6 -to [get_pins [list {listed}]]"]
        script.append("exit")
        path = run / f"class_paths_{corner}.tcl"
        path.write_text("\n".join(script) + "\n")
        cp = subprocess.run(["openroad", "-no_splash", "-exit", str(path)],
                            capture_output=True, text=True, cwd=run)
        blocks = cp.stdout.split("===CLASS ")[1:]
        if cp.returncode != 0 or len(blocks) != len(pins):
            sys.exit(f"{run.name} {corner}: openroad exited {cp.returncode}:\n{cp.stdout[-3000:]}{cp.stderr}")
        out[corner] = {}
        for block in blocks:
            cls, text = block.split("===", 1)
            slack = re.search(r"(-?[\d.]+) +slack", text)
            if slack is None:  # no timed path: the launching flops are in the asynchronous group
                out[corner][cls] = {"endpoints": len(pins[cls]), "slack_ns": None}
                continue
            stages = re.findall(r"[\^v] (\S+) \((\w+?)(?:_ASAP7_75t_R)?\)", text)
            out[corner][cls] = {
                "endpoints": len(pins[cls]),
                "slack_ns": float(slack.group(1)),
                "startpoint": re.search(r"Startpoint: (\S+)", text).group(1),
                "endpoint": re.search(r"Endpoint: (\S+)", text).group(1),
                "path": [list(s) for s in stages if not s[0].endswith("/CLK")],
            }
    return out


def record(work, pdk_archive, out):
    if out.exists() or out.is_symlink():
        sys.exit(f"record already exists: {out}")
    staged = json.loads((work / "staging.json").read_text())
    root = two_clock.stage_sta(work, pdk_archive)
    configs = {}
    for name in CONFIGS:
        entry = two_clock.time_route(work / name, "treatment", root)
        netlist = json.loads((work / name / "report.json").read_text())["verilog_path"]
        configs[name] = {**staged[name], "route": entry,
                         "rx_clk_class_paths": class_paths(work / name, pathlib.Path(netlist))}
    doc = {"schema": SCHEMA, "issue": 477, "committed_netlist_hash": sha256(REPO / NETLIST),
           "configs": configs}
    bad = check_record(doc)
    if bad:
        sys.exit("refusing to write the record:\n" + "\n".join(bad))
    with open(out, "x") as f:
        f.write(two_clock.dumps(doc) + "\n")
    print(f"wrote {out.name}")
    return 0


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
