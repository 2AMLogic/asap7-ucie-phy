#!/usr/bin/env bash
# Hermetic selftest for verification/check-work-plan-region.sh: temporary plan
# files and Guide fixtures, no network, no git history. The guard's timestamp
# rule follows the installed Guide's renderer (#264, #337), so both are covered:
#   whole-region -- main at c899452 compares the entire guide:plan-body region,
#     so any in-region `_Generated:` line fails.
#   stamp-aware -- Loom v0.20.51 (resync PR #334 head fa373db) writes one stamp
#     as the region's first line and strips it before comparing, so exactly
#     that stamp passes.
# Covers the rule table from #337 through the script entry point, rule
# selection (a comment mention or an uncalled helper does not count), the
# marker exit-2 contract, and each Guide's own update_work_plan() over two
# renders with deterministic output.
# shellcheck disable=SC2317  # the stand-ins below are called by the eval'd Guide text
set -u
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
gate="$script_dir/check-work-plan-region.sh"
repo="$(cd "$script_dir/.." && pwd)"
pass=0; fail=0
tmp="$(mktemp -d)" || { echo "ERROR: mktemp -d failed" >&2; exit 1; }; trap 'rm -rf "$tmp"' EXIT

ok() { pass=$((pass + 1)); echo "ok   $1"; }
ko() { fail=$((fail + 1)); echo "FAIL $1${2:+ -- $2}"; }
assert_eq() { # desc actual expected
  if [[ "$2" == "$3" ]]; then ok "$1"; else ko "$1" "got '$2', want '$3'"; fi
}
assert_same() { # desc file_a file_b -- byte for byte
  if cmp -s "$2" "$3"; then ok "$1"; else ko "$1" "$(diff "$3" "$2")"; fi
}

# --- Guide fixtures: update_work_plan() verbatim from each renderer, plus the
# stamp helpers the newer one calls. The stamp-aware copy keeps the comment
# lines that mention strip_plan_stamp: the guard must key on the pipeline.
guide_whole="$tmp/guide-whole-region.md"
cat > "$guide_whole" <<'GUIDE_WHOLE_REGION_EOF'
update_work_plan() {
  # Change detection: compare the freshly-rendered body against the body already
  # committed between the markers. No gitignored side-car (which resets to "" on
  # every fresh checkout) — the committed file IS the state.
  #
  # #5413 BUG, DO NOT REINTRODUCE: this used to hash the bare concatenation
  # `${urgent}${ready}${proposed}${epics}` and compare it to a hash of
  # `sed -n '/start/,/end/p' WORK_PLAN.md` — bullet lines with no headings vs. a
  # file region *with* marker lines, headings and blurbs. Those two strings are
  # different by construction, so the hashes could never be equal, the "skip"
  # branch was dead code, and every tick unconditionally rewrote the file.
  # Comparing the SAME rendered text on both sides is what makes the skip real;
  # a hash buys nothing here, so compare the strings directly.
  local new_body old_body
  new_body="$(render_plan_body)"
  # `sed '1d;$d'` drops the two marker lines, leaving only the generated region.
  old_body="$(sed -n '/<!-- guide:plan-body:start -->/,/<!-- guide:plan-body:end -->/p' \
    "$DOCS_WT/WORK_PLAN.md" 2>/dev/null | sed '1d;$d')"

  if [ "$new_body" = "$old_body" ]; then
    echo "WORK_PLAN.md is current (no label changes detected)."
    return 1
  fi

  # #5890 HYSTERESIS, DO NOT REMOVE: a rendered diff alone used to be
  # sufficient to justify a rewrite — see "WORK_PLAN debounce" above this
  # function for the incident this reproduced (9 docs PRs merged in ~8h,
  # driven by #5607/#5629 label bounces, with no substantive work in
  # between). Require the debounce window to have elapsed since WORK_PLAN.md
  # was last actually WRITTEN by a merged docs-maintenance PR (#5929 — NOT
  # since any docs-maintenance PR merged regardless of content; see
  # `last_work_plan_write_epoch()`'s #5929 note above for why that distinction
  # matters) before treating this tick's diff as write-worthy.
  # `LOOM_WORK_PLAN_DEBOUNCE_NOW` is a test seam only (mirrors
  # the other `*_NOW` clock seams) — never set it in
  # normal operation.
  #
  # #6327: the debounce window is also overridable via
  # `guide.docsMaintenance.workPlanDebounceSecs` in `.loom/config.json` —
  # same config-read pattern and env > config > default precedence as
  # `update_work_log()`'s `workLogDebounceSecs` above (see its #6327 note).
  local debounce_secs last_merged_epoch now_epoch elapsed
  debounce_secs="${LOOM_WORK_PLAN_DEBOUNCE_SECS:-$(jq -r '.guide.docsMaintenance.workPlanDebounceSecs // 3600' .loom/config.json 2>/dev/null)}"
  [ -n "$debounce_secs" ] || debounce_secs=3600
  last_merged_epoch="$(last_work_plan_write_epoch)"
  now_epoch="${LOOM_WORK_PLAN_DEBOUNCE_NOW:-$(date -u +%s)}"
  elapsed=$(( now_epoch - last_merged_epoch ))

  if [ "$last_merged_epoch" -gt 0 ] && [ "$elapsed" -lt "$debounce_secs" ]; then
    echo "WORK_PLAN.md differs, but only ${elapsed}s since WORK_PLAN.md was last written by a merged docs-maintenance PR (< ${debounce_secs}s debounce) — suppressing this tick's rewrite."
    return 1
  fi

  # Replace ONLY the text between the markers in "$DOCS_WT/WORK_PLAN.md" with
  # $new_body (keep both marker lines, and everything outside them, untouched).
  # Both sides above are `$(...)`-captured, so trailing newlines are stripped on
  # both — only the internal structure has to match.

  return 0
}
GUIDE_WHOLE_REGION_EOF

