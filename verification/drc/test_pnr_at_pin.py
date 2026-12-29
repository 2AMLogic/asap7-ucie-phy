#!/usr/bin/env python3
"""Self-test of verification/drc/pnr_at_pin.py's V1 landing tech-LEF edits (stdlib only; run as
`python3 -I verification/drc/test_pnr_at_pin.py`).

Covers the two scratch-copy edits of issue #444 -- the VIA12 M1 landing pad widened east and
west, and LAYER M1's two SPACING values replaced -- against a minimal LEF fixture: the edited
text, that nothing else in the file moves, that an edit whose text is not found exactly once is
refused, the request-copy helper --drop-post-route-extraction, and --route-pin-access (#455)."""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pnr_at_pin", HERE / "pnr_at_pin.py")
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)

FIXTURE = """VERSION 5.8 ;
DIVIDERCHAR "/" ;
BUSBITCHARS "[]" ;
UNITS
 DATABASE MICRONS 2000 ;
END UNITS
LAYER M1
  TYPE ROUTING ;
  DIRECTION VERTICAL ;
 PITCH 0.036 ;
 WIDTH 0.018 ;
 SPACING 0.018 ;
 AREA 0.000666 ; # Min Area
 SPACING 0.018 RANGE 0.036 1.0 ; # redundant
END M1
LAYER M2
  TYPE ROUTING ;
  DIRECTION HORIZONTAL ;
 WIDTH 0.018 ;
 SPACING 0.018 ;
END M2
LAYER V1
  TYPE CUT ;
 SPACING 0.018 ;
END V1
VIA VIA23 Default
  LAYER M2 ;
 RECT -0.014 -0.009 0.014 0.009 ;
  LAYER M3 ;
 RECT -0.009 -0.013 0.009 0.013 ;
  LAYER V2 ;
 RECT -0.009 -0.009 0.009 0.009 ;
END VIA23
VIA VIA12 Default
  LAYER M1 ;
 RECT -0.009 -0.011 0.009 0.011 ;
  LAYER M2 ;
 RECT -0.014 -0.009 0.014 0.009 ;
  LAYER V1 ;
 RECT -0.009 -0.009 0.009 0.009 ;
END VIA12
END LIBRARY
"""
PAD = " RECT -0.009 -0.011 0.009 0.011 ;\n"
fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def expect_refused(name, lef, pad, spacing):
    try:
        harness.v1_landing_tech_lef(lef, pad, spacing)
    except ValueError:
        return
    fails.append(f"{name}: expected a ValueError")


edit = harness.v1_landing_tech_lef

# No option: the archive text passes through untouched and nothing is reported.
expect("unchanged text", edit(FIXTURE)[0], FIXTURE)
expect("unchanged edits", edit(FIXTURE)[1], [])

# The pad edit moves only VIA12's M1 rect.
text, edits = edit(FIXTURE, (0.005, 0.0), None)
expect("pad edits", edits, ["VIA12 LAYER M1 RECT -0.014 -0.011 0.014 0.011"])
expect("pad applied once", text.count(" RECT -0.014 -0.011 0.014 0.011 ;\n"), 1)
expect("old pad gone", text.count(PAD), 0)
expect("everything else kept", text.replace(" RECT -0.014 -0.011 0.014 0.011 ;\n", PAD), FIXTURE)
expect("V1 rect kept", " RECT -0.009 -0.009 0.009 0.009 ;\n" in text, True)
expect("M2 rect kept", " RECT -0.014 -0.009 0.014 0.009 ;\n" in text, True)
expect("VIA23 untouched", text.count(" RECT -0.014 -0.009 0.014 0.009 ;\n"), 2)

# The spacing edit replaces both SPACING lines of LAYER M1 and no other layer's.
text, edits = edit(FIXTURE, None, 0.031)
expect("spacing edits", edits, ["LAYER M1 SPACING 0.031 and SPACING 0.031 RANGE 0.036 1.0"])
expect("plain spacing applied", text.count(" SPACING 0.031 ;\n"), 1)
expect("range spacing applied", text.count(" SPACING 0.031 RANGE 0.036 1.0 ;"), 1)
expect("M2 spacing kept", text.count(" SPACING 0.018 ;\n"), 2)
expect("range line comment kept", " SPACING 0.031 RANGE 0.036 1.0 ; # redundant\n" in text, True)
expect("pad kept", text.count(PAD), 1)

# Both edits together, and the number formatting of the new rect.
text, edits = edit(FIXTURE, (0.005, 0.0), 0.031)
expect("both edits", len(edits), 2)
expect("both applied", " RECT -0.014 -0.011 0.014 0.011 ;\n" in text
       and " SPACING 0.031 ;\n" in text, True)
expect("2 nm east/west pad", edit(FIXTURE, (0.002, 0.0), None)[1], ["VIA12 LAYER M1 RECT -0.011 -0.011 0.011 0.011"])
text, edits = edit(FIXTURE, (0.0, 0.003), None)
expect("3 nm north/south pad", edits, ["VIA12 LAYER M1 RECT -0.009 -0.014 0.009 0.014"])
expect("north/south pad applied", text.count(" RECT -0.009 -0.014 0.009 0.014 ;\n"), 1)
expect("north/south pad changes nothing else", text.replace(" RECT -0.009 -0.014 0.009 0.014 ;\n", PAD), FIXTURE)
expect("no trailing zeros", edit(FIXTURE, None, 0.03)[1],
       ["LAYER M1 SPACING 0.03 and SPACING 0.03 RANGE 0.036 1.0"])
