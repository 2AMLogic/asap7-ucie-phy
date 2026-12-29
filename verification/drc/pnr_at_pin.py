#!/usr/bin/env python3
"""Run layout/pnr/regen.py's staging at another klt pin in scratch and keep every output.

regen.py overwrites the committed stream and deletes its scratch directory, so it cannot
measure a candidate pin. This reuses its staging functions unchanged -- the pinned
lambdapdk archive check, the dont_use Liberty, the patched LEF and layer map, the
tie-cell and feedthrough netlist preparation under the Yosys equivalence proof -- in the
order regen.main() runs them, and leaves the request, the klt report and the routed GDS,
DEF and netlist in a directory the caller keeps. Nothing in the repository is written.

    pnr_at_pin.py --out DIR [--pdk-archive ARCHIVE] [--drop-post-route-extraction]
                  [--route-pin-access JSON]

$KLT names the klt command (default `klt`), split the way regen.py splits it, so a
throwaway pin works: KLT='uvx --from klayout-tools==0.10.9 klt'. On success the report
paths are redacted as regen.py redacts them and the output hashes are printed as JSON.

--drop-post-route-extraction removes post_route_spef, post_route_sdf and
post_route_sdf_time_unit from the request copy. klt 0.10.9 hands the post_route_spef
pass's standard-cell abstraction to `klt extract --abstract-cells`, which refuses it on
the ASAP7 FinFET deck, so the committed request fails there. That pass runs after the
DEF->GDS merge and only reads the merged GDS, so the routed DEF, the merged GDS and the
merge's repair counters do not depend on it. Every other request field is untouched.

--v1-pad-enclosure-um and --m1-spacing-um edit the staged scratch copy of the archive's
asap7_tech.lef (issue #444). The first widens the VIA12 M1 landing pad east and west: the
LEF draws it flush with the 18 x 18 nm cut there (2 nm north and south), so a landing on
an off-track pin bar needs the merge's pad extension to meet the deck's V1.M1.EN.1. The
second replaces LAYER M1's two SPACING values, the only clearance the router's pin access
and route checks apply to that pad. The DEF->GDS merge draws VIA_VIA12 from the same
file, so both edits reach the merged GDS. Nothing else in the LEF changes, and the edits
and the staged file's hash are printed with the output hashes.

--route-pin-access '{"via_access_layer": "M1"}' adds that object to the request copy as
route_pin_access (klt 2AMLogic/klayout-tools#10349; a klt without the field ignores or
refuses it, so name one that has it in $KLT). Only the five field names that klt
documents are accepted; values are left to klt to validate. The object is printed with
the output hashes (null when the option is omitted, and the request is then unchanged).
It is also printed on stderr when klt fails.

--tie-hi-pin and --tie-hi-via-tielo are the two tie-cell remedies of issue #476; both
change scratch copies only. --tie-hi-pin edits TIEHIx1's abstract in the staged cell LEF:
no-bottom-arm moves the output pin's bottom arm to the obstruction section, bar-only moves
both arms, so the router can no longer land on them. The GDS cell is not touched.
--tie-hi-via-tielo replaces every TIEHIx1 in the prepared netlist by a TIELOx1 driving an
INVx1. The rewrite is textual and follows regen.py's Yosys equivalence proof, which reads the
library as blackboxes and so cannot cover it; it rests on the three cells' Liberty functions.

Exit 0 on a completed run, 3 if the netlist drifted since the committed stream was
routed (regen.py --check-input), 4 if klt failed, 2 on bad input.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
POST_ROUTE_EXTRACTION = ("post_route_spef", "post_route_sdf", "post_route_sdf_time_unit")
ROUTE_PIN_ACCESS_KEYS = ("via_access_layer", "via_in_pin_bottom_layer", "via_in_pin_top_layer",
                         "min_access_points", "no_pin_access")
VIA12_BLOCK = re.compile(r"^VIA VIA12 Default\n.*?^END VIA12\n", re.M | re.S)
M1_BLOCK = re.compile(r"^LAYER M1\n.*?^END M1\n", re.M | re.S)


TIEHI = "TIEHIx1_ASAP7_75t_R"
TIEHI_MACRO = re.compile(rf"^MACRO {TIEHI}\n.*?^END {TIEHI}\n", re.M | re.S)
# pin rect -> the obstruction rect that replaces it (stopping at the vertical bar, x = 0.126)
TIEHI_ARMS = {
    "bottom": ("        RECT 0.067 0.07 0.144 0.088 ;\n", "      RECT 0.067 0.07 0.126 0.088 ;\n"),
    "top": ("        RECT 0.094 0.225 0.144 0.243 ;\n", "      RECT 0.094 0.225 0.126 0.243 ;\n"),
}
TIE_HI_PIN_MODES = {"no-bottom-arm": ("bottom",), "bar-only": ("bottom", "top")}
TIEHI_INSTANCE = re.compile(
    rf"^([ \t]*){TIEHI}[ \t]+([A-Za-z_]\w*)\s*\(\s*\.H\(\s*([^()]+?)\s*\)\s*\)\s*;\n", re.M)


def restrict_tie_hi_pin(lef, mode):
    """The cell LEF with arms of TIEHIx1's output pin turned into obstructions (scratch copy only)."""
    block = TIEHI_MACRO.findall(lef)
    if len(block) != 1:
        raise ValueError(f"cell LEF does not carry exactly one MACRO {TIEHI}")
    new = block[0]
    for arm in TIE_HI_PIN_MODES[mode]:
        pin, obs = TIEHI_ARMS[arm]
        if new.count(pin) != 1 or new.count("  OBS\n    LAYER M1 ;\n") != 1:
            raise ValueError(f"MACRO {TIEHI}: the {arm} arm or the M1 OBS header is not as expected")
        new = new.replace(pin, "").replace("  OBS\n    LAYER M1 ;\n", "  OBS\n    LAYER M1 ;\n" + obs)
    return lef.replace(block[0], new)