guide_stamp="$tmp/guide-stamp-aware.md"
cat > "$guide_stamp" <<'GUIDE_STAMP_AWARE_EOF'
plan_stamp_line() {
  printf '_Generated: %s (snapshot; compare against live labels)_' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}

strip_plan_stamp() {
  sed -e '1{/^_Generated: .* (snapshot; compare against live labels)_$/d;}'
}

splice_plan_body() {
  printf '%s\n' "$1" | loom-daemon guide work-plan-splice --docs-worktree "$DOCS_WT"
}

update_work_plan() {
  # #14116: a repo that opted out of WORK_PLAN.md via
  # `guide.docsMaintenance.skipDocs` gets no create and no update (first
  # creation included), so return before rendering anything.
  if docs_maintenance_skipped WORK_PLAN.md; then
    # #14259: even this early return must not leave a previous tick's receipt
    # file behind to be read as this tick's outcome.
    loom-daemon guide work-plan-receipt reset --docs-worktree "$DOCS_WT" 2>/dev/null || true
    echo "WORK_PLAN.md is listed in guide.docsMaintenance.skipDocs — skipping (no create, no update)."
    return 1
  fi

  # #14259: drop any receipt left by a previous tick before this tick's gates
  # run, so every path below either records a fresh receipt or leaves none.
  # (#15219: the reset lives in the verb — an inline `rm` on the
  # variable-built `$DOCS_WT` path is denied by the default guard.)
  loom-daemon guide work-plan-receipt reset --docs-worktree "$DOCS_WT" 2>/dev/null || true

  # Change detection: compare the freshly-rendered body against the body already
  # committed between the markers. No gitignored side-car (which resets to "" on
  # every fresh checkout) — the committed file IS the state.
  #
  # #5413 BUG, DO NOT REINTRODUCE: this used to hash the bare concatenation
  # `${urgent}${ready}${proposed}${epics}` and compare it to a hash of
  # `sed -n '/start/,/end/p' WORK_PLAN.md` — bullet lines with no headings vs. a
  # file region *with* marker lines, headings and blurbs. Those two strings are
  # different by construction, so the hashes could never be equal, the "skip"
  # branch was dead code, and every tick unconditionally rewrote the file.
  # Comparing the SAME rendered text on both sides is what makes the skip real;
  # a hash buys nothing here, so compare the strings directly.
  local new_body old_body stamp
  new_body="$(render_plan_body)"
  # #14204 RECEIPT: fingerprint the rendered body once, up front, so EVERY
  # outcome below carries the same content hash into Step 5's `WORK_PLAN
  # check:` PR-body line — including the ones that refuse to write. Same
  # portability fallback the park-record hash uses (sha256sum on Linux,
  # shasum on macOS). Deliberately NOT local: it must survive into Step 5.
  WORK_PLAN_RENDER_HASH="$(printf '%s\n' "$new_body" | { sha256sum 2>/dev/null || shasum -a 256; } 2>/dev/null | cut -c1-12)"
  # #14785: an unreadable open-PR inventory means the Ready filter above is
  # unsubstantiated — refuse to rewrite the plan over it. The last good plan
  # is preserved, and the failure stays visible in this tick's output and
  # its receipt classification instead of silently over-stating Ready.
  # In-band check: render_plan_body() ran in a subshell, so its unreadable
  # note (the only channel that crosses that boundary) is the signal.
  if [[ "$new_body" == *"<!-- loom:inventory-unreadable -->"* ]]; then
    record_work_plan_receipt "inventory-unreadable"
    echo "WORK_PLAN.md NOT written: open-PR inventory unreadable — preserving the last good plan (#14785)." >&2
    return 1
  fi
  # `sed '1d;$d'` drops the two marker lines, leaving only the generated region;
  # `strip_plan_stamp` (#13909) then drops the region's generated-at stamp line
  # so the comparison below sees ONLY label-derived content on both sides.
  # new_body needs no such filter — render_plan_body() never emits a stamp, and
  # if it ever did, the equality test below would go permanently false and
  # every tick would rewrite the file (the #5413 dead-skip bug, replayed as one
  # stamp-only docs PR per debounce window).
  old_body="$(sed -n '/<!-- guide:plan-body:start -->/,/<!-- guide:plan-body:end -->/p' \
    "$DOCS_WT/WORK_PLAN.md" 2>/dev/null | sed '1d;$d' | strip_plan_stamp)"

  if [ "$new_body" = "$old_body" ]; then
    record_work_plan_receipt "current"
    echo "WORK_PLAN.md is current (no label changes detected)."
    return 1
  fi

  # #5890 HYSTERESIS, DO NOT REMOVE: a rendered diff alone used to be
  # sufficient to justify a rewrite — see "WORK_PLAN debounce" above this
  # function for the incident this reproduced (9 docs PRs merged in ~8h,
  # driven by #5607/#5629 label bounces, with no substantive work in
  # between). Require the debounce window to have elapsed since WORK_PLAN.md
  # was last actually WRITTEN by a merged docs-maintenance PR (#5929 — NOT
  # since any docs-maintenance PR merged regardless of content; see
  # `last_work_plan_write_epoch()`'s #5929 note above for why that distinction
  # matters) before treating this tick's diff as write-worthy.
  # `LOOM_WORK_PLAN_DEBOUNCE_NOW` is a test seam only (mirrors
  # the other `*_NOW` clock seams) — never set it in
  # normal operation.
  #
  # #6327: the debounce window is also overridable via
  # `guide.docsMaintenance.workPlanDebounceSecs` in `.loom/config.json` —
  # same config-read pattern and env > config > default precedence as
  # `update_work_log()`'s `workLogDebounceSecs` above (see its #6327 note).
  local debounce_secs last_merged_epoch now_epoch elapsed
  debounce_secs="${LOOM_WORK_PLAN_DEBOUNCE_SECS:-$(jq -r '.guide.docsMaintenance.workPlanDebounceSecs // 3600' .loom/config.json 2>/dev/null)}"
  [ -n "$debounce_secs" ] || debounce_secs=3600
  last_merged_epoch="$(last_work_plan_write_epoch)"
  now_epoch="${LOOM_WORK_PLAN_DEBOUNCE_NOW:-$(date -u +%s)}"
  elapsed=$(( now_epoch - last_merged_epoch ))

  if [ "$last_merged_epoch" -gt 0 ] && [ "$elapsed" -lt "$debounce_secs" ]; then
    record_work_plan_receipt "debounced (elapsed ${elapsed}s < window ${debounce_secs}s)"
    echo "WORK_PLAN.md differs, but only ${elapsed}s since WORK_PLAN.md was last written by a merged docs-maintenance PR (< ${debounce_secs}s debounce) — suppressing this tick's rewrite."
    return 1
  fi

  # #13923 PROVENANCE GATE, DO NOT REMOVE: the header claims this file is
  # "generated from the repository's current GitHub label state"; discharge it.
  # Refuse (non-zero, NO file change) unless every rendered `#N` carries the
  # title the pinned repo gives it. Checks the OUTPUT, so it bites whatever the
  # cause (guard denial, wrong cwd, stale scratch, unfaithful execution).
  if ! verify_plan_provenance "$new_body"; then
    record_work_plan_receipt "provenance-refused"
    echo "WORK_PLAN.md NOT written: provenance check failed (fail closed)." >&2
    return 1
  fi

  # Replace ONLY the text between the markers in "$DOCS_WT/WORK_PLAN.md" with
  # $new_body (keep both marker lines, and everything outside them, untouched).
  # Both sides above are `$(...)`-captured, so trailing newlines are stripped on
  # both — only the internal structure has to match.
  #
  # #13909 stamp-on-write: the spliced region's FIRST line is a fresh
  # "$(plan_stamp_line)", directly above $new_body's first line with NO blank
  # line between (strip_plan_stamp's shape contract). This is the ONLY place a
  # stamp is ever written, and it runs only after BOTH gates above passed:
  #   stamp="$(plan_stamp_line)"
  #   spliced_region="$(printf '%s\n%s\n' "$stamp" "$new_body")"
  # A no-change tick never reaches here, so the committed stamp is never
  # refreshed in place and no PR's only diff can be a timestamp; a
  # debounce-suppressed tick reaches it even less. Never hand-write the stamp
  # either — a hand-written timestamp freezes at typing time and then asserts
  # a specific wrong time; it appears only on the next genuine generation.
  #
  # #13923 SCRATCH DISCIPLINE: splice via `splice_plan_body`, which hands the
  # body to `loom-daemon guide work-plan-splice` — the verb stages its scratch
  # inside the docs worktree and replaces the region atomically. NEVER stage
  # the body or the spliced file at a literal repo-independent path
  # (`/tmp/body.md`, `/tmp/plan.new`): sibling repos' ticks share /tmp, and a
  # tick whose own write was denied then consumes another repo's stale file.
  # Never read a scratch file this tick did not write. (#15219: the splice
  # lives in the verb precisely because the inline mktemp/rm/redirect shapes
  # were denied by the default guard before they could execute.)
  # A failed splice must not leave a stale receipt implying a write happened;
  # classify it too (#14204).
  stamp="$(plan_stamp_line)"
  splice_plan_body "$(printf '%s\n%s\n' "$stamp" "$new_body")" || { record_work_plan_receipt "write-failed"; return 1; }

  record_work_plan_receipt "written"

  return 0
}
GUIDE_STAMP_AWARE_EOF

