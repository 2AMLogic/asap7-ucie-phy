#!/usr/bin/env bash
# Hermetic selftest for the JSON stream walker inside
# verification/check-records-json.sh -- walk_stream and its validate_stream /
# split_stream wrappers, plus the fail-closed splitter leg of --changed.
# These are the checks #308 ran as throwaway scratch fixtures and PR #309
# landed; this file commits them (issue #324) so a byte-exactness regression
# in the splitter cannot land with CI green: the split leg only runs for
# *changed* multi-document records, and no committed check re-ran it.
#
# Covered contract:
#   sourcing        defines the walker functions with no working-directory
#                   side effect and without running the CLI (the
#                   BASH_SOURCE guard in check-records-json.sh)
#   validate_stream exact "path<TAB>document-count" lines; exit 3 on zero
#                   bytes, whitespace only, invalid UTF-8, a malformed
#                   trailing document (LF and CRLF) and a mixed
#                   valid+malformed batch
#   split_stream    byte-for-byte *.docN.json parts and the mapping.json
#                   path / 1-based source-line offset for LF and CRLF
#                   streams carrying 2-, 3- and 4-byte UTF-8, plus the #308
#                   CRLF fixture (18-byte doc 1, 2-byte doc 2); exit 3 with
#                   zero part files and no mapping.json on every invalid
#                   shape, including for the valid member of a mixed batch
#   --changed       a changed multi-document record reaches klt as exact
#                   per-document slices, and a non-zero splitter exit fails
#                   the gate closed ("the stream splitter failed") rather
#                   than passing with no parts; a deletion-only range is a
#                   computed empty changed-record list (exit 0, klt never
#                   invoked) while a range with no diff at all still fails
#                   the empty-range guard, and a deletion beside an added
#                   record gates only the addition (#403)
#   print_findings  exit 3 from either klt leg is fatal with nothing
#                   admitted (#438): a path finding in document two of a
#                   changed stream fails the gate naming the tracked record
#                   (and, for scan, the source line), never the deleted
#                   temp part; a changed *.envelope.json with an absolute
#                   top-level deck is refused -- the case the retired
#                   decision-0012 exception used to admit; a report of an
#                   unexpected schema or total is dumped raw beside the list
#
# Stdlib only: bash, git, python3 and an exported klt function stub. No
# network, no runner assumptions, no real klayout-tools; everything lives
# under one mktemp -d removed on EXIT.

set -u

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
gate="$script_dir/check-records-json.sh"

pass=0
fail=0

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

ok() {
    pass=$((pass + 1))
    echo "ok: $1"
}

not_ok() {
    fail=$((fail + 1))
    echo "FAIL: $1"
}

assert_eq() {
    local desc="$1" got="$2" want="$3"
    if [ "$got" = "$want" ]; then
        ok "$desc"
    else
        not_ok "$desc (got '$got', want '$want')"
    fi
}

# --- sourcing: the walker functions only, no working-directory side effect ---

pre_pwd="$(pwd)"
# shellcheck disable=SC1090
. "$gate"
if [ "$(pwd)" = "$pre_pwd" ]; then
    ok "sourcing defines the walkers without moving the working directory"
else
    not_ok "sourcing moved the working directory to $(pwd)"
    cd "$pre_pwd" || exit 1
fi

# --- fixtures (written as raw bytes so multibyte and CRLF survive exactly) ---

fx="$tmp/fx"
expect="$tmp/expect"
mkdir -p "$fx" "$expect"
python3 - "$fx" "$expect" <<'PY'
import os
import sys

fx, expect = sys.argv[1], sys.argv[2]


def w(dirpath, name, data):
    with open(os.path.join(dirpath, name), "wb") as fh:
        fh.write(data)


# LF and CRLF streams whose documents carry 2-, 3- and 4-byte UTF-8
# sequences: the split slices must survive the multibyte boundaries.
docs = [b'{"s2": "\xc3\xa9"}',      # U+00E9, 2-byte
        b'{"s3": "\xe3\x81\x82"}',  # U+3042, 3-byte
        b'{"s4": "\xf0\x9f\x98\x80"}']  # U+1F600, 4-byte
for name, sep in (("lf_utf8", b"\n"), ("crlf_utf8", b"\r\n")):
    w(fx, name + ".json", sep.join(docs) + sep)
    for i, d in enumerate(docs, 1):
        w(expect, "%s.doc%d.bin" % (name, i), d)