def tie_hi_via_tielo(netlist):
    """Every TIEHIx1 instance as TIELOx1 + INVx1; returns the netlist and the number replaced."""
    def repl(m):
        indent, name, net = m.groups()
        wire = f"{name}_tielo_n"
        return (f"{indent}wire {wire};\n"
                f"{indent}TIELOx1_ASAP7_75t_R {name}_tielo (.L({wire}));\n"
                f"{indent}INVx1_ASAP7_75t_R {name} (.A({wire}), .Y({net}));\n")

    out, count = TIEHI_INSTANCE.subn(repl, netlist)
    if not count or re.search(rf"^[ \t]*{TIEHI}\b", out, re.M):
        raise ValueError(f"netlist has no {TIEHI}, or one in a form that was not replaced")
    return out, count


def _um(value_um):
    return f"{value_um:.4f}".rstrip("0").rstrip(".")


def v1_landing_tech_lef(lef, pad_enclosure_um=None, m1_spacing_um=None):
    """The archive's asap7_tech.lef with the two V1 landing edits applied (scratch copy only).

    pad_enclosure_um is (east_west, north_south): how far to widen VIA12's M1 landing pad on
    each axis. The LEF draws it flush with the 18 x 18 nm cut east and west and 2 nm north and
    south; the deck's V1.M1.EN.1 wants one complete side at 5 nm and its opposite at 2 nm.
    Returns the edited text and a list naming each edit; an edit whose text is not found
    exactly once is an error, never a silent no-op.
    """
    edits = []
    if pad_enclosure_um is not None:
        block = VIA12_BLOCK.findall(lef)
        pad = " RECT -0.009 -0.011 0.009 0.011 ;\n"
        if len(block) != 1 or block[0].count(pad) != 1:
            raise ValueError("asap7_tech.lef: VIA12's M1 pad is not the single flush 18 x 22 nm rect")
        half_x, half_y = 0.009 + pad_enclosure_um[0], 0.011 + pad_enclosure_um[1]
        new = f" RECT -{_um(half_x)} -{_um(half_y)} {_um(half_x)} {_um(half_y)} ;\n"
        lef = lef.replace(block[0], block[0].replace(pad, new))
        edits.append(f"VIA12 LAYER M1 RECT -{_um(half_x)} -{_um(half_y)} {_um(half_x)} {_um(half_y)}")
    if m1_spacing_um is not None:
        block = M1_BLOCK.findall(lef)
        old = (" SPACING 0.018 ;\n", " SPACING 0.018 RANGE 0.036 1.0 ;")
        if len(block) != 1 or any(block[0].count(line) != 1 for line in old):
            raise ValueError("asap7_tech.lef: LAYER M1 does not carry the two 0.018 SPACING lines")
        spacing = _um(m1_spacing_um)
        new = block[0].replace(old[0], f" SPACING {spacing} ;\n").replace(
            old[1], f" SPACING {spacing} RANGE 0.036 1.0 ;")
        lef = lef.replace(block[0], new)
        edits.append(f"LAYER M1 SPACING {spacing} and SPACING {spacing} RANGE 0.036 1.0")
    return lef, edits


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