# Rule selection must not be fooled by prose or by an unused helper: the same
# whole-region renderer, once with a comment that names strip_plan_stamp, once
# with the stamp helpers defined above it.
guide_comment="$tmp/guide-comment-only.md"
cat > "$guide_comment" <<'GUIDE_COMMENT_EOF'
update_work_plan() {
  # `strip_plan_stamp` (#13909) drops the region's generated-at stamp line, but
  # this renderer does not call it: the whole region is compared.
  local new_body old_body
  new_body="$(render_plan_body)"
  old_body="$(sed -n '/<!-- guide:plan-body:start -->/,/<!-- guide:plan-body:end -->/p' \
    "$DOCS_WT/WORK_PLAN.md" 2>/dev/null | sed '1d;$d')"
  if [ "$new_body" = "$old_body" ]; then
    echo "WORK_PLAN.md is current (no label changes detected)."
    return 1
  fi
  return 0
}
GUIDE_COMMENT_EOF

guide_helper="$tmp/guide-helper-only.md"
sed -n '/^update_work_plan() {/q;p' "$guide_stamp" > "$guide_helper"
cat "$guide_whole" >> "$guide_helper"

guide_trailing_comment="$tmp/guide-trailing-comment.md"
sed '/2>\/dev\/null | sed /s/$/ # newer Guides use: | strip_plan_stamp)"/' "$guide_whole" > "$guide_trailing_comment"
guide_preview="$tmp/guide-preview.md"
# shellcheck disable=SC2016  # this is literal Guide source
sed '/^  old_body=/i\  preview_old_body="$(render_plan_body | strip_plan_stamp)"' "$guide_whole" > "$guide_preview"
guide_quoted_pipe="$tmp/guide-quoted-pipe.md"
sed 's/| strip_plan_stamp)"/| printf "%s" \\| strip_plan_stamp)"/' "$guide_stamp" > "$guide_quoted_pipe"
guide_stamp_comment="$tmp/guide-stamp-comment.md"
sed '/| strip_plan_stamp)"/s/$/ # strip the first-line stamp/' "$guide_stamp" > "$guide_stamp_comment"

