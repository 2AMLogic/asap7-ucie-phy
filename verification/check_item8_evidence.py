#!/usr/bin/env python3
"""Check the inputs and summaries cited by the item 8 inventory."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "sta"))
import regen as sta_regen

CDL_PATH = "asap7/libs/asap7sc7p5t_rvt/netlist/asap7sc7p5t_28_R.cdl"
CDL_SHA256 = "3e3e2548fb8f571c2e373dcbf565ecb0288e6433e803fbf06561cb16b70caf53"
LVS_REQUEST = Path("evidence/item4-lvs/slice_routed.r23.request.json")
STA_REQUEST = Path("sta/slice.sta.routed.json")


def read_json(path):
    return json.loads(path.read_text())


def pinned_archive(scratch):
    supplied = os.environ.get("LAMBDAPDK_ARCHIVE")
    if supplied and not Path(supplied).is_file():
        raise ValueError(f"LAMBDAPDK_ARCHIVE does not name a file: {supplied}")
    return sta_regen.L.fetch(scratch, supplied)


def pin_order_digest():
    pdk_root = os.environ.get("PDK_ROOT")
    if pdk_root:
        return hashlib.sha256((Path(pdk_root) / CDL_PATH).read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as scratch:
        with tarfile.open(pinned_archive(Path(scratch))) as archive:
            member = sta_regen.L.ROOT + CDL_PATH.removeprefix("asap7/")
            with archive.extractfile(archive.getmember(member)) as cdl:
                return hashlib.sha256(cdl.read()).hexdigest()


def check_lvs(report_path):
    request = read_json(LVS_REQUEST)
    if request["reference"]["pin_order_files"] != [f"$PDK_ROOT/{CDL_PATH}"]:
        raise ValueError(f"{LVS_REQUEST}: expected the pinned pin-order CDL path")

    sources = read_json(report_path)["provenance"].get("pin_order_sources")
    if (
        not isinstance(sources, list)
        or len(sources) != 1
        or not isinstance(sources[0], dict)
        or sources[0].get("sha256") != CDL_SHA256
    ):
        raise ValueError(f"{report_path}: expected exactly one pin-order source with SHA-256 {CDL_SHA256}")
    actual = pin_order_digest()
    if actual != CDL_SHA256:
        raise ValueError(f"{CDL_PATH}: SHA-256 {actual} does not match {CDL_SHA256}")

    result = subprocess.run([
        "klt", "lvs", "--check", str(report_path), "--format", "json",
        "--layout", str(LVS_REQUEST.parent / request["layout"]["file"]),
        "--reference", str(LVS_REQUEST.parent / request["reference"]["netlist"]),
    ], capture_output=True, text=True)
    if result.returncode not in (0, 4):
        raise ValueError(result.stdout or result.stderr)

    checks = {check["field"]: check for check in json.loads(result.stdout)["checks"]}
    required = ("environment.layout_sha256", "environment.reference_sha256", "provenance.deck.content_hash")
    pin_field = "provenance.pin_order_sources[0].sha256"
    pin_check = checks.pop(pin_field)
    # klt 0.10.0 redacts this source's path. The byte check above supplies its digest.
    pin_verified = pin_check["match"] or pin_check.get("status") == "unverifiable"
    if not all(field in checks for field in required) or not all(c["match"] for c in checks.values()):
        raise ValueError(result.stdout)
    if not pin_verified or pin_check["expected"] != CDL_SHA256:
        raise ValueError(result.stdout)


def check_routed_sta(report_path):
    request = read_json(STA_REQUEST)
    report = read_json(report_path)
    spef = (STA_REQUEST.parent / request["spef"]).resolve()
    digest = "sha256:" + hashlib.sha256(spef.read_bytes()).hexdigest()
    if report["spef_path"] != {"scope": "repo", "path": str(spef.relative_to(REPO))} or (
        report["spef_content_hash"] != digest
    ):
        raise ValueError(f"{report_path}: routed SPEF path or SHA-256 differs from the request input")

    constraints = request["constraints"]
    clock = {"port": constraints["clock_port"], "period_ns": constraints["clock_period_ns"]}
    if report["hdl_toplevel"] != request["hdl_toplevel"] or report["clock_targets"]["clocks"] != [clock]:
        raise ValueError(f"{report_path}: top module or clock differs from the STA request")

    # The native cheap check covers the DEF and each Liberty, without invoking OpenROAD.
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        pdk = scratch / "asap7"
        sta_regen.stage_pdk(pdk, *sta_regen.read_members(pinned_archive(scratch)))
        subprocess.run([
            "klt", "sta", str(STA_REQUEST), "--pdk", "asap7", "--pdk-root", str(pdk),
            "--check", str(report_path),
        ], check=True)


def check_drc_run(record_path):
    record = read_json(record_path)
    streams = record["committed_streams"]
    results = {"slice_routed": streams["slice_routed"], "lane_column": streams["lane_column"]}
    for name in ("tx_cell", "rx_cell", "tx_clk_cell", "rx_clk_cell"):
        results[name] = streams["cells"][name]

    deck = record["tool"]["deck"]["content_hash"]
    expected_envelopes = {
        "slice_routed": "slice_routed.r15.envelope.json",
        "lane_column": "lane_column.r16.envelope.json",
        "tx_cell": "tx_cell.r16.envelope.json",
        "rx_cell": "rx_cell.r16.envelope.json",
        "tx_clk_cell": "tx_clk_cell.r16.envelope.json",
        "rx_clk_cell": "rx_clk_cell.r16.envelope.json",
    }
    for name, result in results.items():
        envelope_name = expected_envelopes[name]
        if result["envelope"] != envelope_name:
            raise ValueError(f"{record_path}: expected {envelope_name} for {name}")
        envelope = read_json(record_path.with_name(envelope_name))
        expected = {
            "input": envelope["file"]["path"],
            "input_content_hash": envelope["provenance"]["input"]["content_hash"],
            "status": envelope["status"],
            "violation_count": envelope["violation_count"],
            "rule_counts": envelope["rule_counts"],
            "coverage_assertion_satisfied": envelope["coverage_assertion"]["satisfied"],
        }
        if name in ("slice_routed", "lane_column"):
            expected.update({
                "rules_violated": len(envelope["rule_counts"]),
                "markers_in_envelope": len(envelope["violations"]),
                "violations_truncated": envelope.get("violations_truncated", False),
            })
        for field, value in expected.items():
            if result[field] != value:
                raise ValueError(f"{record_path}: {name}.{field} differs from {envelope_name}")
        if deck != envelope["provenance"]["deck"]["content_hash"]:
            raise ValueError(f"{record_path}: deck SHA-256 differs from {envelope_name}")


def main():
    commands = {
        "lvs": check_lvs,
        "sta": check_routed_sta,
        "drc-run": check_drc_run,
        "fetch-pdk": lambda directory: sta_regen.L.fetch(directory, None),
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=commands)
    parser.add_argument("path", type=Path, help="report path or scratch directory for fetch-pdk")
    args = parser.parse_args()
    try:
        commands[args.command](args.path)
    except (OSError, KeyError, TypeError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
