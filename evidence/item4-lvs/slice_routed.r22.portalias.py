#!/usr/bin/env python3
"""r22 census of the routed-slice LVS residue: cross-checks layout/slice_routed.def
PINS bindings against layout/slice_routed.v and the committed r17-r21 LVS reports.

All results are predictive-ASAP7 tool outputs; nothing implies fabrication.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

PINS_BLOCK_RE = re.compile(r"^\s*PINS\s+(\d+)\s*;(.*?)^\s*END\s+PINS\b", re.M | re.S)
PIN_ENTRY_RE = re.compile(
    r"^\s*-\s+(\S+)\s+\+\s+NET\s+(\S+)(?:\s+\+\s+SPECIAL)?\s+\+\s+DIRECTION\s+(\S+)\s+\+\s+USE\s+(\S+)",
    re.M,
)
ASSIGN_RE = re.compile(r"^\s*assign\s+([^=;]+?)\s*=\s*([^;]+?)\s*;", re.M)
PORT_CONN_RE = re.compile(r"\.\w+\(\s*([^()]+?)\s*\)")
INDEXED_RE = re.compile(r"^(.+?)\[(\d+)\]$")


def _natural_key(name: str) -> tuple[str, int, str]:
    m = INDEXED_RE.match(name)
    if m:
        return (m.group(1), int(m.group(2)), name)
    return (name, -1, name)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_def_pins(def_text: str) -> list[dict[str, str]]:
    block = PINS_BLOCK_RE.search(def_text)
    if not block:
        raise ValueError("DEF text contains no PINS ... END PINS section")
    declared = int(block.group(1))
    pins = [
        {
            "pin": m.group(1),
            "net": m.group(2),
            "direction": m.group(3),
            "use": m.group(4),
        }
        for m in PIN_ENTRY_RE.finditer(block.group(2))
    ]
    if len(pins) != declared:
        raise ValueError(
            f"DEF PINS declared {declared} entries but parsed {len(pins)}"
        )
    pins.sort(key=lambda e: (_natural_key(e["pin"]), _natural_key(e["net"])))
    return pins


def aliased_def_pins(pins: list[dict[str, str]]) -> list[dict[str, str]]:
    return [entry for entry in pins if entry["pin"] != entry["net"]]


def _extract_tokens(expr: str) -> list[str]:
    return [tok.strip() for tok in re.findall(r"[^\s,{}+]+", expr) if tok.strip()]


def audit_verilog_bindings(
    verilog_text: str, aliases: list[dict[str, str]]
) -> dict[str, object]:
    assign_pairs: set[tuple[str, str]] = set()
    assign_count = 0
    for m in ASSIGN_RE.finditer(verilog_text):
        assign_count += 1
        lhs_toks = _extract_tokens(m.group(1))
        rhs_toks = _extract_tokens(m.group(2))
        for lt in lhs_toks:
            for rt in rhs_toks:
                assign_pairs.add((lt, rt))
                assign_pairs.add((rt, lt))

    conn_counts: collections.Counter[str] = collections.Counter()
    for m in PORT_CONN_RE.finditer(verilog_text):
        for tok in _extract_tokens(m.group(1)):
            conn_counts[tok] += 1

    dropped: list[dict[str, str]] = []
    bound_by_assign: list[dict[str, str]] = []
    bound_directly: list[dict[str, str]] = []
    other: list[dict[str, str]] = []

    for alias in aliases:
        pin = alias["pin"]
        net = alias["net"]
        if (pin, net) in assign_pairs:
            bound_by_assign.append(alias)
        elif conn_counts[pin] > 0:
            bound_directly.append(alias)
        elif conn_counts[pin] == 0 and conn_counts[net] > 0:
            dropped.append(alias)
        else:
            other.append(alias)

    return {
        "assign_count": assign_count,
        "dropped": dropped,
        "dropped_count": len(dropped),
        "bound_by_assign": bound_by_assign,
        "bound_by_assign_count": len(bound_by_assign),
        "bound_directly": bound_directly,
        "bound_directly_count": len(bound_directly),
        "other": other,
        "other_count": len(other),
        "pin_connection_counts": {a["pin"]: conn_counts[a["pin"]] for a in aliases},
        "net_connection_counts": {a["net"]: conn_counts[a["net"]] for a in aliases},
        "total_aliased_net_loads": sum(conn_counts[a["net"]] for a in aliases),
    }


def emit_scratch_reference(
    verilog_text: str, aliases: list[dict[str, str]]
) -> str:
    if "endmodule" not in verilog_text:
        raise ValueError("Verilog text has no endmodule terminator")
    ordered = sorted(
        aliases, key=lambda a: (_natural_key(a["net"]), _natural_key(a["pin"]))
    )
    lines: list[str] = []
    for alias in ordered:
        direction = alias["direction"].upper()
        if direction == "INPUT":
            lines.append(f" assign {alias['net']} = {alias['pin']};")
        elif direction == "OUTPUT":
            lines.append(f" assign {alias['pin']} = {alias['net']};")
        else:
            raise ValueError(
                f"Unsupported DEF pin direction {alias['direction']!r} for {alias['pin']}"
            )
    idx = verilog_text.rfind("endmodule")
    insertion = "\n".join(lines) + "\n" if lines else ""
    tail = verilog_text[idx:]
    if not tail.endswith("\n"):
        tail += "\n"
    return verilog_text[:idx] + insertion + tail


def crosscheck_lvs_report(
    report: dict[str, object], dropped_aliases: list[dict[str, str]]
) -> dict[str, object]:
    mismatches = report["mismatches"]
    counts = report["counts"]
    expected_pins = {a["pin"].upper() for a in dropped_aliases}
    expected_nets = {a["net"].upper() for a in dropped_aliases}

    rejected_pins = {
        m["details"]["anchored_top_level_pin"]
        for m in mismatches
        if m.get("category") == "hints.rejected"
    }
    if rejected_pins != expected_pins:
        raise ValueError(
            f"hints.rejected pin set ({len(rejected_pins)}) != dropped DEF pins ({len(expected_pins)})"
        )

    net_surplus = counts["nets"]["reference"] - counts["nets"]["layout"]
    if net_surplus != len(dropped_aliases):
        raise ValueError(
            f"reference net surplus {net_surplus} != dropped alias count {len(dropped_aliases)}"
        )

    merged_refs = {
        (m.get("net") or {}).get("reference")
        for m in mismatches
        if m.get("category") == "net.merged"
    }
    missing_merged = sorted(expected_nets - merged_refs)
    if missing_merged:
        raise ValueError(
            f"aliased nets missing from net.merged: {missing_merged[:5]}"
        )

    split_entries = [m for m in mismatches if m.get("category") == "net.split"]
    split_ids = sorted(
        {(m.get("net") or {}).get("layout_id") for m in split_entries}
    )
    split_names = sorted(
        {(m.get("net") or {}).get("layout") for m in split_entries}
    )

    known_limits = sorted(
        [
            {
                "cell": m["details"]["cell"],
                "layout_count": m["details"]["layout_count"],
                "reference_count": m["details"]["reference_count"],
            }
            for m in mismatches
            if m.get("category") == "topology.known_limitation"
        ],
        key=lambda d: d["cell"],
    )

    return {
        "hints_rejected_count": len(rejected_pins),
        "hints_rejected_exact_match": True,
        "reference_net_surplus": net_surplus,
        "all_aliased_nets_in_net_merged": True,
        "net_merged_count": sum(
            1 for m in mismatches if m.get("category") == "net.merged"
        ),
        "net_split_count": len(split_entries),
        "net_split_unique_layout_ids": split_ids,
        "net_split_unique_layout_names": split_names,
        "topology_known_limitations": known_limits,
    }


def _historical_signature(repo_root: Path, tag: str) -> dict[str, object]:
    path = repo_root / "evidence" / "item4-lvs" / f"slice_routed.{tag}.report.json"
    rep = json.loads(path.read_text())
    hr = {
        m["details"]["anchored_top_level_pin"]
        for m in rep["mismatches"]
        if m.get("category") == "hints.rejected"
    }
    splits = [m["net"] for m in rep["mismatches"] if m.get("category") == "net.split"]
    merged_des = sum(
        1
        for m in rep["mismatches"]
        if m.get("category") == "net.merged"
        and ((m.get("net") or {}).get("reference") or "").startswith("DES_WORD[")
    )
    return {
        "report": f"evidence/item4-lvs/slice_routed.{tag}.report.json",
        "klt_version": rep["provenance"]["klt_version"],
        "error_count": rep["error_count"],
        "nets": rep["counts"]["nets"],
        "devices": rep["counts"]["devices"],
        "hints_rejected_count": len(hr),
        "hints_rejected_all_rx_a_or_rx_b": bool(hr)
        and all(p.startswith(("RX_A[", "RX_B[")) for p in hr),
        "net_merged_des_word_count": merged_des,
        "net_split_count": len(splits),
        "net_split_unique_layout_names": sorted({net["layout"] for net in splits}),
        "net_split_unique_layout_ids": sorted({net["layout_id"] for net in splits if "layout_id" in net}),
    }


# Input digests recorded at measurement time, shared by the seven probe rows.
MEASURED_LAYOUT = "e1735f767c6484484e302a5969e714674e3a760bc246e8eeb7973d6b2a379f46"
MEASURED_VERILOG = "cd4fe2e6e22aa562545a85d0bf6155f7cc1cbfda36a75e3cd3b18905b2552c06"
MEASURED_SCRATCH = "509c1a966696c49e6107fdc371806de93b543b074a51b761c99c7cfc720d4a49"
R22_DEF = "86e61cc4d67d8ab225458625d3c678dfbe8196892873e8c2e47d859527a21b64"
R21_REPORT = "40b78d95ddd5347ff6ef59d20d9a8f0671b87c49485bfc62a092492df6450231"


def require_digest(label: str, actual: str, expected: str) -> None:
    if actual != expected:
        raise ValueError(f"r22 {label} SHA-256 mismatch: expected {expected}, got {actual}")


SCRATCH_DIAGNOSTIC_PROBES = [
    {
        "probe": "r21_committed_baseline",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "layout/slice_routed.v (committed, unpatched)",
        "reference_sha256": MEASURED_VERILOG,
        "finfet_bulk": {"nmos": "VSS", "pmos": "VDD"},
        "normalize_stacks": False,
        "status": "mismatch",
        "error_count": 6020,
        "nets_matched": 14368,
        "nets_layout": 15398,
        "nets_reference": 15462,
        "devices_matched": 26796,
        "devices_total": 28784,
        "power_connectivity": "unchecked",
    },
    {
        "probe": "unpatched_nmos_only_normalize_stacks",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "layout/slice_routed.v (committed, unpatched)",
        "reference_sha256": MEASURED_VERILOG,
        "finfet_bulk": {"nmos": "VSS"},
        "normalize_stacks": True,
        "status": "mismatch",
        "error_count": 6008,
        "nets_matched": 14376,
        "nets_layout": 15398,
        "nets_reference": 15462,
        "devices_matched": 26802,
        "devices_total": 28784,
        "power_connectivity": "unchecked",
    },
    {
        "probe": "scratch_ref_klt092_nmos_pmos_nonorm",
        "klt_version": "0.9.2",
        "klayout_version": "0.30.12",
        "reference": "scratch copy of layout/slice_routed.v + 64 DEF PINS assigns (not report of record)",
        "reference_sha256": MEASURED_SCRATCH,
        "finfet_bulk": {"nmos": "VSS", "pmos": "VDD"},
        "normalize_stacks": None,
        "status": "mismatch",
        "error_count": 13,
        "nets_matched": 15390,
        "nets_layout": 15398,
        "nets_reference": 15398,
        "devices_matched": 28778,
        "devices_total": 28784,
        "power_connectivity": "unchecked",
    },
    {
        "probe": "scratch_ref_klt0100_nmos_pmos_nonorm",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "scratch copy of layout/slice_routed.v + 64 DEF PINS assigns (not report of record)",
        "reference_sha256": MEASURED_SCRATCH,
        "finfet_bulk": {"nmos": "VSS", "pmos": "VDD"},
        "normalize_stacks": False,
        "status": "mismatch",
        "error_count": 13,
        "nets_matched": 15390,
        "nets_layout": 15398,
        "nets_reference": 15398,
        "devices_matched": 28778,
        "devices_total": 28784,
        "power_connectivity": "unchecked",
    },
    {
        "probe": "scratch_ref_klt0100_nmos_only_nonorm",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "scratch copy of layout/slice_routed.v + 64 DEF PINS assigns (not report of record)",
        "reference_sha256": MEASURED_SCRATCH,
        "finfet_bulk": {"nmos": "VSS"},
        "normalize_stacks": False,
        "status": "mismatch",
        "error_count": 13,
        "nets_matched": 15390,
        "nets_layout": 15398,
        "nets_reference": 15398,
        "devices_matched": 28778,
        "devices_total": 28784,
        "power_connectivity": "unchecked",
    },
    {
        "probe": "scratch_ref_klt0100_nmos_pmos_norm",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "scratch copy of layout/slice_routed.v + 64 DEF PINS assigns (not report of record)",
        "reference_sha256": MEASURED_SCRATCH,
        "finfet_bulk": {"nmos": "VSS", "pmos": "VDD"},
        "normalize_stacks": True,
        "status": "match",
        "error_count": 0,
        "nets_matched": 15398,
        "nets_layout": 15398,
        "nets_reference": 15398,
        "devices_matched": 28784,
        "devices_total": 28784,
        "power_connectivity": "match",
    },
    {
        "probe": "scratch_ref_klt0100_nmos_only_norm",
        "klt_version": "0.10.0",
        "klayout_version": "0.30.12",
        "reference": "scratch copy of layout/slice_routed.v + 64 DEF PINS assigns (not report of record)",
        "reference_sha256": MEASURED_SCRATCH,
        "finfet_bulk": {"nmos": "VSS"},
        "normalize_stacks": True,
        "status": "match",
        "error_count": 0,
        "nets_matched": 15398,
        "nets_layout": 15398,
        "nets_reference": 15398,
        "devices_matched": 28784,
        "devices_total": 28784,
        "power_connectivity": "match",
    },
]


def measured_probes(layout_sha: str, verilog_sha: str, scratch_sha: str) -> list[dict]:
    require_digest("GDS", layout_sha, MEASURED_LAYOUT)
    require_digest("unpatched reference", verilog_sha, MEASURED_VERILOG)
    require_digest("scratch reference", scratch_sha, MEASURED_SCRATCH)
    return [{**probe, "layout_sha256": MEASURED_LAYOUT} for probe in SCRATCH_DIAGNOSTIC_PROBES]


def build_census(repo_root: Path) -> dict[str, object]:
    def_path = repo_root / "layout" / "slice_routed.def"
    v_path = repo_root / "layout" / "slice_routed.v"
    gds_path = repo_root / "layout" / "slice_routed.gds"
    r21_path = repo_root / "evidence" / "item4-lvs" / "slice_routed.r21.report.json"

    def_bytes = def_path.read_bytes()
    v_bytes = v_path.read_bytes()
    report_bytes = r21_path.read_bytes()
    layout_sha = _sha256_file(gds_path)
    verilog_sha = hashlib.sha256(v_bytes).hexdigest()
    def_sha = hashlib.sha256(def_bytes).hexdigest()
    report_sha = hashlib.sha256(report_bytes).hexdigest()
    require_digest("r21 report", report_sha, R21_REPORT)
    r21 = json.loads(report_bytes)
    def_text = def_bytes.decode("utf-8")
    v_text = v_bytes.decode("utf-8")

    pins = parse_def_pins(def_text)
    aliases = aliased_def_pins(pins)
    audit = audit_verilog_bindings(v_text, aliases)
    scratch_ref = emit_scratch_reference(v_text, aliases)
    scratch_sha = hashlib.sha256(scratch_ref.encode("utf-8")).hexdigest()

    probes = measured_probes(layout_sha, verilog_sha, scratch_sha)
    require_digest("DEF", def_sha, R22_DEF)
    xcheck = crosscheck_lvs_report(r21, audit["dropped"])

    if len(pins) != 268:
        raise ValueError(f"expected 268 DEF pins (266 signal + VDD/VSS), got {len(pins)}")
    signal_pins = [p for p in pins if p["use"] == "SIGNAL"]
    if len(signal_pins) != 266:
        raise ValueError(f"expected 266 SIGNAL DEF pins, got {len(signal_pins)}")
    if len(aliases) != 64:
        raise ValueError(f"expected 64 aliased DEF pins, got {len(aliases)}")
    if audit["dropped_count"] != 64:
        raise ValueError(f"expected 64 dropped Verilog bindings, got {audit['dropped_count']}")
    if audit["assign_count"] != 0:
        raise ValueError(f"expected 0 assign statements in layout/slice_routed.v, got {audit['assign_count']}")
    if audit["total_aliased_net_loads"] != 512:
        raise ValueError(
            f"expected 512 instance pin loads on des_word[63:0], got {audit['total_aliased_net_loads']}"
        )
    if xcheck["net_split_count"] != 958 or xcheck["net_split_unique_layout_ids"] != [2711]:
        raise ValueError(f"unexpected r21 net.split census: {xcheck}")

    history = [_historical_signature(repo_root, tag) for tag in ("r17", "r18", "r19", "r20", "r21")]

    return {
        "schema_version": 1,
        "kind": "diagnostic-census",
        "script": "evidence/item4-lvs/slice_routed.r22.portalias.py",
        "report_of_record": "evidence/item4-lvs/slice_routed.r21.report.json",
        "item4_digital_status": "unmet (check_failed); diagnostic census only, not signoff evidence",
        "upstream_issue": "2AMLogic/klayout-tools#9892",
        "openroad_version_reproduced": "26Q3-1510-g6cb3f2b704",
        "consumes": [
            "layout/slice_routed.gds",
            "layout/slice_routed.def",
            "layout/slice_routed.v",
            "evidence/item4-lvs/slice_routed.r17.report.json",
            "evidence/item4-lvs/slice_routed.r18.report.json",
            "evidence/item4-lvs/slice_routed.r19.report.json",
            "evidence/item4-lvs/slice_routed.r20.report.json",
            "evidence/item4-lvs/slice_routed.r21.report.json",
        ],
        "input_sha256": {
            "layout/slice_routed.gds": layout_sha,
            "layout/slice_routed.def": def_sha,
            "layout/slice_routed.v": verilog_sha,
            "evidence/item4-lvs/slice_routed.r21.report.json": report_sha,
        },
        "def_pins": {
            "total": len(pins),
            "signal": len(signal_pins),
            "power_ground": len(pins) - len(signal_pins),
            "pin_eq_net": len(pins) - len(aliases),
            "aliased_pin_ne_net": len(aliases),
            "sample_aliases": aliases[:4] + aliases[-2:],
        },
        "verilog_audit": {
            "assign_count": audit["assign_count"],
            "dropped_count": audit["dropped_count"],
            "bound_by_assign_count": audit["bound_by_assign_count"],
            "bound_directly_count": audit["bound_directly_count"],
            "other_count": audit["other_count"],
            "total_aliased_net_loads": audit["total_aliased_net_loads"],
            "statement": (
                "OpenROAD write_verilog omitted all 64 port-to-net bindings recorded in "
                "layout/slice_routed.def (rx_a[0..31] -> des_word[0,2,..,62] and "
                "rx_b[0..31] -> des_word[1,3,..,63]), leaving rx_a/rx_b with 0 connections "
                "and des_word[63:0] undriven across 512 instance pins."
            ),
        },
        "r21_crosscheck": xcheck,
        "historical_signature": history,
        "klt_0100_extract_well_check": {
            "klt_version": "0.10.0",
            "klayout_version": "0.30.12",
            "top_level_nets": 2712,
            "top_level_pins": 269,
            "anonymous_well_island_nets_r18_klt092": 80,
            "anonymous_well_island_nets_klt0100": 0,
            "extracted_netlist_sha256": "79d9aec9702476cd40a4963f2a598b8460d65cf0154edd3130a89ba6617d6441",
            "statement": (
                "klayout-tools#7182 (PR #7213, shipped in klt 0.10.0) resolved the 80 "
                "anonymous well islands in physical extraction; r20 and r21 had identical "
                "6,020-error counts because options.finfet_bulk already joined leaf wells "
                "pre-flatten."
            ),
        },
        "scratch_reference": {
            "generator": "python3 -I evidence/item4-lvs/slice_routed.r22.portalias.py --emit-scratch-reference <out.v>",
            "sha256": scratch_sha,
            "assigns_added": len(aliases),
            "note": (
                "Diagnostic scratch reference only; not committed and not a signoff reference "
                "of record. Reproducing the probes below requires a scratch copy and PDK_ROOT."
            ),
        },
        "scratch_diagnostic_probes": probes,
        "self_checks_passed": 6,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=REPO)
    ap.add_argument("--emit-scratch-reference", type=Path, default=None)
    ap.add_argument("-o", "--output", type=Path, default=None)
    args = ap.parse_args(argv)

    if args.emit_scratch_reference is not None:
        def_text = (args.repo / "layout" / "slice_routed.def").read_text()
        v_text = (args.repo / "layout" / "slice_routed.v").read_text()
        aliases = aliased_def_pins(parse_def_pins(def_text))
        rendered = emit_scratch_reference(v_text, aliases)
        args.emit_scratch_reference.write_text(rendered, encoding="utf-8")
        return 0

    try:
        census = build_census(args.repo)
    except ValueError as exc:
        ap.exit(1, f"{exc}\n")
    rendered = json.dumps(census, indent=1, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