# --- Plan fixtures: the committed header of WORK_PLAN.md at main and at PR
# #336 head (b754255) puts the start marker on line 6, so the region's first
# line is line 7.
start='<!-- guide:plan-body:start -->'
end='<!-- guide:plan-body:end -->'
stamp='_Generated: 2026-11-28T18:55:35Z (snapshot; compare against live labels)_'
header='# Work Plan

Roadmap generated from current GitHub label state by the Guide triage role.
Edit only outside the markers.'
# shellcheck disable=SC2016  # the region text keeps its literal backticks
body='## Ready

Human-approved issues (`loom:issue`) ready for implementation.

- **#42**: demo fixture issue'
mapfile -t body_lines <<<"$body"

build_plan() { # build_plan OUT [region line...] -> header, markers, region
  local out="$1"; shift
  { printf '%s\n\n' "$header"; printf '%s\n' "$start"
    for line in "$@"; do printf '%s\n' "$line"; done
    printf '%s\n' "$end"; } > "$out"
}

check() { # name guide want_rc plan [want_substring]
  local name="$1" guide="$2" want="$3" plan="$4" sub="${5:-}" out rc
  out="$(cd "$tmp" && GUIDE_MD="$guide" bash "$gate" "$plan" 2>&1)"; rc=$?
  if [[ "$rc" == "$want" && ( -z "$sub" || "$out" == *"$sub"* ) ]]; then
    ok "$name"
  else
    [[ -n "$sub" ]] && sub=" want substring \"$sub\""
    ko "$name" "rc=$rc want=$want$sub: $out"
  fi
}