# The #308 fixture: doc 1 is the 18-byte CRLF-indented object, doc 2 the
# bare {} -- the regression was the splitter emitting 16 of doc 1's 18 bytes.
n308 = [b'{\r\n  "value": 1\r\n}', b"{}"]
assert len(n308[0]) == 18 and len(n308[1]) == 2
w(fx, "crlf308.json", b"\r\n".join(n308) + b"\r\n")
for i, d in enumerate(n308, 1):
    w(expect, "crlf308.doc%d.bin" % i, d)

# Invalid shapes: exit 3 in both modes, no split artifacts.
w(fx, "bad_trail_lf.json", b'{"a": 1}\n{"b": ')
w(fx, "bad_trail_crlf.json", b'{"a": 1}\r\n{"b": ')
w(fx, "zero.json", b"")
w(fx, "ws_only.json", b" \n\t\r\n")
w(fx, "bad_utf8.json", b'{"a": "\xff\xfe"}')
w(fx, "mixed_ok.json", b'{"ok": 1}')
w(fx, "mixed_bad.json", b'{"bad": [')

# The --changed fixture repo's single-document record.
w(expect, "one.bin", b'{"single": true}\n')
PY

# --- validate_stream: exact document counts ----------------------------------

counts="$(cd "$fx" && printf '%s\n' \
    lf_utf8.json crlf_utf8.json crlf308.json mixed_ok.json | validate_stream)"
assert_eq "validate_stream counts the LF UTF-8 stream's documents" \
    "$(awk -F'\t' '$1 == "lf_utf8.json" { print $2 }' <<<"$counts")" "3"
assert_eq "validate_stream counts the CRLF UTF-8 stream's documents" \
    "$(awk -F'\t' '$1 == "crlf_utf8.json" { print $2 }' <<<"$counts")" "3"
assert_eq "validate_stream counts the #308 fixture as 2 documents" \
    "$(awk -F'\t' '$1 == "crlf308.json" { print $2 }' <<<"$counts")" "2"
assert_eq "validate_stream counts a single-document record" \
    "$(awk -F'\t' '$1 == "mixed_ok.json" { print $2 }' <<<"$counts")" "1"

# --- split_stream: byte-exact parts and the mapping contract -----------------

hex_of() {
    python3 -c 'import sys; sys.stdout.write(open(sys.argv[1], "rb").read().hex())' "$1"
}

map_get() { # DIR PART KEY -> the mapping.json value for that part
    python3 -c 'import json, sys
m = json.load(open(sys.argv[1]))
print(m[sys.argv[2]][sys.argv[3]])' "$1/mapping.json" "$2" "$3"
}

# split_case DESC FIXTURE N_OFFSETS... -- N offset args, one 1-based source
# line per document. Asserts the printed part list, byte-for-byte equality
# of every part against expect/FIXTURE.docN.bin, and mapping.json's path and
# offset for every part (including document 2).
split_case() {
    local desc="$1" fixture="$2"
    shift 2
    local offsets=("$@") d rc i part want_list=""
    d="$tmp/split_$fixture"
    mkdir -p "$d"
    printf '%s\n' "$fixture.json" > "$d/multi.txt"
    rc=0
    split_out="$(cd "$fx" && split_stream "$d")" || rc=$?
    assert_eq "$desc: splitter exits 0" "$rc" "0"
    for i in $(seq 1 "${#offsets[@]}"); do
        want_list+="$d/$fixture.json.doc$i.json"$'\n'
    done
    assert_eq "$desc: splitter prints one part path per document" \
        "$split_out" "${want_list%$'\n'}"
    for i in $(seq 1 "${#offsets[@]}"); do
        part="$d/$fixture.json.doc$i.json"
        if cmp -s "$part" "$expect/$fixture.doc$i.bin"; then
            ok "$desc: doc $i is a byte-exact slice of the original"
        else
            not_ok "$desc: doc $i differs from the original slice ($part)"
        fi
        assert_eq "$desc: mapping.json path for doc $i" \
            "$(map_get "$d" "$part" path)" "$fixture.json"
        assert_eq "$desc: mapping.json 1-based source line for doc $i" \
            "$(map_get "$d" "$part" offset)" "${offsets[i-1]}"
    done
}

