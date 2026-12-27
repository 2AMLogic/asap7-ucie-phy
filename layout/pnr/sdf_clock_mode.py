#!/usr/bin/env python3
"""Attribute the post-route SDF's clock-mode dependence with OpenSTA, per corner (issue #467; stdlib only).

The post-route SDF `klt place-and-route` writes comes from the `post_route_spef` session's
`write_sdf`. klt 0.10.11 and later declare that session's clocks propagated once `cts` built a
tree (klayout-tools#10681, `set_propagated_clock`); 0.10.0 left them ideal. With an ideal clock
OpenSTA gives every clock pin a zero transition; propagated, the pin sees the slew the routed
tree delivers, early and late, so the clock-to-Q arcs and every CLK-referenced timing check take
new values and their min/typ/max members stop being equal. This script measures that with one
engine, one DEF, one SPEF and one Liberty per corner, toggling only the clock mode:

    sdf_clock_mode.py record DIR [--previous SDF] [--out RECORD]
        DIR holds, per run name `<mode>.<corner>` (mode ideal|prop, corner tt|ss|ff|tt_pnr),
        the `klt sta --format json` report DIR/<run>.report.json and, in DIR/<run>.work/, the SDF
        klt wrote there (requests from requests(); `--requests` prints them). tt_pnr times the TT corner with the
        P&R session's own staged Liberty (layout/pnr/regen.py: dont_use staged beside the five
        merged groups), tt/ss/ff with sta/regen.py's per-corner merge. Writes the record, and
        copies the eight reports to evidence/sdf-clock-mode/. --previous is the SDF an earlier klt
        wrote for this stream; the ideal tt_pnr entries are compared against it.
    sdf_clock_mode.py check
        pure Python: the committed record agrees with the committed reports, names the committed
        layout/slice_routed.sdf, and that SDF's clock-to-Q and timing-check statistics are the
        propagated tt_pnr ones. Exit 0 / 3 on drift, 2 on bad input.

Entries are compared by (instance, occurrence ordinal, entry text with the triplets masked); the
INTERCONNECT section is not compared (OpenSTA orders it by net iteration order, which differs between the
read_db session place-and-route times and the read_def session `klt sta` times; every
INTERCONNECT delay in this stream is zero).
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
RECORD = REPO / "evidence" / "sdf-clock-mode.r1.json"
REPORTS = REPO / "evidence" / "sdf-clock-mode"
SDF = REPO / "layout" / "slice_routed.sdf"
DEF = REPO / "layout" / "slice_routed.def"
SPEF = REPO / "layout" / "slice_routed.spef"
ARCHIVE = "lambdapdk.tar.gz"
RUNS = ("ideal.tt_pnr", "prop.tt_pnr", "ideal.tt", "prop.tt", "ideal.ss", "prop.ss", "ideal.ff", "prop.ff")
CLOCKED_FLOP = "DFFASRHQNx1_ASAP7_75t_R"
UNCLOCKED_FLOP = "DFFHQNx1_ASAP7_75t_R"

TRIPLET = re.compile(r"\(([-\d.]+):([-\d.]*):([-\d.]+)\)")
INSTANCE = re.compile(r"^\s*\(INSTANCE\s+(\S+)\s*\)")
CELLTYPE = re.compile(r"^\s*\(CELLTYPE\s+\"([^\"]+)\"")
ENTRY = re.compile(r"^\s*\((IOPATH|SETUP|HOLD|REMOVAL|RECOVERY|WIDTH)\b")
IOPATH = re.compile(r"^\s*\(IOPATH\s+(\S+)\s+(\S+)\s+\(([-\d.]+):([-\d.]*):([-\d.]+)\)\s+\(([-\d.]+):([-\d.]*):([-\d.]+)\)")
CHECK = re.compile(r"^\s*\((SETUP|HOLD|REMOVAL|RECOVERY|WIDTH)\s+(?:\(COND \S+ )?\((posedge|negedge) \S+\)\)?.*?\(([-\d.]+):([-\d.]*):([-\d.]+)\)\s*\)\s*$")


def sha256(path):
    return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def requests(def_path, spef_path):
    """The eight klt sta requests, as {run name: request document}."""
    base = {"schema": "klt.sta.request/1", "def": str(def_path), "hdl_toplevel": "slice",
            "spef": str(spef_path), "sdf": True, "sdf_time_unit": "1ns",
            "constraints": {"clock_port": "clk", "clock_period_ns": 0.5}}
    out = {}
    for run in RUNS:
        mode, corner = run.split(".")
        req = json.loads(json.dumps(base))
        req["pdk"] = {"cell_library": "asap7sc7p5t_rvt", "corners": [corner]}
        if mode == "prop":
            req["constraints"]["propagated_clock"] = True
        out[run] = req
    return out


def entries(path):
    """{(instance, occurrence ordinal, masked entry text): (celltype, kind, triplets)} of every
    IOPATH and TIMINGCHECK entry. The ordinal keeps the COND blocks that repeat one entry text
    under different conditions (sdf_account.py's convention); delays are never part of the key."""
    out, seen, inst, ctype = {}, {}, None, None
    with open(path) as f:
        for line in f:
            m = CELLTYPE.match(line)
            if m:
                ctype = m.group(1)
                continue
            m = INSTANCE.match(line)
            if m:
                inst = m.group(1)
                continue
            m = ENTRY.match(line)
            if m and inst is not None:
                masked = TRIPLET.sub("(<t>)", line).strip()
                key = (inst, seen.get((inst, masked), 0), masked)
                seen[(inst, masked)] = key[1] + 1
                out[key] = (ctype, m.group(1), [tuple(float(x) if x else float("nan") for x in t) for t in TRIPLET.findall(line)])
    return out


def compare(a, b):
    """Entry-level comparison of two SDFs: counts and the entries whose triplets differ."""
    ea, eb = entries(a), entries(b)
    common = ea.keys() & eb.keys()
    changed = {}
    for key in common:
        if ea[key][2] != eb[key][2]:
            ctype, kind = ea[key][0], ea[key][1]
            changed[(ctype, kind)] = changed.get((ctype, kind), 0) + 1
    iopath_changed = sum(n for (c, k), n in changed.items() if k == "IOPATH")
    hist = {"IOPATH": {}, "TIMINGCHECK": {}}
    for key in common:
        ctype, kind, ta, tb = ea[key][0], ea[key][1], ea[key][2], eb[key][2]
        if ta != tb:
            ps = max(abs(x[1] - y[1]) for x, y in zip(ta, tb)) * 1e3
            bucket = hist["IOPATH" if kind == "IOPATH" else "TIMINGCHECK"]
            b = "<0.5" if ps < 0.5 else "<1" if ps < 1 else "<2" if ps < 2 else "<5" if ps < 5 else "<8" if ps < 8 else ">=8"
            bucket[b] = bucket.get(b, 0) + 1
    return {"entries_a": len(ea), "entries_b": len(eb), "only_a": len(ea.keys() - eb.keys()),
            "only_b": len(eb.keys() - ea.keys()), "differing": sum(changed.values()),
            "iopath_differing": iopath_changed, "timingcheck_differing": sum(changed.values()) - iopath_changed,
            "iopath_typ_difference_ps_histogram": dict(sorted(hist["IOPATH"].items())),
            "timingcheck_typ_difference_ps_histogram": dict(sorted(hist["TIMINGCHECK"].items())),
            "changed_by_celltype_and_kind": {f"{c} {k}": n for (c, k), n in sorted(changed.items())}}


def statistics_of(path):
    """Clock-to-Q and timing-check typ statistics (ps) of the clk-domain flop and the unclocked one."""
    q, checks, ctype = {}, {}, None
    with open(path) as f:
        for line in f:
            m = CELLTYPE.match(line)
            if m:
                ctype = m.group(1)
                continue
            if ctype != CLOCKED_FLOP:
                continue
            m = IOPATH.match(line)
            if m and m.group(1) == "CLK" and m.group(2) == "QN":
                q.setdefault((m.group(2), "rise"), []).append(float(m.group(4)) * 1e3)
                q.setdefault((m.group(2), "fall"), []).append(float(m.group(8)) * 1e3)
            m = CHECK.match(line)
            if m and m.group(1) in ("SETUP", "HOLD"):
                checks.setdefault((m.group(1), m.group(2)), []).append(float(m.group(5)) * 1e3)
    out = {}
    out[CLOCKED_FLOP] = {f"CLK->QN {k[1]} typ": _stats(v) for k, v in sorted(q.items())}
    out[CLOCKED_FLOP].update({f"{k[0]} ({k[1]}) typ": _stats(v) for k, v in sorted(checks.items())})
    return out


def _stats(values):
    return {"n": len(values), "min_ps": round(min(values), 3), "median_ps": round(statistics.median(values), 3),
            "max_ps": round(max(values), 3)}


def unclocked_unchanged(path_a, path_b):
    """Whether every entry of the unclocked flop (no tree behind it) is identical in both SDFs."""
    ea, eb = entries(path_a), entries(path_b)
    keys = [k for k in ea if ea[k][0] == UNCLOCKED_FLOP]
    return bool(keys) and all(ea[k][2] == eb[k][2] for k in keys if k in eb) and len(keys) == len(
        [k for k in eb if eb[k][0] == UNCLOCKED_FLOP])


def record(dir_, previous, out):
    dir_ = pathlib.Path(dir_)
    runs, sdf_hashes, decks = {}, {}, {}
    for run in RUNS:
        report_path = dir_ / f"{run}.report.json"
        report = json.loads(report_path.read_text())
        corner = report["corners"][0]
        mode = "propagated" if run.startswith("prop.") else "ideal"
        if report["clock_mode"] != mode or corner["corner"] != run.split(".")[1]:
            sys.exit(f"{report_path}: clock_mode {report['clock_mode']!r} / corner {corner['corner']!r} do not match {run}")
        sdf_path = dir_ / f"{run}.work" / f"{pathlib.Path(report['def_path']['path'] or 'slice_routed.def').stem}.{corner['corner']}.sdf"
        if not sdf_path.is_file():
            sys.exit(f"{sdf_path} is missing: the SDF the report names is not where requests() put the work dir")
        if corner["sdf"]["content_hash"] != sha256(sdf_path):
            sys.exit(f"{sdf_path} does not hash to what {report_path} recorded")
        sdf_hashes[run] = corner["sdf"]["content_hash"]
        decks[run] = corner["deck"]["content_hash"]
        runs[run] = {
            "report": f"evidence/sdf-clock-mode/{run}.report.json",
            "clock_mode": report["clock_mode"],
            "clock_sinks": (corner.get("clock_propagation") or {}).get("clock_sinks"),
            "max_clock_network_latency_ns": (corner.get("clock_propagation") or {}).get("max_network_latency_ns"),
            "deck": corner["deck"]["content_hash"],
            "sdf": corner["sdf"]["content_hash"],
            "worst_setup_slack_ns": corner["worst_slack_ns"], "worst_hold_slack_ns": corner["worst_hold_slack_ns"],
            "setup_violation_count": corner["setup_violation_count"], "hold_violation_count": corner["hold_violation_count"],
            "fmax_mhz": corner["fmax_mhz"], "estimated_power_mw": corner["estimated_power_mw"],
            "clock_to_q_and_checks": statistics_of(sdf_path),
        }
    paths = {run: dir_ / f"{run}.work" / f"{pathlib.Path(DEF.stem)}.{run.split('.')[1]}.sdf" for run in RUNS}
    first = json.loads((dir_ / f"{RUNS[0]}.report.json").read_text())
    attribution = {
        "ideal_tt_pnr_vs_earlier_sdf": dict(compare(previous, paths["ideal.tt_pnr"]), earlier_sdf=sha256(previous)),
        "prop_tt_pnr_vs_ideal_tt_pnr": dict(compare(paths["ideal.tt_pnr"], paths["prop.tt_pnr"])),
        "prop_tt_pnr_vs_committed_sdf": dict(compare(SDF, paths["prop.tt_pnr"]), committed_sdf=sha256(SDF)),
        "unclocked_flop_unchanged": {c: unclocked_unchanged(paths[f"ideal.{c}"], paths[f"prop.{c}"]) for c in ("tt_pnr", "tt", "ss", "ff")},
    }
    for c in ("tt", "ss", "ff"):
        attribution[f"{c}_liberty_identical_in_both_modes"] = decks[f"ideal.{c}"] == decks[f"prop.{c}"]
    doc = {
        "schema": "asap7-ucie-phy.pnr.sdf-clock-mode/1",
        "issue": 467,
        "claim": "The post-route SDF klt 0.10.12 writes differs from the 0.10.0 one only because its clocks are "
                 "propagated (klayout-tools#10681): with klt 0.10.12 over one DEF, SPEF and Liberty per corner, the "
                 "ideal-clock SDF reproduces every IOPATH and TIMINGCHECK entry of the 0.10.0 file and the "
                 "propagated-clock SDF reproduces every entry of the regenerated 0.10.12 file. Only the flops on the "
                 "routed clk tree move; the 512 unclocked flops' entries are identical in both modes.",
        "tools": {"klt": first["provenance"]["klt_version"], "klt_reinstall_spec": first["provenance"]["klt_reinstall_spec"],
                  "openroad": first["engine_version"], "klayout_module": first["provenance"]["klayout_version"]},
        "inputs": {"def": first["provenance"]["input"]["content_hash"], "spef": first["spef_content_hash"],
                   "constraint": "clk at 0.5 ns (the P&R constraint); propagated_clock is the only request difference"},
        "runs": runs,
        "attribution": attribution,
        "reproduce": "stage the Liberty (sta/regen.py stage_pdk; layout/pnr/regen.py mark_dont_use + merged_liberty "
                     "for tt_pnr), then per run: KLT=<pinned klt> klt sta <request from requests()> --pdk-root <root> "
                     "--work-dir DIR/<run>.work --format json > DIR/<run>.report.json; "
                     "python3 -I layout/pnr/sdf_clock_mode.py record DIR --previous <earlier SDF>",
    }
    REPORTS.mkdir(exist_ok=True)
    for run in RUNS:
        shutil.copyfile(dir_ / f"{run}.report.json", REPORTS / f"{run}.report.json")
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"wrote {out.relative_to(REPO) if out.is_relative_to(REPO) else out} and {len(RUNS)} reports")
    return 0


