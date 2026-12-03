#!/usr/bin/env bash
# Gate on `_Generated:` lines inside WORK_PLAN.md's guide:plan-body region.
# The rule follows the installed Guide's renderer, because such a line matters
# only through the Guide's "is the plan current?" comparison (#264, #337):
#   whole-region -- update_work_plan() compares the entire region, so any
#     in-region stamp defeats the byte-for-byte "current" skip (recurring
#     docs-churn defect, #262) and fails.
#   stamp-aware -- update_work_plan() pipes old_body through strip_plan_stamp:
#     its splice step writes exactly one stamp,
#     `_Generated: <UTC instant> (snapshot; compare against live labels)_`, as
#     the region's FIRST line and the strip removes exactly that line, so the
#     canonical stamp passes there and nowhere else. A misplaced, duplicate or
#     malformed stamp is not stripped, so it fails.
# Exit 0: the region conforms. Exit 1: at least one offending `_Generated:`
# line, each reported as `<file>:<line>: <text>`. Exit 2: plan file missing or
# marker pair incomplete. Text outside a complete region is never checked.
#
# Test hooks (used by verification/test-check-work-plan-region.sh):
#   GUIDE_MD  installed Guide role file whose update_work_plan() selects the
#             rule (default: .loom/roles/guide-documents.md, or guide.md on
#             installations predating the split). A missing file, or
#             a renderer the guard cannot recognise, falls back to the
#             stricter whole-region rule.
# Usage: check-work-plan-region.sh [path/to/WORK_PLAN.md]
set -euo pipefail

file="${1:-WORK_PLAN.md}"
start='<!-- guide:plan-body:start -->'
end='<!-- guide:plan-body:end -->'
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
guide="$repo/.loom/roles/guide-documents.md"
[[ -f "$guide" ]] || guide="$repo/.loom/roles/guide.md"
guide="${GUIDE_MD:-$guide}"

[[ -f "$file" ]] || { echo "ERROR: $file not found" >&2; exit 2; }

# The renderer is stamp-aware only when update_work_plan()'s own old_body
# assignment ends in a strip_plan_stamp pipeline stage. A mention in a comment,
# or a helper definition nothing calls, does not establish that the renderer
# uses it.
stamp_aware=0
if [[ ! -f "$guide" ]]; then
  echo "WARNING: installed Guide not found at $guide; applying the whole-region rule" >&2
elif awk '
  /^update_work_plan\(\) \{/ { in_fn = 1 }
  in_fn && /^\}/ { exit }
  in_fn && /^[[:space:]]*#/ { next }
  in_fn && sub(/^[[:space:]]*old_body="\$\(/, "") { reading = 1 }
  reading {
    closed = sub(/\)"([[:space:]]+#.*)?[[:space:]]*$/, "")
    # Mask quoted arguments and escapes before inspecting shell operators.
    gsub(/\\.|"([^"\\]|\\.)*"|\047[^\047]*\047/, "arg")
    sub(/(^|[[:space:]])#.*/, "")
    sub(/\\$/, "")
    # The Guides use a simple pipeline. Stop at any other closing parenthesis
    # so an unfamiliar assignment cannot absorb a later command.
    if (index($0, ")")) exit
    pipeline = pipeline " " $0
    if (closed) {
      found = (pipeline ~ /(^|[^|])\|[[:space:]]*strip_plan_stamp[[:space:]]*$/)
      exit
    }
  }
  END { exit found ? 0 : 1 }
' "$guide"; then
  stamp_aware=1
fi

if [[ "$stamp_aware" == 1 ]]; then
  echo "rule: stamp-aware (installed Guide strips a first-line stamp before comparing: $guide)"
else
  echo "rule: whole-region (installed Guide compares the entire region: $guide)"
fi

rc=0
# Pass the diagnostic path literally; awk -v interprets backslash escapes.
export PLAN_PATH="$file"
out="$(awk -v s="$start" -v e="$end" -v aware="$stamp_aware" '
  BEGIN { f = ENVIRON["PLAN_PATH"] }
  function valid_stamp(    date, year, month, day, leap) {
    if ($0 !~ /^_Generated: [0-9][0-9][0-9][0-9]-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z \(snapshot; compare against live labels\)_$/) return 0
    split($2, date, /[-T]/)
    year = date[1] + 0
    month = date[2] + 0
    day = date[3] + 0
    if (month == 2) {
      leap = (year % 4 == 0 && (year % 100 != 0 || year % 400 == 0))
      return day <= 28 + leap
    }
    if (month == 4 || month == 6 || month == 9 || month == 11) return day <= 30
    return 1
  }
  # Keep the raw line: the Guide strip expression ends at a final underscore,
  # so a stamp line ending in CR is kept by the Guide and must not be eligible.
  { raw = $0; sub(/\r$/, "") }
  # The Guide strips a stamp only from the first line of the whole extracted
  # body, so only the first start marker anchors an eligible stamp; a repeated
  # start marker (inside or after a region) makes later lines ineligible.
  $0 == s { if (seen_s) { later = 1 } else { rln = 0 } seen_s = 1; inr = 1; next }
  $0 == e { seen_e = 1; inr = 0; next }
  inr {
    rln++
    if ($0 !~ /^_Generated:/) next
    stamps++
    if (!aware || stamps > 1 || later || rln != 1 || raw != $0 || !valid_stamp()) {
      printf "%s:%d: %s\n", f, NR, $0; bad = 1
    } else stamp_nr = NR
  }
  END {
    if (!seen_s || !seen_e || inr) exit 2
    if (bad) exit 1
    if (aware && stamps) printf "OK: _Generated: stamp at %s:%d is the canonical first-line stamp the installed Guide writes\n", f, stamp_nr
    else printf "OK: no _Generated: line inside guide:plan-body region of %s\n", f
  }' < "$file")" || rc=$?

if [[ "$rc" == 2 ]]; then
  echo "ERROR: $file lacks a complete $start ... $end marker pair" >&2
  exit 2
fi
if [[ "$rc" == 0 ]]; then
  echo "$out"
  exit 0
fi
if [[ "$stamp_aware" == 1 ]]; then
  echo "ERROR: _Generated: stamp misplaced, duplicated, or malformed inside guide:plan-body region of $file:" >&2
  echo "$out" >&2
  echo "the installed Guide strips only one canonical first-line stamp, \`_Generated: <UTC instant> (snapshot; compare against live labels)_\`; fix or remove the line (see #337)." >&2
else
  echo "ERROR: _Generated: line inside guide:plan-body region of $file:" >&2
  echo "$out" >&2
  echo "render_plan_body never emits it; remove the line (see #262)." >&2
fi
exit 1
