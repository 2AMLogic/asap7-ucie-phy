"""Gate stored evidence, stage broker-verified inputs, and check the six-stream binding."""

import argparse
import gzip
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from functools import cache
from pathlib import Path

from klayout_tools.artifact_verify import entry_problems

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "layout"))
sys.path.insert(0, str(ROOT / "design"))
import lambdapdk
from layout_store import (
    COLUMN,
    LAYOUTS,
    SLICE,
    STORE,
    STREAMS,
    entries,
    require,
    revisions,
    sha256,
    unique_keys,
)

REPO = "2AMLogic/asap7-ucie-phy"
BLOCK = "manifests/asap7-ucie-phy.json"
VERDICT = "manifests/asap7-ucie-phy.signoff.json"
MAX_BYTES = 5_000_000


def read(path):
    return json.loads(Path(path).read_bytes())


def validate(path, active):
    """Check the klt schema plus this block's narrower naming and summary contract."""
    objects = entries(path)
    summary = str(Path(path).with_name("summary.json"))
    record = json.loads(Path(summary).read_bytes(), object_pairs_hook=unique_keys)
    require(summary in objects, f"{path}: missing {summary}")
    require(re.fullmatch("[0-9a-f]{40}", record["design_revision"]), "expected a design commit")
    for field in ("command", "checks", "klt", "klayout"):
        require(isinstance(record[field], str) and record[field].strip(), f"{summary}: missing {field}")
    require(re.fullmatch("[0-9a-f]{64}", record["lambdapdk_sha256"]), "missing PDK pin")
    require(isinstance(record["release_assets"], dict)
            and record["release_assets"].keys() == LAYOUTS.intersection(objects),
            f"{summary}: missing or extra release assets")
    if active:
        for tool in ("klt", "klayout"):
            require(record[tool] == Path(f".github/{tool}-version").read_text().strip(),
                    f"{summary}: stale {tool} pin")
        require(record["lambdapdk_sha256"] == lambdapdk.SHA256, f"{summary}: stale PDK pin")

    for name, obj in objects.items():
        errors = entry_problems(obj)
        require(not errors, f"{path}: {name}: {errors}")
        require(obj["kind"] == "evidence" and obj["producer"]["loom.repo"] == REPO
                and obj["producer"]["commit"] == record["design_revision"], f"{name}: wrong producer")
        key = obj["uri"]
        require(re.fullmatch(r"artifact:evidence/2AMLogic__asap7-ucie-phy/(?:[A-Za-z0-9_-]+/)*[a-f0-9]{64}", key),
                f"{name}: invalid evidence key")
        media = "application/json"
        if name in LAYOUTS:
            media = "application/octet-stream"
        elif name != summary:
            require(re.fullmatch(r"(?:evidence|verification|sta|sim|layout/pnr)/[\w./-]+\.(?:report|envelope)\.json", name)
                    and str(Path(name)) == name and ".." not in Path(name).parts, f"invalid report name: {name}")
        require(obj["media_type"] == media, f"{name}: expected {media}")
    data = Path(summary).read_bytes()
    require(objects[summary]["sha256"] == sha256(data) and objects[summary]["size"] == len(data),
            f"{summary}: digest or size mismatch")
    return objects


def audit(base):
    """Inspect index blobs, even if checkout files are absent, dirty or renamed."""
    paths = revisions()
    stored = {}
    for path in paths:
        for name, obj in validate(path, path == paths[-1]).items():
            exception = name if name == str(Path(path).with_name("summary.json")) else None
            digest = obj["sha256"]
            require(stored.setdefault(digest, exception) == exception, f"ambiguous summary: {name}")

    def changed(filters):
        return set(subprocess.check_output([
            "git", "diff", "--cached", "--no-renames", "--name-only", "-z",
            f"--diff-filter={filters}", base, "--",
        ]).split(b"\0")[:-1])

    # Lower-case diff filters exclude the named status. Even a rename must
    # show up as a deletion, never a way to edit an older revision.
    prefix = (STORE + "/").encode()
    for name in changed("a"):
        require(not name.startswith(prefix), f"artifact history is append-only: {name!r}")
    new = changed("d")
    # Release and broker verification run on the active snapshot. No other
    # revision may enter history in the same change or be backfilled later.
    added = {name for name in new if name.startswith(prefix)}
    if added:
        latest = Path(paths[-1])
        require(added == {str(latest).encode(), str(latest.with_name("summary.json")).encode()},
                "only the latest revision may be added, one complete revision per change")
    index = subprocess.check_output(["git", "ls-files", "--stage", "-z"])
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        for row in index.split(b"\0")[:-1]:
            fields, raw = row.split(b"\t", 1)
            mode, oid, stage = fields.split()
            if mode == b"160000" or (not stored and raw not in new):
                continue
            git.stdin.write(oid + b"\n")
            git.stdin.flush()
            _, kind, size = git.stdout.readline().split()
            require(stage == b"0" and kind == b"blob", f"unexpected index entry: {raw!r}")
            data = git.stdout.read(int(size))
            require(git.stdout.read(1) == b"\n", f"cannot read {raw!r}")
            if raw in new:
                require(len(data) <= MAX_BYTES, f"new blob exceeds 5 MB: {raw!r}")
                require(not data.startswith(b"version https://git-lfs.github.com/spec/"), f"LFS pointer: {raw!r}")
            if stored:
                name = raw.decode(errors="surrogateescape")
                if name.startswith(STORE + "/"):
                    require(mode == b"100644" and data == Path(name).read_bytes(), f"dirty metadata: {name}")
                digest = sha256(data)
                require(digest not in stored or stored[digest] == name, f"tracked copy of stored bytes: {name}")
        git.stdin.close()
        require(git.wait() == 0, "could not inspect Git blobs")