split_case "LF stream with 2/3/4-byte UTF-8" lf_utf8 1 2 3
split_case "CRLF stream with 2/3/4-byte UTF-8" crlf_utf8 1 2 3
split_case "the #308 CRLF fixture" crlf308 1 4
assert_eq "#308 doc 1 slice is 18 bytes" \
    "$(wc -c < "$tmp/split_crlf308/crlf308.json.doc1.json" | tr -d ' ')" "18"
assert_eq "#308 doc 2 slice is 2 bytes" \
    "$(wc -c < "$tmp/split_crlf308/crlf308.json.doc2.json" | tr -d ' ')" "2"

# --- invalid shapes: exit 3 in both modes, zero parts, no mapping.json -------

# expect_invalid DESC FILE
expect_invalid() {
    local desc="$1" f="$2" d rc parts
    rc=0
    ( cd "$fx" && printf '%s\n' "$f" | validate_stream ) >/dev/null 2>"$tmp/err" || rc=$?
    assert_eq "validate_stream rejects $desc (exit 3)" "$rc" "3"
    d="$tmp/neg_$f"
    mkdir -p "$d"
    printf '%s\n' "$f" > "$d/multi.txt"
    rc=0
    ( cd "$fx" && split_stream "$d" ) >/dev/null 2>>"$tmp/err" || rc=$?
    assert_eq "split_stream rejects $desc (exit 3)" "$rc" "3"
    parts="$(find "$d" -name '*.doc*.json' 2>/dev/null | wc -l | tr -d ' ')"
    assert_eq "split_stream emits zero part files for $desc" "$parts" "0"
    if [ -e "$d/mapping.json" ]; then
        not_ok "split_stream wrote a mapping.json for $desc"
    else
        ok "split_stream writes no mapping.json for $desc"
    fi
}

expect_invalid "a malformed trailing document (LF)" bad_trail_lf.json
expect_invalid "a malformed trailing document (CRLF)" bad_trail_crlf.json
expect_invalid "a zero-byte record" zero.json
expect_invalid "a whitespace-only record" ws_only.json
expect_invalid "invalid UTF-8 bytes" bad_utf8.json

# A mixed batch: one valid + one malformed record fails the whole batch and
# suppresses every part, including the valid member's.
d="$tmp/neg_mixed"
mkdir -p "$d"
printf 'mixed_ok.json\nmixed_bad.json\n' > "$d/multi.txt"
rc=0
( cd "$fx" && printf '%s\n' mixed_ok.json mixed_bad.json | validate_stream ) \
    >/dev/null 2>>"$tmp/err" || rc=$?
assert_eq "validate_stream rejects a mixed valid+malformed batch (exit 3)" "$rc" "3"
rc=0
( cd "$fx" && split_stream "$d" ) >/dev/null 2>>"$tmp/err" || rc=$?
assert_eq "split_stream rejects a mixed valid+malformed batch (exit 3)" "$rc" "3"
parts="$(find "$d" -name '*.doc*.json' 2>/dev/null | wc -l | tr -d ' ')"
assert_eq "split_stream emits zero parts for a mixed batch (not even the valid member's)" \
    "$parts" "0"
if [ -e "$d/mapping.json" ]; then
    not_ok "split_stream wrote a mapping.json for a mixed batch"
else
    ok "split_stream writes no mapping.json for a mixed batch"
fi

# --- print_findings: remapped diagnostics, and the raw dump on a surprise ---
#
# The printer runs only after a klt leg exited 3. It must name the tracked
# record (and for scan the source line = part offset + part line - 1), pass a
# single-document record through unchanged, and dump klt's raw report when
# the schema_version or the total is not what it expects.

pf="$tmp/pf"
mkdir -p "$pf"
printf '{"%s": {"path": "data/leaky.json", "offset": 4}}' "$pf/data__leaky.json.doc2.json" > "$pf/mapping.json"
printf '{}' > "$pf/empty-mapping.json"
printf '%s' '{"schema_version": 1, "leak_count": 2, "files": [
  {"file": "data/one.json", "leaks": [{"kind": "home-path", "match": "/home/u/a\",", "line": 3}]},
  {"file": "'"$pf"'/data__leaky.json.doc2.json",
   "leaks": [{"kind": "home-path", "match": "/home/u/b\",", "line": 2}]}]}' > "$pf/scan.json"
printf '%s' '{"schema_version": 1, "finding_count": 1, "files": [
  {"file": "'"$pf"'/data__leaky.json.doc2.json",
   "findings": [{"field": "deck", "match": "/tmp/venv/asap7.drc"}]}]}' > "$pf/lint.json"