echo "== rule table, whole-region renderer (c899452)"
plan_plain="$tmp/plan-plain.md"; build_plan "$plan_plain" "${body_lines[@]}"
check "complete region without a stamp passes" "$guide_whole" 0 "$plan_plain"
plan_stamped="$tmp/plan-stamped.md"; build_plan "$plan_stamped" "$stamp" "${body_lines[@]}"
check "one canonical stamp after the start marker fails naming file and line 7" "$guide_whole" 1 "$plan_stamped" "$plan_stamped:7: $stamp"

echo "== rule table, stamp-aware renderer (fa373db)"
check "complete region without a stamp (pre-resync plan) passes" "$guide_stamp" 0 "$plan_plain"
check "one canonical stamp after the start marker passes" "$guide_stamp" 0 "$plan_stamped" "OK: _Generated: stamp at $plan_stamped:7"

plan_after_blank="$tmp/plan-stamp-after-blank.md"; build_plan "$plan_after_blank" "" "$stamp" "${body_lines[@]}"
check "stamp after a blank line fails naming its line" "$guide_stamp" 1 "$plan_after_blank" "$plan_after_blank:8: $stamp"
plan_after_content="$tmp/plan-stamp-after-content.md"; build_plan "$plan_after_content" "## Ready" "$stamp" "${body_lines[@]:1}"
check "stamp after a content line fails naming its line" "$guide_stamp" 1 "$plan_after_content" "$plan_after_content:8: $stamp"
plan_restart="$tmp/plan-stamp-after-restart.md"; build_plan "$plan_restart" "## Ready" "$start" "$stamp" "${body_lines[@]:1}"
check "stamp after a repeated start marker fails naming its line" "$guide_stamp" 1 "$plan_restart" "$plan_restart:9: $stamp"
plan_restart_end="$tmp/plan-stamp-after-end-restart.md"; build_plan "$plan_restart_end" "## Ready" "$end" "$start" "$stamp" "${body_lines[@]:1}"
check "stamp after an end marker and a repeated start marker fails naming its line" "$guide_stamp" 1 "$plan_restart_end" "$plan_restart_end:10: $stamp"
plan_two="$tmp/plan-two-stamps.md"; build_plan "$plan_two" "$stamp" "${body_lines[@]}" "$stamp"
check "a second stamp after a valid first one fails naming the duplicate" "$guide_stamp" 1 "$plan_two" "$plan_two:13: $stamp"

# Each must be rejected on line 7: a timezone offset instead of Z, no zone, a
# space instead of T, fractional seconds, out-of-range fields, a two-digit
# year, altered suffix wording, a missing closing underscore, free text.
i=0
while IFS= read -r bad; do
  i=$((i + 1))
  plan_bad="$tmp/plan-malformed-$i.md"; build_plan "$plan_bad" "$bad" "${body_lines[@]}"
  check "malformed stamp #$i fails naming line 7: $bad" "$guide_stamp" 1 "$plan_bad" "$plan_bad:7: $bad"
done <<'MALFORMED_EOF'
_Generated: 2026-11-28T18:55:35+00:00 (snapshot; compare against live labels)_
_Generated: 2026-11-28T18:55:35 (snapshot; compare against live labels)_
_Generated: 2026-11-28 18:55:35Z (snapshot; compare against live labels)_
_Generated: 2026-11-28T18:55:35.123Z (snapshot; compare against live labels)_
_Generated: 2026-13-28T24:55:35Z (snapshot; compare against live labels)_
_Generated: 2026-02-29T18:55:35Z (snapshot; compare against live labels)_
_Generated: 1900-02-29T18:55:35Z (snapshot; compare against live labels)_
_Generated: 2024-02-30T18:55:35Z (snapshot; compare against live labels)_
_Generated: 2026-04-31T18:55:35Z (snapshot; compare against live labels)_
_Generated: 26-11-28T18:55:35Z (snapshot; compare against live labels)_
_Generated: 2026-11-28T18:55:35Z (snapshot; compare with live labels)_
_Generated: 2026-11-28T18:55:35Z (snapshot; compare against live labels)
_Generated: hand-written just now_
MALFORMED_EOF
for date in 2024-02-29 2000-02-29 2026-04-30 2026-12-31; do
  plan_date="$tmp/plan-$date.md"
  build_plan "$plan_date" "${stamp/2026-11-28/$date}"
  check "valid calendar date $date passes" "$guide_stamp" 0 "$plan_date"
