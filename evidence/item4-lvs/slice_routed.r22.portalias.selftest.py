#!/usr/bin/env python3
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROD_PATH = HERE / "slice_routed.r22.portalias.py"


def load_prod():
    if not PROD_PATH.is_file():
        raise FileNotFoundError(f"missing module under test: {PROD_PATH}")
    spec = importlib.util.spec_from_file_location("portalias_r22_under_test", PROD_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(name, cond, detail=""):
    status = "ok" if cond else "FAIL"
    suffix = f"  {detail}" if detail and not cond else ""
    print(f"  {name:<58} {status}{suffix}")
    return bool(cond)


def raises_value_error(fn, message=""):
    try:
        fn()
    except ValueError as exc:
        return message in str(exc)
    return False


def check_history(mod, repo):
    evidence = repo / "evidence" / "item4-lvs"
    census = json.loads((evidence / "slice_routed.r22.portalias.json").read_bytes())
    report_bytes = (evidence / "slice_routed.r21.report.json").read_bytes()
    r21 = json.loads(report_bytes)
    environment = r21["environment"]
    aliases = [
        {"pin": f"rx_{bank}[{bit}]", "net": f"des_word[{2 * bit + offset}]"}
        for bit in range(32) for offset, bank in enumerate(("a", "b"))
    ]
    ok = check(
        "r22 pins the original r21 report, GDS, DEF and Verilog",
        census["input_sha256"] == {
            "layout/slice_routed.gds": environment["layout_sha256"],
            "layout/slice_routed.v": environment["reference_sha256"],
            "layout/slice_routed.def": mod.R22_DEF,
            "evidence/item4-lvs/slice_routed.r21.report.json": hashlib.sha256(report_bytes).hexdigest(),
        } and hashlib.sha256(report_bytes).hexdigest() == mod.R21_REPORT,
    )
    pins = census["def_pins"]
    audit = census["verilog_audit"]
    ok &= check(
        "r22 records 64 dropped bindings over 512 loads on the original netlist",
        pins["total"] == 268 and pins["signal"] == 266
        and pins["aliased_pin_ne_net"] == audit["dropped_count"] == 64
        and audit["assign_count"] == 0 and audit["total_aliased_net_loads"] == 512,
    )
    ok &= check(
        "r21 cross-check reproduces from the 64 historical DEF bindings",
        mod.crosscheck_lvs_report(r21, aliases) == census["r21_crosscheck"],
    )
    history = [mod._historical_signature(repo, f"r{rev}") for rev in range(17, 22)]
    ok &= check(
        "r17-r21 net deltas, splits and reported layout IDs match the record",
        history == census["historical_signature"] and [
            (row["nets"]["reference"] - row["nets"]["layout"],
             row["net_split_count"], row["net_split_unique_layout_ids"])
            for row in history
        ] == [(-122, 1328, [])] * 3 + [(64, 958, []), (64, 958, [2711])],
    )
    layout_sha = environment["layout_sha256"]
    verilog_sha = environment["reference_sha256"]
    scratch_sha = census["scratch_reference"]["sha256"]
    probes = mod.measured_probes(layout_sha, verilog_sha, scratch_sha)
    ok &= check("all seven measured probes match the historical record",
                len(probes) == 7 and probes == census["scratch_diagnostic_probes"])
    return ok


def main() -> int:
    mod = load_prod()
    ok = True

    sample_def = """VERSION 5.8 ;
DESIGN top ;
PINS 5 ;
    - VDD + NET VDD + SPECIAL + DIRECTION INOUT + USE POWER ;
    - in_a[0] + NET bus_w[0] + DIRECTION INPUT + USE SIGNAL ;
    - in_b[0] + NET bus_w[1] + DIRECTION INPUT + USE SIGNAL ;
    - out_q[0] + NET out_q[0] + DIRECTION OUTPUT + USE SIGNAL ;
    - out_r + NET int_r + DIRECTION OUTPUT + USE SIGNAL ;
END PINS
END DESIGN
"""
    pins = mod.parse_def_pins(sample_def)
    ok &= check("parse_def_pins returns all 5 declared pins incl. + SPECIAL", len(pins) == 5)
    aliases = mod.aliased_def_pins(pins)
    ok &= check(
        "aliased_def_pins filters out pin==net entries",
        [(a["pin"], a["net"], a["direction"]) for a in aliases]
        == [
            ("in_a[0]", "bus_w[0]", "INPUT"),
            ("in_b[0]", "bus_w[1]", "INPUT"),
            ("out_r", "int_r", "OUTPUT"),
        ],
    )
    bad_count_def = sample_def.replace("PINS 5 ;", "PINS 6 ;")
    ok &= check(
        "parse_def_pins fails closed on pin count mismatch",
        raises_value_error(lambda: mod.parse_def_pins(bad_count_def)),
    )
    ok &= check(
        "parse_def_pins fails closed when PINS section absent",
        raises_value_error(lambda: mod.parse_def_pins("DESIGN top ;\nEND DESIGN\n")),
    )

    dropped_v = """module top (in_a, in_b, out_q, out_r);
 input [0:0] in_a;
 input [0:0] in_b;
 output [0:0] out_q;
 output out_r;
 wire [1:0] bus_w;
 wire int_r;
 INV u0 (.A(bus_w[0]), .Y(out_q[0]));
 INV u1 (.A(bus_w[1]), .Y(int_r));
endmodule
"""
    audit_drop = mod.audit_verilog_bindings(dropped_v, aliases)
    ok &= check(
        "audit_verilog_bindings detects all 3 dropped aliases",
        len(audit_drop["dropped"]) == 3 and audit_drop["assign_count"] == 0,
    )
    ok &= check(
        "audit_verilog_bindings counts instance loads on aliased nets",
        audit_drop["net_connection_counts"]["bus_w[0]"] == 1
        and audit_drop["net_connection_counts"]["int_r"] == 1,
    )

    repaired_v = mod.emit_scratch_reference(dropped_v, aliases)
    ok &= check(
        "emit_scratch_reference emits INPUT net=pin and OUTPUT pin=net",
        "assign bus_w[0] = in_a[0];" in repaired_v
        and "assign bus_w[1] = in_b[0];" in repaired_v
        and "assign out_r = int_r;" in repaired_v,
    )
    audit_fixed = mod.audit_verilog_bindings(repaired_v, aliases)
    ok &= check(
        "audit_verilog_bindings reports 0 dropped after emit_scratch_reference",
        len(audit_fixed["dropped"]) == 0 and len(audit_fixed["bound_by_assign"]) == 3,
    )
    ok &= check(
        "emit_scratch_reference fails closed on unknown direction",
        raises_value_error(
            lambda: mod.emit_scratch_reference(
                dropped_v, [{"pin": "p", "net": "n", "direction": "INOUT"}]
            )
        ),
    )
    ok &= check(
        "emit_scratch_reference fails closed without endmodule",
        raises_value_error(lambda: mod.emit_scratch_reference("module top; wire a;", aliases)),
    )

    synth_report = {
        "counts": {
            "nets": {"layout": 100, "reference": 103, "matched": 90},
            "devices": {"layout": 50, "reference": 50, "matched": 40},
        },
        "mismatches": [
            {"category": "hints.rejected", "details": {"anchored_top_level_pin": "IN_A[0]"}},
            {"category": "hints.rejected", "details": {"anchored_top_level_pin": "IN_B[0]"}},
            {"category": "hints.rejected", "details": {"anchored_top_level_pin": "OUT_R"}},
            {"category": "net.merged", "net": {"reference": "BUS_W[0]"}},
            {"category": "net.merged", "net": {"reference": "BUS_W[1]"}},
            {"category": "net.merged", "net": {"reference": "INT_R"}},
            {"category": "net.split", "net": {"layout": "\\$0", "layout_id": 7}},
            {"category": "net.split", "net": {"layout": "\\$0", "layout_id": 7}},
            {
                "category": "topology.known_limitation",
                "details": {"cell": "AO21x1_ASAP7_75t_R", "layout_count": 1, "reference_count": 1},
            },
        ],
    }
    xcheck = mod.crosscheck_lvs_report(synth_report, aliases)
    ok &= check(
        "crosscheck_lvs_report matches exact pin/net/merged/split invariants",
        xcheck["hints_rejected_exact_match"]
        and xcheck["reference_net_surplus"] == 3
        and xcheck["all_aliased_nets_in_net_merged"]
        and xcheck["net_split_unique_layout_ids"] == [7],
    )
    bad_report = json.loads(json.dumps(synth_report))
    bad_report["mismatches"].pop(0)
    ok &= check(
        "crosscheck_lvs_report fails closed when hints.rejected set disagrees",
        raises_value_error(lambda: mod.crosscheck_lvs_report(bad_report, aliases)),
    )
    bad_surplus = json.loads(json.dumps(synth_report))
    bad_surplus["counts"]["nets"]["reference"] = 104
    ok &= check(
        "crosscheck_lvs_report fails closed when net surplus != dropped count",
        raises_value_error(lambda: mod.crosscheck_lvs_report(bad_surplus, aliases)),
    )

    # Exercise the item-10 historical checks in a checkout whose live netlist
    # already contains the repair. Only the revisioned evidence is shared.
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / "evidence").symlink_to(REPO / "evidence", target_is_directory=True)
        layout = repo / "layout"
        layout.mkdir()
        verilog = layout / "slice_routed.v"
        verilog.write_text(repaired_v)
        ok &= check_history(mod, repo)

        # Pin the small fixture's original bytes, then change one input at a
        # time. Exercise the generator that would publish the measurements.
        design = layout / "slice_routed.def"
        gds = layout / "slice_routed.gds"
        design.write_text(sample_def)
        gds.write_bytes(b"fixture layout")
        verilog.write_text(dropped_v)
        swapped_def = sample_def.replace("NET bus_w[0]", "NET swap").replace(
            "NET bus_w[1]", "NET bus_w[0]").replace("NET swap", "NET bus_w[1]")
        with patch.multiple(
            mod,
            MEASURED_LAYOUT=hashlib.sha256(gds.read_bytes()).hexdigest(),
            MEASURED_VERILOG=hashlib.sha256(verilog.read_bytes()).hexdigest(),
            MEASURED_SCRATCH=hashlib.sha256(repaired_v.encode()).hexdigest(),
        ):
            for path, changed, expected in [
                (design, swapped_def.encode(), "scratch reference"),
                (gds, b"other layout", "GDS"),
                (verilog, repaired_v.encode(), "unpatched reference"),
            ]:
                original = path.read_bytes()
                path.write_bytes(changed)
                ok &= check(
                    f"census rejects changed {expected} before publishing probes",
                    raises_value_error(lambda: mod.build_census(repo), f"r22 {expected} SHA-256 mismatch"),
                )
                path.write_bytes(original)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