printf '%s' '{"schema_version": 2, "finding_count": 0, "files": []}' > "$pf/schema2.json"
printf '%s' '{"schema_version": 1, "finding_count": 2, "files": [
  {"file": "data/one.json", "findings": [{"field": "a", "match": "/tmp/a"}]}]}' > "$pf/short.json"

# expect_line DESC REPORT KIND MAPPING WANT_LINE -- print_findings KIND over
# REPORT with MAPPING lists WANT_LINE on stderr and exits 0: the printer
# carries no verdict, the caller fails unconditionally after it.
expect_line() {
    local desc="$1" report="$2" kind="$3" mapping="$4" want="$5" rc=0
    print_findings "$kind" "$report" "$mapping" > "$pf/out" 2> "$pf/err" || rc=$?
    assert_eq "$desc: printer exits 0 (no verdict of its own)" "$rc" "0"
    if grep -qF -- "$want" "$pf/err"; then
        ok "$desc: reports '$want'"
    else
        not_ok "$desc: did not report '$want': $(cat "$pf/err")"
    fi
}

expect_line "scan leak in document two of a split stream" "$pf/scan.json" scan "$pf/mapping.json" \
    "  data/leaky.json:5 :: home-path = /home/u/b\","
expect_line "scan leak in a single-document record passes through" "$pf/scan.json" scan "$pf/mapping.json" \
    "  data/one.json:3 :: home-path = /home/u/a\","
expect_line "lint finding in document two of a split stream" "$pf/lint.json" lint-envelope "$pf/mapping.json" \
    "  data/leaky.json :: deck = /tmp/venv/asap7.drc"
expect_line "a split part absent from the mapping is named as klt named it" "$pf/lint.json" lint-envelope "$pf/empty-mapping.json" \
    "  $pf/data__leaky.json.doc2.json :: deck = /tmp/venv/asap7.drc"

rc=0
print_findings lint-envelope "$pf/schema2.json" "$pf/mapping.json" > "$pf/out" 2> "$pf/err" || rc=$?
assert_eq "printer exits 3 on a report whose schema_version is not 1" "$rc" "3"
if grep -qF "schema_version 2" "$pf/err" && grep -qF "dumping klt's raw report" "$pf/err" \
    && grep -qF '"schema_version": 2' "$pf/err"; then
    ok "printer dumps the raw report on a schema surprise"
else
    not_ok "printer did not dump the raw report on a schema surprise: $(cat "$pf/err")"
fi

rc=0
print_findings lint-envelope "$pf/short.json" "$pf/mapping.json" > "$pf/out" 2> "$pf/err" || rc=$?
assert_eq "printer exits 0 after an accounting mismatch (still no verdict)" "$rc" "0"
if grep -qF "  data/one.json :: a = /tmp/a" "$pf/err" \
    && grep -qF "accounting mismatch: klt reported 2 finding(s), the printer listed 1" "$pf/err" \
    && grep -qF "dumping klt's raw report" "$pf/err"; then
    ok "printer lists what it found and dumps the raw report on an accounting mismatch"
else
    not_ok "printer did not report the accounting mismatch: $(cat "$pf/err")"
fi
if [ -s "$pf/out" ]; then
    not_ok "printer wrote to stdout (findings belong on stderr beside the failure)"
else
    ok "printer writes nothing to stdout"
fi

# --- --changed: exact slices handed to klt, and the fail-closed splitter leg -
#
# A throwaway git repo whose verification/ is the real gate (its
# BASH_SOURCE-relative cd targets the fixture repo) and an exported klt
# function stub shaped like klt 0.10.12's env-provenance reports: it logs
# every input file's exact bytes, reports each unallowed absolute string
# value as a lint-envelope finding and each /home line as a scan leak (the
# line is 1-based within the file klt was handed), and exits 3 when it
# reported anything. KLT_STUB_SKIP_LINT=1 returns a clean lint verdict so a
# test can reach the scan leg, which the real lint would reach first.

repo="$tmp/repo"
git init -q -b main "$repo"
mkdir -p "$repo/verification" "$repo/data"
cp "$gate" "$repo/verification/check-records-json.sh"