done
plan_trailing="$tmp/plan-stamp-trailing-space.md"; build_plan "$plan_trailing" "$stamp " "${body_lines[@]}"
check "a canonical stamp with a trailing space fails naming line 7" "$guide_stamp" 1 "$plan_trailing" "$plan_trailing:7: $stamp "

plan_outside="$tmp/plan-stamp-outside.md"
{ printf '%s\n\n' "$header"; printf '%s\n' "$stamp"; printf '%s\n' "$start" "${body_lines[@]}" "$end"; printf '%s\n' "$stamp"; } > "$plan_outside"
check "stamp outside the region is ignored (whole-region)" "$guide_whole" 0 "$plan_outside"
check "stamp outside the region is ignored (stamp-aware)" "$guide_stamp" 0 "$plan_outside"

echo "== marker and file contract (both rules)"
plan_no_end="$tmp/plan-no-end.md"
{ printf '%s\n\n' "$header"; printf '%s\n' "$start" "${body_lines[@]}"; } > "$plan_no_end"
plan_no_start="$tmp/plan-no-start.md"
{ printf '%s\n\n' "$header"; printf '%s\n' "${body_lines[@]}" "$end"; } > "$plan_no_start"
plan_end_first="$tmp/plan-end-first.md"
{ printf '%s\n\n' "$header"; printf '%s\n' "$end"; printf '%s\n' "$start" "${body_lines[@]}"; } > "$plan_end_first"
rules=("$guide_whole:whole-region" "$guide_stamp:stamp-aware")
stamp_offset="${stamp/Z/+00:00}"
build_plan "$tmp/OK:plan.md" "$stamp_offset"
marker_path=$'notes\nMARKERS_MISSING\n\\plan.md'
build_plan "$tmp/$marker_path" "$stamp_offset"
stamp_cr="${stamp/snapshot/$'snap\rshot'}"
build_plan "$tmp/plan-interior-cr.md" "$stamp_cr"
for entry in "${rules[@]}"; do
  g="${entry%:*}"; label="${entry##*:}"
  check "relative OK: filename preserves failure ($label)" "$g" 1 "OK:plan.md" "OK:plan.md:7: $stamp_offset"
  check "marker text and backslashes in a filename preserve its diagnostic ($label)" "$g" 1 "$marker_path" "$marker_path:7: $stamp_offset"
  check "interior CR survives in the rejected stamp ($label)" "$g" 1 "$tmp/plan-interior-cr.md" "$tmp/plan-interior-cr.md:7: $stamp_cr"
  check "missing plan file exits 2 ($label)" "$g" 2 "$tmp/absent.md" "not found"
  check "start without end exits 2 ($label)" "$g" 2 "$plan_no_end" "lacks a complete"
  check "end without start exits 2 ($label)" "$g" 2 "$plan_no_start" "lacks a complete"
  check "end before an unterminated start exits 2 ($label)" "$g" 2 "$plan_end_first" "lacks a complete"
  check "no markers at all exits 2 ($label)" "$g" 2 "$guide_whole" "lacks a complete"
done

plan_crlf_plain="$tmp/plan-crlf-plain.md"; sed 's/$/\r/' "$plan_plain" > "$plan_crlf_plain"
check "unstamped CRLF plan passes (whole-region)" "$guide_whole" 0 "$plan_crlf_plain"
check "unstamped CRLF plan passes (stamp-aware)" "$guide_stamp" 0 "$plan_crlf_plain"
plan_crlf_stamped="$tmp/plan-crlf-stamped.md"; sed 's/$/\r/' "$plan_stamped" > "$plan_crlf_stamped"
check "stamped CRLF plan fails on line 7 (whole-region)" "$guide_whole" 1 "$plan_crlf_stamped" "$plan_crlf_stamped:7: $stamp"
check "stamped CRLF plan fails on line 7 (stamp-aware: the Guide keeps a CR-terminated stamp)" "$guide_stamp" 1 "$plan_crlf_stamped" "$plan_crlf_stamped:7: $stamp"
plan_cr_stamp_only="$tmp/plan-cr-stamp-only.md"; build_plan "$plan_cr_stamp_only" "$stamp"$'\r' "${body_lines[@]}"
check "LF plan with only the stamp line CR-terminated fails on line 7 (stamp-aware)" "$guide_stamp" 1 "$plan_cr_stamp_only" "$plan_cr_stamp_only:7: $stamp"