def parse_route_pin_access(text):
    """The --route-pin-access JSON object, or None when the option is omitted.

    Refuses anything but a non-empty object of the documented keys, so a misspelt key
    cannot silently measure the control run again."""
    if text is None:
        return None
    value = json.loads(text)
    if not isinstance(value, dict) or not value:
        raise ValueError("--route-pin-access must be a non-empty JSON object")
    unknown = sorted(set(value) - set(ROUTE_PIN_ACCESS_KEYS))
    if unknown:
        raise ValueError(f"--route-pin-access has unknown key(s): {', '.join(unknown)}")
    return value


def request_with_route_pin_access(request, route_pin_access):
    """The request plus route_pin_access; unchanged when it is None, and never overwritten."""
    if route_pin_access is None:
        return request
    if "route_pin_access" in request:
        raise ValueError("request already declares route_pin_access")
    return {**request, "route_pin_access": route_pin_access}


def sha256(path):
    return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run(out, pdk_archive, drop_post_route_extraction, pad_enclosure_um=None, m1_spacing_um=None,
        route_pin_access=None, tie_hi_pin=None, tie_hi_tielo=False):
    route_pin_access = parse_route_pin_access(route_pin_access)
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
    tech_lef = root / "lef" / "asap7_tech.lef"
    tech_lef_edits = []
    if pad_enclosure_um is not None or m1_spacing_um is not None:
        text, tech_lef_edits = v1_landing_tech_lef(
            tech_lef.read_text(), pad_enclosure_um, m1_spacing_um)
        tech_lef.write_text(text)
    cell_lef = root / "lef" / "asap7sc7p5t_28_R.lef"
    if tie_hi_pin is not None:
        cell_lef.write_text(restrict_tie_hi_pin(cell_lef.read_text(), tie_hi_pin))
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
    req = request_with_route_pin_access(req, route_pin_access)
    raw_netlist = (regen.HERE / committed["netlist"]).read_text()
    tied_netlist = regen.tie_constants(raw_netlist)
    prepared_netlist = regen.inline_feedthroughs(tied_netlist)
    # Yosys reads the Liberty path in a script from run_dir. Omit the caller's path.
    proof = regen.prove_feedthrough_equivalence(
        run_dir, os.path.relpath(liberty, run_dir),
        req["hdl_toplevel"], tied_netlist, prepared_netlist)
    # After the proof: it reads the library as blackboxes, so it cannot see that a TIELOx1
    # driving an INVx1 is the constant a TIEHIx1 drives.
    tie_hi_replaced = 0
    if tie_hi_tielo:
        prepared_netlist, tie_hi_replaced = tie_hi_via_tielo(prepared_netlist)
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
        sys.stderr.write(f"route_pin_access: {json.dumps(route_pin_access)}\n")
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
        "route_pin_access": route_pin_access,
        "tie_hi_pin": tie_hi_pin,
        "tie_hi_replaced_by_tielo_inv": tie_hi_replaced,
        "cell_lef": sha256(cell_lef),
        "klt_version": provenance["klt_version"],
        "klt_git_commit": provenance["klt_git_commit"],
        "engine_version": report["engine_version"],
        "klayout_version": provenance["klayout_version"],
        "stage_reached": report["stage_reached"],
        "status": report["status"],
        "outputs": outputs,
        "tech_lef": sha256(tech_lef),
        "tech_lef_edits": tech_lef_edits,
    }, indent=2, sort_keys=True))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pdk-archive")
    ap.add_argument("--drop-post-route-extraction", action="store_true")
    ap.add_argument("--v1-pad-enclosure-um", type=float, nargs=2, metavar=("EAST_WEST", "NORTH_SOUTH"),
                    help="widen VIA12's M1 landing pad by these many microns on each axis")
    ap.add_argument("--m1-spacing-um", type=float,
                    help="replace LAYER M1's two SPACING values by this many microns")
    ap.add_argument("--route-pin-access", metavar="JSON",
                    help="add this object to the request copy as route_pin_access")
    ap.add_argument("--tie-hi-pin", choices=sorted(TIE_HI_PIN_MODES),
                    help="turn arms of TIEHIx1's output pin into LEF obstructions")
    ap.add_argument("--tie-hi-via-tielo", action="store_true",
                    help="replace every TIEHIx1 by TIELOx1 + INVx1")
    args = ap.parse_args()
    try:
        return run(pathlib.Path(args.out), args.pdk_archive, args.drop_post_route_extraction,
                   args.v1_pad_enclosure_um, args.m1_spacing_um, args.route_pin_access,
                   args.tie_hi_pin, args.tie_hi_via_tielo)
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.stderr.write(f"pnr_at_pin: {e!r}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
