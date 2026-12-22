#!/usr/bin/env python3
"""Run layout/pnr/regen.py's staging at another klt pin in scratch and keep every output.

regen.py overwrites the committed stream and deletes its scratch directory, so it cannot
measure a candidate pin. This reuses its staging functions unchanged -- the pinned
lambdapdk archive check, the dont_use Liberty, the patched LEF and layer map, the
tie-cell and feedthrough netlist preparation under the Yosys equivalence proof -- in the
order regen.main() runs them, and leaves the request, the klt report and the routed GDS,
DEF and netlist in a directory the caller keeps. Nothing in the repository is written.

    pnr_at_pin.py --out DIR [--pdk-archive ARCHIVE] [--drop-post-route-extraction]

$KLT names the klt command (default `klt`), split the way regen.py splits it, so a
throwaway pin works: KLT='uvx --from klayout-tools==0.10.9 klt'. On success the report
paths are redacted as regen.py redacts them and the output hashes are printed as JSON.

--drop-post-route-extraction removes post_route_spef, post_route_sdf and
post_route_sdf_time_unit from the request copy. klt 0.10.9 hands the post_route_spef
pass's standard-cell abstraction to `klt extract --abstract-cells`, which refuses it on
the ASAP7 FinFET deck, so the committed request fails there. That pass runs after the
DEF->GDS merge and only reads the merged GDS, so the routed DEF, the merged GDS and the
merge's repair counters do not depend on it. Every other request field is untouched.

Exit 0 on a completed run, 3 if the netlist drifted since the committed stream was
routed (regen.py --check-input), 4 if klt failed, 2 on bad input.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
POST_ROUTE_EXTRACTION = ("post_route_spef", "post_route_sdf", "post_route_sdf_time_unit")


def _load_regen():
    spec = importlib.util.spec_from_file_location("regen", REPO / "layout" / "pnr" / "regen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def request_without_post_route_extraction(request):
    """The request minus the three post-route extraction options; refuse one that lacks any."""
    missing = [k for k in POST_ROUTE_EXTRACTION if k not in request]
    if missing:
        raise ValueError(f"request declares no {missing}; nothing to drop")
    return {k: v for k, v in request.items() if k not in POST_ROUTE_EXTRACTION}


def sha256(path):
    return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run(out, pdk_archive, drop_post_route_extraction):
    regen = _load_regen()
    drift = regen.check_input()
    if drift != 0:
        return drift
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    archive = regen.L.fetch(out, pdk_archive)
    root = out / "pdk"
    liberty = root / "lib" / "asap7sc7p5t_rvt_TT.lib"
    liberty.parent.mkdir(parents=True)
    liberty.write_text(
        regen.mark_dont_use(regen.L.merged_liberty(archive), regen.dont_use_masters()))
    regen.unpack(archive, root)
    (root / "klt-pdk.json").write_text(json.dumps({
        "schema_version": 1, "variant": "asap7",
        "assets": {"klayout": "klayout"},
        "liberty": {"asap7sc7p5t_rvt": {"tt": "lib/asap7sc7p5t_rvt_TT.lib"}},
        "views": {"asap7sc7p5t_rvt": {
            "cell_lef": "lef/asap7sc7p5t_28_R.lef",
            "tech_lef": {"nom": "lef/asap7_tech.lef"},
            "gds": "gds/asap7sc7p5t_28_R.gds"}}}))
    run_dir = out / "run"
    run_dir.mkdir()
    committed = json.loads(regen.REQUEST.read_text())
    req = request_without_post_route_extraction(committed) if drop_post_route_extraction else dict(committed)
    raw_netlist = (regen.HERE / committed["netlist"]).read_text()
    tied_netlist = regen.tie_constants(raw_netlist)
    prepared_netlist = regen.inline_feedthroughs(tied_netlist)
    # Yosys reads the Liberty path in a script from run_dir. Omit the caller's path.
    proof = regen.prove_feedthrough_equivalence(
        run_dir, os.path.relpath(liberty, run_dir),
        req["hdl_toplevel"], tied_netlist, prepared_netlist)
    netlist = run_dir / "slice_tied.v"
    netlist.write_text(prepared_netlist)
    req["netlist"] = str(netlist)
    (run_dir / "request.json").write_text(json.dumps(req))
    cp = subprocess.run(
        shlex.split(os.environ.get("KLT", "klt")) + ["place-and-route", str(run_dir / "request.json"),
         "--pdk-root", str(root), "--format", "json"],
        capture_output=True, text=True, cwd=REPO)
    (out / "klt.stdout.json").write_text(cp.stdout)
    (out / "klt.stderr.log").write_text(cp.stderr)
    if cp.returncode != 0:
        sys.stderr.write(f"klt place-and-route exited {cp.returncode}:\n{cp.stdout}{cp.stderr}")
        return 4
    report = json.loads(cp.stdout)
    text = json.dumps(report, indent=2, sort_keys=True).replace(str(out), "<scratch>")
    (out / "report.json").write_text(text.replace(str(REPO), "<repo>") + "\n")
    vpath = pathlib.Path(report["verilog_path"])
    outputs = {"prepared_netlist": sha256(netlist), "routed_def": sha256(report["def_path"]),
               "gds": sha256(report["gds_path"]), "verilog": sha256(vpath)}
    spef = report.get("spef_path")
    if spef and pathlib.Path(spef).is_file():
        outputs["spef"] = sha256(spef)
    sdf = vpath.parent / "slice_route.sdf"
    if sdf.is_file():
        outputs["sdf_without_date"] = "sha256:" + hashlib.sha256(
            regen.sdf_without_date(sdf.read_bytes())).hexdigest()
    provenance = report["provenance"]
    print(json.dumps({
        "feedthrough_equivalence": proof,
        "request_dropped": list(POST_ROUTE_EXTRACTION) if drop_post_route_extraction else [],
        "klt_version": provenance["klt_version"],
        "klt_git_commit": provenance["klt_git_commit"],
        "engine_version": report["engine_version"],
        "klayout_version": provenance["klayout_version"],
        "stage_reached": report["stage_reached"],
        "status": report["status"],
        "outputs": outputs,
    }, indent=2, sort_keys=True))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pdk-archive")
    ap.add_argument("--drop-post-route-extraction", action="store_true")
    args = ap.parse_args()
    try:
        return run(pathlib.Path(args.out), args.pdk_archive, args.drop_post_route_extraction)
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.stderr.write(f"pnr_at_pin: {e!r}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
