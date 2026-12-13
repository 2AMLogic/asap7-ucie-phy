#!/usr/bin/env python3
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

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


def raises_value_error(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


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

    census = mod.build_census(REPO)
    ok &= check(
        "committed DEF/Verilog census pins 268 DEF pins (266 signal) and 64 dropped aliases",
        census["def_pins"]["total"] == 268
        and census["def_pins"]["signal"] == 266
        and census["def_pins"]["power_ground"] == 2
        and census["def_pins"]["aliased_pin_ne_net"] == 64
        and census["verilog_audit"]["dropped_count"] == 64
        and census["verilog_audit"]["assign_count"] == 0,
    )
    ok &= check(
        "committed r21 cross-check pins 64 hints.rejected and +64 net surplus",
        census["r21_crosscheck"]["hints_rejected_count"] == 64
        and census["r21_crosscheck"]["hints_rejected_exact_match"]
        and census["r21_crosscheck"]["reference_net_surplus"] == 64
        and census["r21_crosscheck"]["net_split_count"] == 958
        and census["r21_crosscheck"]["net_split_unique_layout_ids"] == [2711],
    )
    scratch_ref = mod.emit_scratch_reference(
        (REPO / "layout" / "slice_routed.v").read_text(),
        mod.aliased_def_pins(mod.parse_def_pins((REPO / "layout" / "slice_routed.def").read_text())),
    )
    scratch_sha = hashlib.sha256(scratch_ref.encode("utf-8")).hexdigest()
    ok &= check(
        "deterministic scratch reference reproduces pinned diagnostic sha256",
        scratch_sha == census["scratch_reference"]["sha256"],
        f"got {scratch_sha}",
    )

    committed_json = HERE / "slice_routed.r22.portalias.json"
    if committed_json.is_file():
        recorded = json.loads(committed_json.read_text())
        ok &= check(
            "committed slice_routed.r22.portalias.json matches fresh build_census()",
            recorded == census,
        )
    else:
        ok &= check("committed slice_routed.r22.portalias.json exists", False)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