klt() {
    python3 - "$@" <<'STUB'
import json
import os
import re
import sys

args = sys.argv[1:]
scan = args[1] == "scan"
allowed = [args[i + 1] for i, a in enumerate(args) if a == "--allow-prefix"]
files = [a for a in args if os.path.isfile(a)]

with open(os.environ["KLT_STUB_LOG"], "a", encoding="utf-8") as out:
    for a in files:
        with open(a, "rb") as fh:
            out.write("file\t%s\t%s\n" % (a, fh.read().hex()))

items = "leaks" if scan else "findings"
report = {"schema_version": 1, "files": []}
for a in files:
    if not scan and os.environ.get("KLT_STUB_SKIP_LINT"):
        break
    with open(a, encoding="utf-8") as fh:
        text = fh.read()
    entry = {"file": a, items: []}
    if scan:
        for i, line in enumerate(text.split("\n"), 1):
            m = re.search(r"/home/\S+", line)
            if m:
                entry["leaks"].append({"kind": "home-path", "match": m.group(0), "line": i})
    else:
        for field, m in re.findall(r'"([^"]+)"\s*:\s*"(/[^"]*)"', text):
            if not any(m.startswith(p) for p in allowed):
                entry["findings"].append({"field": field, "match": m})
    report["files"].append(entry)
count = sum(len(e[items]) for e in report["files"])
report["leak_count" if scan else "finding_count"] = count
print(json.dumps(report))
sys.exit(3 if count else 0)
STUB
}
export -f klt

echo "# fixture" > "$repo/README.md"
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm base
base="$(git -C "$repo" rev-parse HEAD)"

python3 - "$repo" <<'PY'
import os
import sys

data = os.path.join(sys.argv[1], "data")
with open(os.path.join(data, "one.json"), "wb") as fh:
    fh.write(b'{"single": true}\n')
with open(os.path.join(data, "stream.json"), "wb") as fh:
    fh.write(b'{\r\n  "value": 1\r\n}\r\n{}\r\n')
PY
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm records

# Passing case: a changed single-document record plus a changed
# multi-document stream, both clean.
stublog="$tmp/klt-stub.log"
: > "$stublog"
rc=0
( cd "$repo" && KLT_STUB_LOG="$stublog" \
    bash verification/check-records-json.sh --changed --base "$base" ) \
    > "$tmp/chg.out" 2> "$tmp/chg.err" || rc=$?
assert_eq "--changed exits 0 on a clean changed set" "$rc" "0"
if grep -q "changed-record gate: PASS" "$tmp/chg.out"; then
    ok "--changed reports PASS over the split records"
else
    not_ok "--changed did not report PASS: $(cat "$tmp/chg.out" "$tmp/chg.err")"
fi

# stub_hex NEEDLE -> hex of the bytes klt received for the one logged input
# whose path contains NEEDLE (the log line is "file\t<path>\t<hex>"; part
# paths arrive as <workdir>/<flattened-record>.docN.json).
stub_hex() {
    grep -F "$1" "$stublog" | head -n 1 | cut -f3
}

assert_eq "klt receives the single-document record byte-for-byte" \
    "$(stub_hex "data/one.json")" "$(hex_of "$expect/one.bin")"
assert_eq "klt receives the #308 doc 1 slice byte-for-byte (18 bytes)" \
    "$(stub_hex "/data__stream.json.doc1.json")" "$(hex_of "$expect/crlf308.doc1.bin")"
assert_eq "klt receives the #308 doc 2 slice byte-for-byte (2 bytes)" \
    "$(stub_hex "/data__stream.json.doc2.json")" "$(hex_of "$expect/crlf308.doc2.bin")"

# Range shape (#403): the empty-range guard is about a range that names NO
# file. A range that only deletes files names files, so it is a computed
# empty changed-record list -- the loud pass, exit 0, and klt never invoked
# (a deleted path is not on disk to hand to it). The guard itself must stay:
# a range with no diff at all still fails. The deletion removes a plain file
# and a tracked record alike.
del_base="$(git -C "$repo" rev-parse HEAD)"
git -C "$repo" rm -q README.md data/one.json
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm deletion-only

: > "$stublog"
rc=0
( cd "$repo" && KLT_STUB_LOG="$stublog" \
    bash verification/check-records-json.sh --changed --base "$del_base" ) \
    > "$tmp/del.out" 2> "$tmp/del.err" || rc=$?