echo "== rule selection"
check "missing Guide falls back to the whole-region rule with a warning" "$tmp/absent-guide.md" 1 "$plan_stamped" "WARNING"
check "whole-region rule still passes an unstamped plan without a Guide" "$tmp/absent-guide.md" 0 "$plan_plain" "rule: whole-region"
check "a comment naming strip_plan_stamp does not select the stamp-aware rule" "$guide_comment" 1 "$plan_stamped" "rule: whole-region"
check "an uncalled strip_plan_stamp helper does not select the stamp-aware rule" "$guide_helper" 1 "$plan_stamped" "rule: whole-region"
check "a pipeline in a trailing comment is ignored" "$guide_trailing_comment" 1 "$plan_stamped" "rule: whole-region"
check "an earlier preview_old_body pipeline is ignored" "$guide_preview" 1 "$plan_stamped" "rule: whole-region"
check "an escaped pipe is a command argument" "$guide_quoted_pipe" 1 "$plan_stamped" "rule: whole-region"
check "a real final stage with a trailing comment is recognized" "$guide_stamp_comment" 0 "$plan_stamped" "rule: stamp-aware"
check "the old_body pipeline through strip_plan_stamp selects the stamp-aware rule" "$guide_stamp" 0 "$plan_stamped" "rule: stamp-aware"
installed="$repo/.loom/roles/guide.md"
if [[ -f "$installed" ]]; then
  out="$(GUIDE_MD="$installed" bash "$gate" "$plan_plain" 2>&1)"; rc=$?
  if [[ "$rc" == 0 && "$out" == "rule: "* && "$out" != *WARNING* ]]; then
    ok "the installed Guide selects a rule without falling back"
  else
    ko "the installed Guide selects a rule without falling back" "rc=$rc: $out"
  fi
fi

# --- Each Guide's own comparison over two renders. The forge and daemon edges
# are shimmed on PATH: the splice verb replaces the marker region with the
# stdin body (the shape the real verb writes), the receipt reset is a no-op,
# and the stamp clock reads $FAKE_CLOCK.
shim="$tmp/shim"; mkdir -p "$shim"
cat > "$shim/loom-daemon" <<'SHIM_EOF'
#!/usr/bin/env bash
if [[ "${1:-}" == guide && "${2:-}" == work-plan-receipt && "${3:-}" == reset ]]; then exit 0; fi
[[ "${1:-}" == guide && "${2:-}" == work-plan-splice && "${3:-}" == --docs-worktree ]] || { echo "shim: unsupported invocation: $*" >&2; exit 2; }
plan="$4/WORK_PLAN.md"
grep -qx '<!-- guide:plan-body:start -->' "$plan" && grep -qx '<!-- guide:plan-body:end -->' "$plan" || exit 1
body="$(mktemp)" || exit 1; cat > "$body"
awk -v body="$body" '
  /^<!-- guide:plan-body:start -->$/ { print; while ((getline l < body) > 0) print l; skip = 1; next }
  /^<!-- guide:plan-body:end -->$/ { skip = 0 }
  !skip { print }' "$plan" > "$plan.new" && cat "$plan.new" > "$plan"
rc=$?; rm -f "$body" "$plan.new"; exit "$rc"
SHIM_EOF
real_date="$(command -v date)"
cat > "$shim/date" <<DATE_EOF
#!/usr/bin/env bash
if [[ "\$*" == "-u +%Y-%m-%dT%H:%M:%SZ" ]]; then printf '%s\n' "\$FAKE_CLOCK"; exit 0; fi
exec "$real_date" "\$@"
DATE_EOF
chmod +x "$shim/loom-daemon" "$shim/date"

