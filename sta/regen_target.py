#!/usr/bin/env python3
"""Regenerate the post-route target-clock STA record with `klt sta` (stdlib only; run as `python3 -I`).

Post-route record at the spec section-2 target clock (issue #436): times the committed routed DEF
(layout/slice_routed.def) with the committed post-route SPEF (layout/slice_routed.spef) at 0.25 ns
over both clock domains, with the spec section-5 clock assumptions on the core clock, exactly as
request sta/slice.sta.target.json states them. Uses the record's klt version via `uvx` (override
with $KLT). A measurement needs `openroad` on PATH. The pinned lambdapdk archive (spec/asap7-bringup.md)
is staged into a scratch PDK root by sta/regen.py's own stage_pdk, so the merged per-corner Liberty is
the one the pre-route record times against; pass --pdk-archive or it is downloaded to a scratch
directory. Nothing from it is written into the repo.

The 0.5 ns P&R sweep (slice.sta.routed.json and its reports) is not touched: it stays the comparison.

    regen_target.py --report slice.sta.target.r3.report.json
                               write a new record beside the committed one; refuse an existing path
    regen_target.py --check [--report ...]
                               `klt sta --check`, cheap mode: re-hash the request's DEF and the staged
                               Liberty against the record's provenance, no OpenSTA run. Exit 0 if still
                               consistent, 3 if drifted (klt's own exit codes)
    regen_target.py --check --rerun [--report ...]
                               full mode: re-run the flow and diff the verdict-bearing fields
"""
import argparse
import importlib.util
import json
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent


def _load_regen():
    spec = importlib.util.spec_from_file_location("regen", HERE / "regen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


REQUEST = HERE / "slice.sta.target.json"
REPORT = HERE / "slice.sta.target.r2.report.json"
KLT_REINSTALL_SPEC = "klayout-tools==0.10.12"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdk-archive")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--rerun", action="store_true")
    ap.add_argument("--report", type=pathlib.Path,
                    help=f"report path relative to sta/ or absolute (with --check, defaults to {REPORT.name})")
    args = ap.parse_args()
    if args.rerun and not args.check:
        ap.error("--rerun requires --check")
    if not args.check and args.report is None:
        ap.error("use --check to verify the committed record or --report to write a new one")
    report = HERE / (args.report or REPORT.name)
    if not args.check and os.path.lexists(report):
        ap.error(f"report already exists: {report}")
    klt = shlex.split(os.environ["KLT"]) if "KLT" in os.environ else ["uvx", "--from", KLT_REINSTALL_SPEC, "klt"]
    cmd = klt + ["sta", str(REQUEST), "--format", "json"]
    if args.check:
        cmd += ["--check", str(report)]
        if args.rerun:
            cmd.append("--rerun")
    regen = _load_regen()
    with tempfile.TemporaryDirectory(prefix="slice-sta-target-") as tmp:
        scratch = pathlib.Path(tmp)
        libs, others = regen.read_members(regen.L.fetch(scratch, args.pdk_archive))
        root = scratch / "pdk"
        regen.stage_pdk(root, libs, others)
        cp = subprocess.run(cmd + ["--pdk-root", str(root)], capture_output=True, text=True, cwd=REPO)
        if not args.check:
            if not cp.stdout.strip():
                sys.exit(f"klt sta exited {cp.returncode} with no report:\n{cp.stderr}")
            data = json.dumps(json.loads(cp.stdout), indent=2, sort_keys=True) + "\n"
            # Publish the complete report atomically without replacing a destination
            # that appeared while klt was running.
            with tempfile.TemporaryDirectory(prefix=".slice-sta-target-", dir=report.parent) as output_dir:
                staged = pathlib.Path(output_dir) / report.name
                staged.write_text(data)
                try:
                    os.link(staged, report)
                except FileExistsError:
                    ap.error(f"report already exists: {report}")
            print(f"klt sta exit {cp.returncode}; wrote {report.name}")
            return cp.returncode
    out = cp.stdout.strip() or cp.stderr.strip()
    if out:
        print(out)
    return cp.returncode


if __name__ == "__main__":
    sys.exit(main())