assert_eq "--changed exits 0 on a deletion-only range" "$rc" "0"
if grep -q "0 of them added or changed" "$tmp/del.out" \
    && grep -q "nothing to gate forward" "$tmp/del.out"; then
    ok "--changed reports a deletion-only range as a computed empty changed-record list"
else
    not_ok "--changed did not report the loud pass for a deletion-only range: $(cat "$tmp/del.out" "$tmp/del.err")"
fi
if [ -s "$stublog" ]; then
    not_ok "klt was invoked for a deletion-only range: $(cut -f2 "$stublog" | tr '\n' ' ')"
else
    ok "klt is never invoked for a deletion-only range"
fi

rc=0
( cd "$repo" && KLT_STUB_LOG="$stublog" \
    bash verification/check-records-json.sh --changed --base HEAD ) \
    > "$tmp/empty.out" 2> "$tmp/empty.err" || rc=$?
assert_eq "--changed exits 1 on a truly empty range (base == HEAD)" "$rc" "1"
if grep -q "names no file" "$tmp/empty.err" \
    && grep -q "cannot be computed (empty range)" "$tmp/empty.err"; then
    ok "--changed keeps the empty-range guard (cannot be computed)"
else
    not_ok "--changed did not cite the empty-range guard: $(cat "$tmp/empty.err")"
fi

# A deletion beside an added record: the addition is still gated (klt
# receives its slices) and the deleted path never reaches klt.
: > "$stublog"
rc=0
( cd "$repo" && KLT_STUB_LOG="$stublog" \
    bash verification/check-records-json.sh --changed --base "$base" ) \
    > "$tmp/mix.out" 2> "$tmp/mix.err" || rc=$?
assert_eq "--changed exits 0 when a range deletes a file and adds a record" "$rc" "0"
if grep -q "changed-record gate: PASS" "$tmp/mix.out"; then
    ok "--changed reports PASS over the record added beside a deletion"
else
    not_ok "--changed did not report PASS beside a deletion: $(cat "$tmp/mix.out" "$tmp/mix.err")"
fi
if grep -qF "README.md" "$stublog"; then
    not_ok "klt received the deleted path README.md beside an added record"
else
    ok "klt never receives a deleted path beside an added record"
fi
if grep -qF "/data__stream.json.doc1.json" "$stublog"; then
    ok "klt still receives the record added beside a deletion"
else
    not_ok "klt did not receive the record added beside a deletion: $(cut -f2 "$stublog" | tr '\n' ' ')"
fi

# Failing case: a non-zero splitter exit must fail --changed closed rather
# than pass with no parts. The gate resolves its workdir with mktemp -d
# between the whole-set validate_stream and split_stream, so an exported
# mktemp function in the negative-case subshell corrupts the changed stream
# record at exactly that point -- no test-only hook in the gate itself.
rc=0
(
    cd "$repo" || exit 1
    # shellcheck disable=SC2317  # invoked via export -f in the child bash process
    mktemp() {
        local out
        out="$(command mktemp "$@")" || return $?
        printf '{"trailing": ' >> "$STREAM_CORRUPT_TARGET"
        printf '%s\n' "$out"
    }
    export -f mktemp
    STREAM_CORRUPT_TARGET="$repo/data/stream.json" KLT_STUB_LOG="$stublog" \
        bash verification/check-records-json.sh --changed --base "$base"
) > "$tmp/chg2.out" 2> "$tmp/chg2.err" || rc=$?
assert_eq "--changed exits 1 when the splitter fails" "$rc" "1"
if grep -q "the stream splitter failed" "$tmp/chg2.err"; then
    ok "--changed cites 'the stream splitter failed' on stderr"
else
    not_ok "--changed failed without citing the splitter: $(cat "$tmp/chg2.err")"
fi

# --- --changed: exit 3 is fatal and findings name the tracked record (#438) ---
#
# The decision-0012 deck exception is gone, so there is no post-filter: any
# finding on a changed record fails the gate. What must survive is the
# diagnostic: a finding in document two of a changed stream names the tracked
# record (and for scan the source line), not the temp part the gate deleted.