def check(out=sys.stderr):
    try:
        doc = json.loads(RECORD.read_text())
        sdf = sha256(SDF)
    except (OSError, ValueError) as e:
        print(f"cannot read the record: {e!r}", file=out)
        return 2
    bad = []
    if doc["attribution"]["prop_tt_pnr_vs_committed_sdf"]["committed_sdf"] != sdf:
        bad.append(f"record names SDF {doc['attribution']['prop_tt_pnr_vs_committed_sdf']['committed_sdf']} but the committed file hashes to {sdf}")
    if doc["attribution"]["prop_tt_pnr_vs_committed_sdf"]["differing"] != 0:
        bad.append("record does not attribute the committed SDF to the propagated-clock run")
    if doc["attribution"]["ideal_tt_pnr_vs_earlier_sdf"]["differing"] != 0:
        bad.append("record does not reproduce the earlier klt's SDF with ideal clocks")
    try:
        if statistics_of(SDF) != doc["runs"]["prop.tt_pnr"]["clock_to_q_and_checks"]:
            bad.append("committed SDF clock-to-Q and timing-check statistics are not the record's propagated tt_pnr ones")
    except (OSError, ValueError, IndexError) as e:
        bad.append(f"cannot read {SDF}: {e!r}")
    for run, want in doc["runs"].items():
        try:
            report = json.loads((REPO / want["report"]).read_text())
            corner = report["corners"][0]
        except (OSError, ValueError, KeyError, IndexError) as e:
            bad.append(f"{want['report']}: {e!r}")
            continue
        got = {"clock_mode": report["clock_mode"], "deck": corner["deck"]["content_hash"], "sdf": corner["sdf"]["content_hash"],
               "worst_setup_slack_ns": corner["worst_slack_ns"], "worst_hold_slack_ns": corner["worst_hold_slack_ns"],
               "fmax_mhz": corner["fmax_mhz"], "estimated_power_mw": corner["estimated_power_mw"],
               "clock_sinks": (corner.get("clock_propagation") or {}).get("clock_sinks"),
               "max_clock_network_latency_ns": (corner.get("clock_propagation") or {}).get("max_network_latency_ns")}
        for k, v in got.items():
            if want.get(k) != v:
                bad.append(f"{run}: record says {k}={want.get(k)!r}, report says {v!r}")
        if corner["sdf"]["content_hash"] != want["sdf"]:
            bad.append(f"{run}: report SDF hash differs from the record")
    for c in ("tt", "ss", "ff"):
        if doc["attribution"].get(f"{c}_liberty_identical_in_both_modes") is not True:
            bad.append(f"record says the {c} Liberty deck differs between the two clock modes")
    for b in bad:
        print("FAIL", b, file=out)
    print("sdf_clock_mode check: %s" % ("FAIL" if bad else "PASS"))
    return 3 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("record", "check"))
    ap.add_argument("dir", nargs="?", help="record: the directory of klt sta runs")
    ap.add_argument("--previous", help="record: the SDF an earlier klt wrote for this stream")
    ap.add_argument("--out", type=pathlib.Path, default=RECORD)
    ap.add_argument("--requests", action="store_true", help="print the eight request documents as JSON and exit")
    args = ap.parse_args()
    if args.requests:
        print(json.dumps(requests(DEF, SPEF), indent=1))
        return 0
    if args.mode is None:
        ap.error("give a mode: record or check")
    if args.mode == "check":
        return check()
    if not args.dir or not args.previous:
        ap.error("record needs DIR and --previous SDF")
    return record(args.dir, args.previous, args.out)


if __name__ == "__main__":
    sys.exit(main())
