#!/usr/bin/env python3
"""Regenerate sta/slice.sta.report.json with `klt sta` (stdlib only; run as `python3 -I`).

Pre-route record: `klt sta` links design/netlist/slice_asap7.v with no placement or
routing (geometry_source "netlist_estimate"). Needs `openroad` on PATH and `klt` (override
with $KLT, e.g. 'uvx --from klayout-tools==0.8.0 klt'). The pinned lambdapdk archive
(spec/asap7-bringup.md) is passed with --pdk-archive or downloaded to a scratch directory;
nothing from it is written into the repo.

For each RVT corner (tt, ss, ff) the five Liberty cell groups are concatenated under the
first header (design/lambdapdk.py, shared with design/synth/regen.py), because klt's list-merge refuses the
differing headers. The merged file therefore takes the AO group's operating condition;
the per-file nom_voltage/nom_temperature of every loaded group is read from the originals
and written to sta/operating-conditions.json, which is what the FF anomaly report cites.

    regen.py            overwrite the committed report and operating-conditions record
    regen.py --report slice.sta.r2.report.json
                        write a new appended record beside it; the old report is not touched
    regen.py --check-input [--report slice.sta.r5.report.json]
                        pure-python (no klt, OpenROAD or PDK): exit 0 if the request's netlist
                        still hashes to the record's provenance.input.content_hash, 3 if the
                        netlist drifted since the record was run, 2 on bad input. --report
                        defaults here to the current adopted record (r5; r6 is the RPIPE=1
                        variant that was not adopted and whose netlist has since drifted).
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
REQUEST = HERE / "slice.sta.json"
REPORT = HERE / "slice.sta.report.json"
OPCOND = HERE / "operating-conditions.json"
#: The current adopted record, and the --check-input default (sta/README.md):
#: r6 carried the RPIPE=1 read-pipeline variant that was not adopted, r7 was the
#: issue-#228 step-1 resynthesis record, r8 the issue-#253 driving_cell record,
#: and r9 is the issue-#287 record of the netlist re-synthesized with the 17
#: klt KNOWN_UNSUPPORTED_ASAP7_CELLS masters added to constraints.dont_use. r10
#: is the issue-#72 record of the FLAGMOD = 1 variant of that netlist (the
#: `empty` flag in its own module), measured and not adopted, so its netlist is
#: not the committed one either.
#: r12 is the issue-#20 / decision 0016 record of the netlist re-synthesized
#: with the 11 klt 0.10.0 series-order-port-swap KNOWN_UNSUPPORTED_ASAP7_CELLS
#: masters added to constraints.dont_use (38 excluded in total).
CURRENT_RECORD = "slice.sta.r12.report.json"

def _load_lambdapdk():
    path = REPO / "design" / "lambdapdk.py"
    spec = importlib.util.spec_from_file_location("lambdapdk", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L = _load_lambdapdk()

CORNERS = ["TT", "SS", "FF"]
LEFS = {"cell_lef": L.ROOT + "libs/asap7sc7p5t_rvt/lef/asap7sc7p5t_28_R.lef",
        "tech_lef": L.ROOT + "base/apr/asap7_tech.lef"}


def header_value(text, key):
    m = re.search(rf"^\s*{key}\s*:\s*([0-9.]+)\s*;", text, re.M)
    return float(m.group(1)) if m else None


def read_members(archive):
    want = {f"{L.NLDM}asap7sc7p5t_{g}_RVT_{c}_nldm.lib.gz": (c, g) for c in CORNERS for g in L.GROUPS}
    libs = {}
    others = {}
    with tarfile.open(archive) as tar:
        for m in tar:
            if m.name in want:
                c, g = want[m.name]
                libs[(c, g)] = gzip.decompress(tar.extractfile(m).read()).decode()
            elif m.name in LEFS.values():
                others[m.name] = tar.extractfile(m).read()
    if len(libs) != len(CORNERS) * len(L.GROUPS) or set(others) != set(LEFS.values()):
        sys.exit("pinned archive is missing RVT Liberty groups or LEF")
    return libs, others


def stage_pdk(root, libs, others):
    """Stage the PDK root handed to `klt sta` (shared with design/synth/variant_sweep.py): one
    merged Liberty per corner under lib/, the cell and tech LEFs under lef/, and a klt-pdk.json
    descriptor naming them. `libs` and `others` come from read_members; `root` need not exist yet."""
    (root / "lib").mkdir(parents=True)
    (root / "lef").mkdir()
    liberty = {}
    for c in CORNERS:
        (root / "lib" / f"asap7sc7p5t_rvt_{c}.lib").write_text(L.merged({g: libs[(c, g)] for g in L.GROUPS}))
        liberty[c.lower()] = f"lib/asap7sc7p5t_rvt_{c}.lib"
    views = {}
    for key, name in LEFS.items():
        (root / "lef" / pathlib.Path(name).name).write_bytes(others[name])
        views[key] = f"lef/{pathlib.Path(name).name}"
    views["tech_lef"] = {"nom": views["tech_lef"]}
    (root / "klt-pdk.json").write_text(json.dumps({
        "schema_version": 1, "variant": "asap7",
        "liberty": {"asap7sc7p5t_rvt": liberty},
        "views": {"asap7sc7p5t_rvt": views}}))


def operating_conditions(libs):
    rec = {}
    for c in CORNERS:
        files = {}
        for g in L.GROUPS:
            t = libs[(c, g)]
            files[f"asap7sc7p5t_{g}_RVT_{c}_nldm.lib.gz"] = {
                "nom_voltage": header_value(t, "nom_voltage"),
                "nom_temperature": header_value(t, "nom_temperature")}
        points = {(v["nom_voltage"], v["nom_temperature"]) for v in files.values()}
        rec[c] = {"files": files, "uniform": len(points) == 1}
    return {"schema": "asap7-ucie-phy.sta.operating-conditions/1",
            "source": f"lambdapdk v{L.VERSION} sha256:{L.SHA256}",
            "note": "read from each original Liberty header; the merged Liberty handed to "
                    "klt sta carries the AO group's header only",
            "corners": rec}


def check_input(request=None, report=None, out=sys.stderr):
    """Compare the request's netlist hash with the one a committed record was run against.

    Returns 0 on a match, 3 on drift, 2 on missing or unparseable input."""
    request = REQUEST if request is None else pathlib.Path(request)
    report = HERE / (report or CURRENT_RECORD)
    try:
        req = json.loads(request.read_text())
        recorded = json.loads(report.read_text())["provenance"]["input"]["content_hash"]
        netlist = (request.parent / req["verilog"]).read_bytes()
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"check-input: cannot read inputs: {e!r}", file=out)
        return 2
    current = "sha256:" + hashlib.sha256(netlist).hexdigest()
    if current == recorded:
        return 0
    print(f"drifted: netlist hashes to {current}\n"
          f"         report records      {recorded}\n"
          "remedy: KLT=<pinned klt> python3 -I sta/regen.py --report slice.sta.r<N>.report.json"
          " (append-only; needs openroad and the pinned lambdapdk archive)", file=out)
    return 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdk-archive")
    ap.add_argument("--check-input", action="store_true")
    ap.add_argument("--report", default=None,
                    help="report file name under sta/ (default: slice.sta.report.json when "
                    "writing; the current record, %s, with --check-input)" % CURRENT_RECORD)
    args = ap.parse_args()
    if args.check_input:
        return check_input(report=args.report)
    with tempfile.TemporaryDirectory(prefix="slice-sta-") as tmp:
        scratch = pathlib.Path(tmp)
        libs, others = read_members(L.fetch(scratch, args.pdk_archive))
        root = scratch / "pdk"
        stage_pdk(root, libs, others)
        cp = subprocess.run(
            shlex.split(os.environ.get("KLT", "klt")) + ["sta", str(REQUEST),
             "--pdk-root", str(root), "--format", "json"],
            capture_output=True, text=True, cwd=REPO)
        if not cp.stdout.strip():
            sys.exit(f"klt sta exited {cp.returncode} with no report:\n{cp.stderr}")
        report = json.loads(cp.stdout)
    out = HERE / (args.report or REPORT.name)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    OPCOND.write_text(json.dumps(operating_conditions(libs), indent=2) + "\n")
    print(f"klt sta exit {cp.returncode}; wrote {out.name}, {OPCOND.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