# changed_gate DESC WANT_LINE BASE ENV_ASSIGNMENTS... -- run the gate in the
# fixture repo with the klt stub; assert exit 1, WANT_LINE on stderr and no
# deleted split part named there.
changed_gate() {
    local desc="$1" want="$2" base="$3"
    shift 3
    : > "$stublog"
    rc=0
    ( cd "$repo" && env KLT_STUB_LOG="$stublog" "$@" \
        bash verification/check-records-json.sh --changed --base "$base" ) \
        > "$tmp/gate.out" 2> "$tmp/gate.err" || rc=$?
    assert_eq "$desc: exits 1" "$rc" "1"
    if grep -qF -- "$want" "$tmp/gate.err"; then
        ok "$desc: names '$want'"
    else
        not_ok "$desc: did not name '$want': $(cat "$tmp/gate.err")"
    fi
    if grep -q "doc2.json" "$tmp/gate.err"; then
        not_ok "$desc: stderr names the deleted split part: $(grep doc2 "$tmp/gate.err")"
    else
        ok "$desc: stderr never names the deleted split part"
    fi
    if grep -qF -- "--portable-paths" "$tmp/gate.err"; then
        ok "$desc: the failure points at --portable-paths"
    else
        not_ok "$desc: the failure does not mention --portable-paths: $(tail -n 1 "$tmp/gate.err")"
    fi
}

# The splitter-failure case above corrupted data/stream.json in the working
# tree without committing it; put it back so the next ranges gate only what
# they add.
git -C "$repo" checkout -q -- data/stream.json
retire_base="$(git -C "$repo" rev-parse HEAD)"

# A two-document stream whose second document carries an absolute path on
# its second line (line 5 of the record, line 2 of the part).
python3 - "$repo" <<'PY'
import os
import sys

data = os.path.join(sys.argv[1], "data")
with open(os.path.join(data, "leaky.json"), "wb") as fh:
    fh.write(b'{\n  "ok": 1\n}\n{\n  "scratch": "/tmp/run/x"\n}\n')
PY
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm leaky-stream
changed_gate "a path finding in document two of a changed stream" \
    "  data/leaky.json :: scratch = /tmp/run/x" "$retire_base"

# The one case the retired exception admitted: a changed *.envelope.json
# whose top-level deck is the absolute path the envelope itself declares.
# It passed under the old gate; it must fail now.
leaky_base="$(git -C "$repo" rev-parse HEAD)"
python3 - "$repo" <<'PY'
import os
import sys

data = os.path.join(sys.argv[1], "data")
with open(os.path.join(data, "cell.envelope.json"), "wb") as fh:
    fh.write(b'{\n  "deck": "/tmp/venv/lib/python3.13/site-packages/klayout_tools/decks/asap7.drc",\n'
             b'  "status": "clean"\n}\n')
PY
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm absolute-deck
changed_gate "a changed envelope with an absolute top-level deck" \
    "  data/cell.envelope.json :: deck = /tmp/venv/lib/python3.13/site-packages/klayout_tools/decks/asap7.drc" \
    "$leaky_base"

# The scan leg: lint is clean (the stub is told to skip it), scan reports the
# home path at line 2 of the doc-2 part, and the gate names line 5 of the
# record (part offset 4 + 2 - 1). Its failure text cites the content hash,
# not --portable-paths, so only the exit, the line and the part are asserted.
home_base="$(git -C "$repo" rev-parse HEAD)"
python3 - "$repo" <<'PY'
import os
import sys

data = os.path.join(sys.argv[1], "data")
with open(os.path.join(data, "leaky.json"), "wb") as fh:
    fh.write(b'{\n  "ok": 1\n}\n{\n  "scratch": "/home/ubuntu/run/x"\n}\n')
PY
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.com commit -qm home-leak
: > "$stublog"
rc=0
( cd "$repo" && env KLT_STUB_LOG="$stublog" KLT_STUB_SKIP_LINT=1 \
    bash verification/check-records-json.sh --changed --base "$home_base" ) \
    > "$tmp/gate.out" 2> "$tmp/gate.err" || rc=$?
assert_eq "a home path in document two of a changed stream, scan leg: exits 1" "$rc" "1"
want="  data/leaky.json:5 :: home-path = /home/ubuntu/run/x\""
if grep -qF -- "$want" "$tmp/gate.err"; then
    ok "scan leg names the record line: '$want'"
else
    not_ok "scan leg did not name the record line '$want': $(cat "$tmp/gate.err")"
fi
if grep -q "doc2.json" "$tmp/gate.err"; then
    not_ok "scan leg stderr names the deleted split part: $(grep doc2 "$tmp/gate.err")"
else
    ok "scan leg stderr never names the deleted split part"
fi

echo "----"
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