tick() { # tick GUIDE DOCS_WT RENDER_FILE CLOCK -> last line WROTE or SKIPPED
  local guide="$1" wt="$2" render="$3" clock="$4" def fn
  (
    cd "$wt" || exit 1
    export PATH="$shim:$PATH" FAKE_CLOCK="$clock" DOCS_WT="$wt" RECEIPT_FILE="$tmp/receipt"
    export LOOM_WORK_PLAN_DEBOUNCE_SECS=3600 LOOM_WORK_PLAN_DEBOUNCE_NOW=1795000000
    for fn in plan_stamp_line strip_plan_stamp splice_plan_body update_work_plan; do
      def="$(awk -v fn="$fn() {" '$0 == fn { f = 1 } f { print } f && /^\}/ { exit }' "$guide")"
      [[ -n "$def" ]] && eval "$def"
    done
    render_plan_body() { cat "$render"; }
    docs_maintenance_skipped() { return 1; }
    last_work_plan_write_epoch() { echo 0; }
    record_work_plan_receipt() { printf '%s\n' "$1" > "$RECEIPT_FILE"; }
    verify_plan_provenance() { return 0; }
    if update_work_plan; then
      # the whole-region Guide leaves the splice to its caller; it writes no stamp
      command -v splice_plan_body >/dev/null 2>&1 || printf '%s\n' "$(render_plan_body)" | loom-daemon guide work-plan-splice --docs-worktree "$wt"
      echo WROTE
    else
      echo SKIPPED
    fi
  )
}

render="$tmp/render.md"; printf '%s\n' "$body" > "$render"
# shellcheck disable=SC2016
old_body='## Ready

Human-approved issues (`loom:issue`) ready for implementation.

- **#41**: previous snapshot issue'
old_render="$tmp/render-old.md"; printf '%s\n' "$old_body" > "$old_render"
mapfile -t old_lines <"$old_render"
old_stamp='_Generated: 2026-11-01T00:00:00Z (snapshot; compare against live labels)_'
clock1='2026-11-28T18:55:35Z'; clock2='2026-11-28T19:30:00Z'

echo "== second render: whole-region renderer"
wt="$tmp/wt-whole"; mkdir -p "$wt"; build_plan "$wt/WORK_PLAN.md" "${old_lines[@]}"
out="$(tick "$guide_whole" "$wt" "$render" "$clock1")"
assert_eq "first render over a changed body writes" "$out" "WROTE"
written="$tmp/written-whole.md"; cp "$wt/WORK_PLAN.md" "$written"
build_plan "$tmp/expect-whole.md" "${body_lines[@]}"
assert_same "the written plan carries the rendered body and no stamp" "$written" "$tmp/expect-whole.md"
out="$(tick "$guide_whole" "$wt" "$render" "$clock2")"
assert_eq "second render with identical labels and a later clock reports current" "$out" "WORK_PLAN.md is current (no label changes detected)."$'\n'"SKIPPED"
assert_same "second render leaves the file byte for byte intact" "$wt/WORK_PLAN.md" "$written"
check "the plan this renderer writes passes its own guard" "$guide_whole" 0 "$written"
check "the plan this renderer writes also passes the stamp-aware guard" "$guide_stamp" 0 "$written"

echo "== second render: stamp-aware renderer"
wt="$tmp/wt-stamp"; mkdir -p "$wt"; build_plan "$wt/WORK_PLAN.md" "$old_stamp" "${old_lines[@]}"
rm -f "$tmp/receipt"
out="$(tick "$guide_stamp" "$wt" "$render" "$clock1")"
assert_eq "first render over a changed body writes" "$out" "WROTE"
assert_eq "first render records a written receipt" "$(cat "$tmp/receipt" 2>/dev/null)" "written"
written="$tmp/written-stamp.md"; cp "$wt/WORK_PLAN.md" "$written"
build_plan "$tmp/expect-stamp.md" "_Generated: $clock1 (snapshot; compare against live labels)_" "${body_lines[@]}"
assert_same "the written plan carries a fresh first-line stamp and the rendered body" "$written" "$tmp/expect-stamp.md"
out="$(tick "$guide_stamp" "$wt" "$render" "$clock2")"
assert_eq "second render with identical labels and a later clock reports current" "$out" "WORK_PLAN.md is current (no label changes detected)."$'\n'"SKIPPED"
assert_eq "second render records a current receipt" "$(cat "$tmp/receipt" 2>/dev/null)" "current"
assert_same "second render leaves the file byte for byte intact, original stamp included" "$wt/WORK_PLAN.md" "$written"
assert_eq "the original timestamp survives the second render" "$(sed -n '7p' "$wt/WORK_PLAN.md")" "_Generated: $clock1 (snapshot; compare against live labels)_"
check "the plan this renderer writes passes its own guard" "$guide_stamp" 0 "$written" "OK: _Generated: stamp at $written:7"
check "the same plan is what the whole-region guard rejects (PR #336's failure)" "$guide_whole" 1 "$written" "$written:7: _Generated: $clock1"

echo "== stamp-aware renderer over a pre-resync plan"
wt="$tmp/wt-preresync"; mkdir -p "$wt"; build_plan "$wt/WORK_PLAN.md" "${body_lines[@]}"
cp "$wt/WORK_PLAN.md" "$tmp/preresync-before.md"
rm -f "$tmp/receipt"
out="$(tick "$guide_stamp" "$wt" "$render" "$clock1")"
assert_eq "an unstamped plan whose body already matches is current, no stamp added" "$out" "WORK_PLAN.md is current (no label changes detected)."$'\n'"SKIPPED"
assert_eq "that tick records a current receipt" "$(cat "$tmp/receipt" 2>/dev/null)" "current"
assert_same "the pre-resync plan is left byte for byte intact" "$wt/WORK_PLAN.md" "$tmp/preresync-before.md"

echo "$pass passed, $fail failed"
[[ "$fail" == 0 ]]