expect("integer microns", edit(FIXTURE, None, 1.0)[1],
       ["LAYER M1 SPACING 1 and SPACING 1 RANGE 0.036 1.0"])

# An edit that does not find its text exactly once is refused, never a silent no-op.
expect_refused("pad edit twice", edit(FIXTURE, (0.005, 0.0), None)[0], (0.005, 0.0), None)
expect_refused("no VIA12", FIXTURE.replace("VIA VIA12 Default", "VIA VIA12x Default"), (0.005, 0.0), None)
expect_refused("pad already wide", FIXTURE.replace(PAD, " RECT -0.014 -0.011 0.014 0.011 ;\n"),
               (0.005, 0.0), None)
expect_refused("range line missing", FIXTURE.replace(" SPACING 0.018 RANGE 0.036 1.0 ; # redundant\n", ""),
               None, 0.031)
expect_refused("no M1 block", FIXTURE.replace("LAYER M1\n", "LAYER Mx\n"), None, 0.031)

# The request-copy helper drops exactly the three post-route extraction options.
request = {"seed": 1, "post_route_spef": True, "post_route_sdf": True, "post_route_sdf_time_unit": "1ns"}
expect("drop post-route extraction", harness.request_without_post_route_extraction(request), {"seed": 1})
try:
    harness.request_without_post_route_extraction({"seed": 1})
    fails.append("missing post-route option: expected a ValueError")
except ValueError:
    pass

# --route-pin-access (issue #455): omitted leaves the request unchanged; given, it adds only
# that field; an unknown key or a non-object is refused.
base = {"seed": 1}
expect("omitted option parses to None", harness.parse_route_pin_access(None), None)
expect("omitted option leaves request", harness.request_with_route_pin_access(base, None), {"seed": 1})
field = harness.parse_route_pin_access('{"via_access_layer": "M1", "min_access_points": 1}')
expect("field added", harness.request_with_route_pin_access(base, field),
       {"seed": 1, "route_pin_access": {"via_access_layer": "M1", "min_access_points": 1}})
expect("request not mutated", base, {"seed": 1})
for bad in ('{"via_acess_layer": "M1"}', '{"via_access_layer": "M1", "extra": 1}', "{}", "[]", "M1"):
    try:
        harness.parse_route_pin_access(bad)
        fails.append(f"route_pin_access {bad!r}: expected a ValueError")
    except ValueError:
        pass
try:
    harness.request_with_route_pin_access({"route_pin_access": {}}, field)
    fails.append("existing route_pin_access: expected a ValueError")
except ValueError:
    pass
# The command itself refuses an unknown key before it stages or writes anything.
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "out"
    cp = subprocess.run([sys.executable, "-I", str(HERE / "pnr_at_pin.py"), "--out", str(out),
                         "--route-pin-access", '{"nope": 1}'], capture_output=True, text=True)
    expect("unknown key exit", cp.returncode, 2)
    expect("unknown key named", "nope" in cp.stderr, True)
    expect("nothing written", out.exists(), False)

# Tie-cell remedies (issue #476): the pin edit moves only the named arms to OBS.
tie_lef = f"""MACRO {harness.TIEHI}
  PIN H
    PORT
      LAYER M1 ;
        RECT 0.094 0.225 0.144 0.243 ;
        RECT 0.126 0.07 0.144 0.243 ;
        RECT 0.067 0.07 0.144 0.088 ;
    END
  END H
  OBS
    LAYER M1 ;
      RECT 0.018 0.155 0.095 0.173 ;
  END
END {harness.TIEHI}
"""
bottom = harness.restrict_tie_hi_pin(tie_lef, "no-bottom-arm")
expect("bottom arm leaves the port", "0.067 0.07 0.144 0.088" in bottom, False)
expect("bottom arm obstructs", "RECT 0.067 0.07 0.126 0.088" in bottom.split("OBS")[1], True)
expect("top arm stays a pin", "0.094 0.225 0.144 0.243" in bottom.split("OBS")[0], True)
bar = harness.restrict_tie_hi_pin(tie_lef, "bar-only").split("OBS")
expect("bar-only keeps one pin rect", bar[0].count("RECT"), 1)
expect("bar-only obstructs both arms", bar[1].count("RECT"), 3)
for bad in ("", tie_lef.replace("0.067 0.07", "0.068 0.07")):
    try:
        harness.restrict_tie_hi_pin(bad, "no-bottom-arm")
        fails.append("unexpected tie LEF: expected a ValueError")
    except ValueError:
        pass

tied = f"module m(o);\n  output o;\n  {harness.TIEHI} _1_ (\n    .H(o)\n  );\nendmodule\n"
replaced, count = harness.tie_hi_via_tielo(tied)
expect("tie replaced", count, 1)
expect("no TIEHI left", harness.TIEHI in replaced, False)
expect("inverter keeps name and net", "INVx1_ASAP7_75t_R _1_ (.A(_1__tielo_n), .Y(o));" in replaced, True)
for bad in ("module m;\nendmodule\n", tied.replace(".H(o)", ".H({o})").replace("({o})", "(o[f(0)])")):
    try:
        harness.tie_hi_via_tielo(bad)
        fails.append("unreplaced tie: expected a ValueError")
    except ValueError:
        pass

print("test_pnr_at_pin: %s" % ("FAIL" if fails else "PASS"))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