def check_release(path, objects, download=urllib.request.urlopen):
    """A public download is checked independently of store custody."""
    links = read(Path(path).with_name("summary.json"))["release_assets"]
    readme = Path("README.md").read_text().splitlines()
    for name, url in links.items():
        prefix = f"https://github.com/{REPO}/releases/download/"
        require(re.fullmatch(re.escape(prefix) + r"[\w.-]+/" + re.escape(Path(name).name) + r"(\.gz)?", url),
                f"{name}: expected a GitHub release asset")
        entry = objects[name]
        require(any(f"]({url})" in line and entry["sha256"] in line for line in readme),
                f"{name}: missing README link or SHA-256")
        with download(url, timeout=90) as response:
            stream = gzip.GzipFile(fileobj=response) if url.endswith(".gz") else response
            data = stream.read(entry["size"] + 1)
        require(len(data) == entry["size"] and sha256(data) == entry["sha256"],
                f"{name}: release download differs from the manifest")


def fetch(path, objects):
    """Require a live broker read even on a warm worker. No recorded or local fallback."""
    print(f"Fresh broker verification of {path}", flush=True)
    report = json.loads(subprocess.check_output(["klt", "artifact", "verify", path, "--format", "json"]))
    expected = [{**{k: obj[k] for k in ("name", "sha256", "size")}, "status": "ok"}
                for obj in objects.values()]
    require(report == {"schema_version": 1, "manifest": path, "status": "ok", "entries": expected,
                       "entry_count": len(expected), "failed_count": 0}, f"{path}: incomplete broker verification")
    for result in report["entries"]:
        print(f"broker verify: {result['status']} {result['sha256']} {result['name']}", flush=True)
    # Fetch into an empty directory so get --all cannot reuse existing local bytes.
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["klt", "artifact", "get", path, "--all", "-o", tmp], check=True)
        for name, obj in objects.items():
            data = (Path(tmp) / name).read_bytes()
            require(sha256(data) == obj["sha256"] and len(data) == obj["size"], f"bad fetch: {name}")
            # Native item 2 reads the literal URI. Physical checks use the original path.
            destinations = [name, obj["uri"]] if name in LAYOUTS else [name]
            for dest in destinations:
                target = Path(dest)
                require(target.resolve() == ROOT / dest, f"refusing symlink: {dest}")
                if target.exists():
                    require(target.read_bytes() == data, f"stale input at {dest}")
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as out:
                        out.write(data)


def item2_command(objects):
    argv = ["klt", "signoff", "--attest", "2"]
    for name in STREAMS:
        argv.extend(["--input", objects[name]["uri"] if name in objects else name])
    return argv


def files(citation):
    if isinstance(citation, list):
        for part in citation:
            yield from files(part)
    elif isinstance(citation, dict) and "file" in citation:
        yield citation["file"]


def check_physical(evidence, checks, hashes):
    """Bind each citation to its role and partition, even when rows share a report."""
    erc = set()

    @cache
    def binding(name):
        report = read(name)
        source = report["provenance"]["input"]
        if name.startswith("layout/pnr/") and source["role"] == "netlist":
            return "pnr", report["hdl_toplevel"]
        stream = report.get("layout", report.get("file"))
        require(source["role"] == "layout" and stream["scope"] == "repo"
                and stream["path"] in hashes and hashes[stream["path"]] == source["content_hash"],
                f"{name}: physical report differs from the attested stream")
        if "layout" in report:
            require(report["mismatches_omitted"] is False and len(report["mismatches"]) == report["mismatch_count"],
                    f"{name}: need a full cited LVS report")
            return "lvs", stream["path"]
        if "erc_status" in report:
            erc.add(name)
            return "erc", stream["path"]
        return "drc", stream["path"]

    def inputs(citation):
        return frozenset(binding(name) for name in files(citation))

    require(inputs(evidence["4.digital"]) == {("lvs", SLICE)}, "4.digital requires routed slice LVS")
    require(inputs(evidence["11.digital"]) == {("erc", COLUMN), ("pnr", "slice"), ("lvs", SLICE)},
            "11.digital requires column ERC, slice P&R and routed slice LVS")
    cells = set(STREAMS) - LAYOUTS
    require(inputs(evidence["4.analog"]) == {("lvs", cell) for cell in cells},
            "4.analog requires LVS for each drawn cell")
    require({inputs(pair) for pair in evidence["11.analog"]}
            == {frozenset({("erc", cell), ("lvs", cell)}) for cell in cells},
            "11.analog requires paired ERC and LVS for each drawn cell")
    for key, value in evidence.items():
        if key.split(".")[0] == "3":
            require(all(kind == "drc" for kind, _ in inputs(value)), f"{key} requires DRC reports")
    drc = {binding(name) for name in checks
           if name.startswith("verification/drc/") and name.endswith(".envelope.json")}
    require(drc == {("drc", stream) for stream in STREAMS}, "item 8 requires DRC for each attested stream")
    for name in sorted(erc):
        subprocess.run(["klt", "erc", "--check", name], check=True)


def check_bindings(objects):
    evidence = read(BLOCK)["evidence"]
    citation = evidence["2.analog"]
    require(citation == evidence["2.digital"], "item 2 must cite the same six streams on both partitions")
    envelope = citation["file"]
    inventory = read(read(evidence["8"]["file"])["source"])
    checks = inventory["envelope_checks"]
    command = [*item2_command(objects), "--check", envelope]
    require(checks[envelope]["argv"] == command, "item 8 does not replay the selected six streams")
    subprocess.run(command, check=True)
    hashes = {name: "sha256:" + sha256(Path(name).read_bytes()) for name in STREAMS}
    for name in LAYOUTS.intersection(objects):
        require(hashes[name] == "sha256:" + objects[name]["sha256"], f"stale {name}")
    attested = read(envelope)
    require(attested["status"] == "pass" and attested["attestation"]["passed_count"] == 18
            and attested["attestation"]["check_count"] == 18, "item 2 requires 18/18 checks")
    companion = read(Path("attest") / Path(envelope).name)
    require(companion["streams"] == [{"path": name, "sha256": digest} for name, digest in hashes.items()]
            and companion["envelope"]["file"] == envelope
            and companion["envelope"]["command"] == item2_command(objects),
            "companion inventory differs from the selected streams")

    # Cross-check by original name as well as membership in klt's set of layout digests.
    cited = {name for value in evidence.values() for name in files(value)}
    for name in objects:
        if name not in LAYOUTS and not name.startswith(STORE + "/"):
            require(name in cited or name in checks, f"uncited stored report: {name}")
    check_physical(evidence, checks, hashes)
    subprocess.run(["python3", "-I", "layout/assemble_column.py", "--check"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["audit", "release", "fetch", "item2-argv", "check"])
    parser.add_argument("--base")
    args = parser.parse_args()
    require(Path.cwd() == ROOT, "run from the repository root")
    if args.action == "audit":
        require(args.base, "audit requires --base")
        audit(args.base)
        return 0
    paths = revisions()
    objects = validate(paths[-1], True) if paths else {}
    if args.action == "item2-argv":
        print(json.dumps(item2_command(objects)))
    elif args.action == "release":
        if paths:
            check_release(paths[-1], objects)
    else:
        if paths:
            fetch(paths[-1], objects)
        if args.action == "check":
            grade = ["klt", "signoff", "--manifest", BLOCK, "--check", VERDICT]
            if paths:
                grade.extend(["--artifact-manifest", paths[-1]])
            rc = subprocess.run(grade, check=False).returncode
            if rc:
                return rc
            for item in (2, 8):
                rows = [row for row in read(VERDICT)["items"] if row["id"] == item]
                require(sorted(row["partition"] for row in rows if row["status"] == "met") == ["analog", "digital"],
                        f"item {item} must be met on both partitions")
            check_bindings(objects)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(f"artifact check failed: {error}")
