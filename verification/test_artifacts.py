"""Exercise production klt commands against disposable revisions and a loopback store."""

import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Freeze the control so the matrix remains usable after the first stored route ships.
CONTROL = "3e59f61793bc87af8d7b257d523a61ff78da1ee2"
PREVIOUS_ROUTE = "5bf1ce0c6717b53b69ea89be5ea76a48bfdc5b57"
LVS = "evidence/item4-lvs/slice_routed.r23.report.json"
REV = Path("evidence/artifacts/r1")
MANIFEST = str(REV / "manifest.json")
SUMMARY = str(REV / "summary.json")
GATE = ["python3", "-I", "verification/check_artifacts.py"]
AUDIT = [*GATE, "audit", "--base", CONTROL]
ASSEMBLE = ["python3", "-I", "layout/assemble_column.py"]
INVENTORY = "manifests/attest/item8.json"
ITEM8 = ["klt", "signoff", "--attest", "8", "--inventory", INVENTORY]


class Broker(BaseHTTPRequestHandler):
    """The store and broker share one ephemeral port. Only test data goes over the wire."""

    def log_message(self, *args):
        pass

    def send(self, data):
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = f"evidence/{body['repo'].replace('/', '__')}/{body['sha256']}"
        data = self.server.blobs.get(key)
        response = {"key": key, "exists": data is not None, "size": len(data) if data else None}
        if self.path == "/v1/get" and self.server.wrong_key:
            response["key"] = "evidence/wrong__repo/" + body["sha256"]
        response["url"] = f"http://127.0.0.1:{self.server.server_port}/{key}"
        self.send(json.dumps(response).encode())

    def do_PUT(self):
        self.server.blobs[self.path[1:]] = self.rfile.read(int(self.headers["Content-Length"]))
        self.send(b"")

    def do_GET(self):
        key = self.path[1:]
        if key not in self.server.blobs:
            return self.send_error(404)
        self.send(self.server.blobs[key])


def write(path, record):
    Path(path).write_text(json.dumps(record, indent=2) + "\n")


def change(data):
    return data[:-1] + bytes([data[-1] ^ 1])


def grades(record):
    return [(r["id"], r["partition"], r["status"], r["reason"]) for r in record["items"]]


def run(*args, fail=False):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    if (p.returncode != 0) != fail:
        raise AssertionError(f"unexpected exit {p.returncode}: {args}\n{p.stdout[:2000]}")
    return p.stdout


class Matrix(unittest.TestCase):
    def test_tracked(self):
        self.offline()
        run(*AUDIT)
        run(*GATE, "check")
        run(*ITEM8, "--check", "manifests/evidence/item8.json")

        evidence = gate.read(gate.BLOCK)["evidence"]
        checks = gate.read(INVENTORY)["envelope_checks"]
        hashes = {s["path"]: s["sha256"] for s in gate.read("attest/item2.r17.json")["streams"]}
        # All four analog reports of each kind remain present, but two pairs disagree.
        tx, rx, *_ = evidence["11.analog"]
        tx[1], rx[1] = rx[1], tx[1]
        with self.assertRaisesRegex(ValueError, "paired ERC and LVS"):
            gate.check_physical(evidence, checks, hashes)
        del checks["verification/drc/lane_column.r16.envelope.json"]
        with self.assertRaisesRegex(ValueError, "DRC for each attested stream"):
            gate.check_physical(gate.read(gate.BLOCK)["evidence"], checks, hashes)

    def test_slice(self):
        self.exercise([store.SLICE])

    def test_column(self):
        self.exercise([store.COLUMN])

    def test_new_slice(self):
        # Start with a different valid route and its assembled column in the store.
        path = Path(store.SLICE)
        path.write_bytes(subprocess.check_output(["git", "show", f"{PREVIOUS_ROUTE}:{store.SLICE}"]))
        run(*ASSEMBLE, "--new-slice")
        self.assertNotEqual(Path(store.COLUMN).read_bytes(), self.original[store.COLUMN])
        self.put_revision([store.SLICE, store.COLUMN])
        run("git", "update-index", "--force-remove", store.SLICE, store.COLUMN)
        run(*ASSEMBLE, "--check")
        run(*ASSEMBLE, "--check", "--new-slice", fail=True)
        path.write_bytes(self.original[store.SLICE])
        self.assertIn("stale", run(*ASSEMBLE, fail=True))
        self.assertIn("stale", run(*ASSEMBLE, "--check", fail=True))
        run(*ASSEMBLE, "--new-slice")
        self.assertEqual(Path(store.COLUMN).read_bytes(), self.original[store.COLUMN])
        self.assertIn("stale", run(*ASSEMBLE, "--check", fail=True))

    def test_revision_order(self):
        second = REV.with_name("r2")
        self.put_revision([LVS], second)
        run("git", "update-index", "--force-remove", LVS)
        run(*AUDIT)
        r2 = run("git", "write-tree").strip()
        self.put_revision([store.COLUMN])
        run("git", "update-index", "--force-remove", store.COLUMN)
        # The active r2 would hide the new column in either change range.
        for base in (r2, CONTROL):
            with self.subTest(base=base):
                self.assertIn("latest revision", run(*GATE, "audit", "--base", base, fail=True))
        # A single, higher-numbered addition to an existing history is valid.
        run("git", "update-index", "--force-remove", str(second / "manifest.json"), str(second / "summary.json"))
        r1 = run("git", "write-tree").strip()
        run("git", "add", str(second))
        run(*GATE, "audit", "--base", r1)

    def test_both_and_full_report(self):
        self.exercise([store.SLICE, store.COLUMN, LVS])
        self.negative_cases()

    def offline(self):
        import regen

        outputs = [self.original[store.SLICE], regen.ROUTED_DEF.read_bytes(), regen.ROUTED_SPEF.read_bytes(),
                   regen.ROUTED_NETLIST.read_bytes(), regen.ROUTED_SDF.read_bytes()]
        self.assertEqual(regen.check_outputs(*outputs), 0)
        for i in range(len(outputs)):
            altered = outputs.copy()
            altered[i] = change(outputs[i])
            with redirect_stderr(io.StringIO()):
                self.assertEqual(regen.check_outputs(*altered), 3)
        column = self.original[store.COLUMN]
        self.assertTrue(store.matches(regen.REPO / store.COLUMN, column))
        self.assertFalse(store.matches(regen.REPO / store.COLUMN, change(column)))

    def put_revision(self, names, rev=REV):
        rev.mkdir(parents=True)
        summary = str(rev / "summary.json")
        links = {name: f"https://github.com/{gate.REPO}/releases/download/test/{Path(name).name}"
                 + (".gz" if name == store.COLUMN else "") for name in names if name in store.LAYOUTS}
        write(summary, {
            "design_revision": CONTROL, "klt": "0.10.12", "klayout": "0.30.12",
            "lambdapdk_sha256": gate.lambdapdk.SHA256,
            "command": "python3 -I layout/pnr/regen.py && python3 -I layout/assemble_column.py",
            "checks": "fixture of r17, 18/18 layout checks, 34 pads, DRC violations",
            "release_assets": links,
        })
        for name in names + [summary]:
            media = "application/octet-stream" if name in store.LAYOUTS else "application/json"
            run("klt", "artifact", "put", name, "--repo", gate.REPO, "--media-type", media,
                "--manifest", str(rev / "manifest.json"))
        run("git", "add", str(rev))
        return links

    def exercise(self, names):
        control = gate.read(gate.VERDICT)
        links = self.put_revision(names)
        for name in names:
            Path(name).unlink()
        run("git", "add", "-u", "--", *names)
        run(*AUDIT)
        self.objects = store.selected()
        self.release(links)

        # The checkout has no GDS reference for a stored output and no broker access.
        url = os.environ.pop("KLT_ARTIFACT_BROKER")
        self.offline()
        run(*GATE, "fetch", fail=True)
        # KLayout drops the GDS library timestamp on import. Even a change
        # invisible in the assembled output must fail for either input source.
        altered = bytearray(self.original[store.SLICE])
        altered[11] ^= 1
        Path(store.SLICE).write_bytes(altered)
        self.assertIn("stale", run(*ASSEMBLE, "--check", fail=True))
        Path(store.SLICE).write_bytes(self.original[store.SLICE])
        run(*ASSEMBLE, "--check")
        if store.SLICE in names:
            Path(store.SLICE).unlink()
        os.environ["KLT_ARTIFACT_BROKER"] = url
        run(*GATE, "fetch")

        old, new = "item2.r17", "item2.r18"
        envelope = f"evidence/{new}.json"
        command = json.loads(run(*GATE, "item2-argv"))
        run(*command, "-o", envelope)
        companion = gate.read(f"attest/{old}.json")
        companion["envelope"].update(file=envelope, command=command)
        write(f"attest/{new}.json", companion)
        for path in map(Path, (INVENTORY, "verification/characterization-report.md")):
            path.write_text(path.read_text().replace(old, new))
        inventory = gate.read(INVENTORY)
        inventory["envelope_checks"][envelope]["argv"] = [*command, "--check", envelope]
        write(INVENTORY, inventory)
        block = gate.read(gate.BLOCK)
        item8 = block["evidence"]["8"]["file"]
        run(*ITEM8, "-o", item8)
        self.assertEqual(gate.read(item8)["attestation"]["passed_count"], 74)
        for key, path in (("2.analog", envelope), ("2.digital", envelope), ("8", item8)):
            block["evidence"][key] = {"file": path, "content_hash": gate.read(path)["provenance"]["input"]["content_hash"]}
        write(gate.BLOCK, block)
        run("git", "add", "attest", envelope, item8, INVENTORY, gate.BLOCK, "verification/characterization-report.md")
        self.grade = ["klt", "signoff", "--manifest", gate.BLOCK, "--artifact-manifest", MANIFEST, "--format", "json"]
        for name in names:
            if name in store.LAYOUTS:
                Path(self.objects[name]["uri"]).unlink()
                Path(name).unlink()
        # klt's grade command returns 3 while the block has unmet rows.
        verdict = json.loads(run(*self.grade, fail=True))
        self.assertEqual(grades(verdict), grades(control))
        for row in verdict["items"]:
            if row["id"] == 2:
                binding = row["citation"]["artifact_binding"]
                self.assertEqual(len(binding["members"]), 6)
                self.assertEqual(binding["attestation"]["passed_count"], 18)
        write(gate.VERDICT, verdict)
        if LVS in names:
            Path(LVS).unlink()
        run(*GATE, "check")
        run(*ITEM8, "--check", item8)

    def release(self, links):
        original = Path("README.md").read_text()
        assets = {}
        for name, url in links.items():
            data = self.original[name]
            assets[url] = gzip.compress(data) if url.endswith(".gz") else data
            with open("README.md", "a") as f:
                f.write(f"\n[{name}]({url}) SHA-256 {store.sha256(data)}\n")
        gate.check_release(MANIFEST, self.objects, lambda url, timeout: io.BytesIO(assets[url]))
        with self.assertRaisesRegex(ValueError, "release download"):
            gate.check_release(MANIFEST, self.objects, lambda url, timeout: io.BytesIO(
                gzip.compress(b"bad") if url.endswith(".gz") else b"bad"))
        Path("README.md").write_text(original)
        with self.assertRaisesRegex(ValueError, "README"):
            gate.check_release(MANIFEST, self.objects)

    def negative_cases(self):
        url = os.environ.pop("KLT_ARTIFACT_BROKER")
        run("klt", "artifact", "verify", MANIFEST, "--local")
        run(*GATE, "check", fail=True)
        os.environ["KLT_ARTIFACT_BROKER"] = url
        for name in (store.SLICE, store.COLUMN, LVS):
            key = self.objects[name]["uri"].removeprefix("artifact:")
            good = broker.blobs.pop(key)
            run(*GATE, "fetch", fail=True)
            broker.blobs[key] = change(good)
            run(*GATE, "fetch", fail=True)
            if name == store.COLUMN:
                rows = json.loads(run(*self.grade, fail=True))["items"]
                self.assertEqual([r["reason"] for r in rows if r["id"] == 2], ["artifact_unavailable"] * 2)
            broker.blobs[key] = good
        broker.wrong_key = True
        run(*GATE, "fetch", fail=True)
        broker.wrong_key = False

        envelope = Path(gate.read(gate.BLOCK)["evidence"]["2.digital"]["file"])
        saved = envelope.read_bytes()
        attestation = json.loads(saved)
        attestation["status"] = "fail"
        write(envelope, attestation)
        run(*GATE, "check", fail=True)
        envelope.write_bytes(saved)

        # The recorded verdict still matches even though a required replay fails.
        pad = Path("layout/pad_check_record.json")
        saved = pad.read_bytes()
        write(pad, {})
        run(*self.grade, "--check", gate.VERDICT)
        run(*ITEM8, "--check", "manifests/evidence/item8.json", fail=True)
        pad.write_bytes(saved)
        for name in (SUMMARY, LVS, store.SLICE):
            Path("renamed").write_bytes(Path(name).read_bytes())
            run("git", "add", "renamed")
            Path("renamed").unlink()  # The index alone suffices.
            run(*AUDIT, fail=True)
            run("git", "update-index", "--force-remove", "renamed")

        for field, value in (("name", "../escape"), ("media_type", ""), ("sha256", "0" * 64), ("kind", "log")):
            record = gate.read(MANIFEST)
            record["entries"][0][field] = value
            with self.subTest(field=field):
                original = Path(MANIFEST).read_bytes()
                write(MANIFEST, record)
                with self.assertRaises(ValueError):
                    gate.validate(MANIFEST, True)
                Path(MANIFEST).write_bytes(original)

        # Each substitute is valid evidence for an attested stream, but for
        # another partition. The original slice LVS is still cited by item 11.
        saved = Path(gate.BLOCK).read_bytes()
        verdict = Path(gate.VERDICT).read_bytes()
        for key in ("4.digital", "11.digital"):
            with self.subTest(key=key):
                block = json.loads(saved)
                evidence = block["evidence"]
                tx_erc, tx_lvs = evidence["11.analog"][0]
                evidence[key][0] = tx_lvs if key == "4.digital" else tx_erc
                write(gate.BLOCK, block)
                regenerated = json.loads(run(*self.grade, fail=True))
                self.assertEqual(grades(regenerated), grades(json.loads(verdict)))
                write(gate.VERDICT, regenerated)
                self.assertIn(f"{key} requires", run(*GATE, "check", fail=True))
        Path(gate.BLOCK).write_bytes(saved)
        Path(gate.VERDICT).write_bytes(verdict)

        report = gate.read(LVS)
        report["mismatches_omitted"] = True
        write(LVS, report)
        with self.assertRaisesRegex(ValueError, "full cited LVS"):
            gate.check_bindings(self.objects)
        report["mismatches_omitted"] = False
        report["provenance"]["input"]["content_hash"] = "sha256:" + self.objects[store.COLUMN]["sha256"]
        write(LVS, report)
        with self.assertRaisesRegex(ValueError, "physical report differs"):
            gate.check_bindings(self.objects)

        # The revision itself cannot be edited or removed in a later range.
        run("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
            "commit", "-q", "-m", "Add a stored revision")
        run("git", "update-index", "--force-remove", SUMMARY, MANIFEST)
        self.assertIn("append-only", run(*GATE, "audit", "--base", "HEAD", fail=True))


def fixture(case):
    global store, gate, broker
    sys.path[:0] = ["layout", "layout/pnr", "verification"]
    import check_artifacts as gate
    import layout_store as store
    Matrix.original = {name: Path(name).read_bytes() for name in store.LAYOUTS}
    with ThreadingHTTPServer(("127.0.0.1", 0), Broker) as broker:
        broker.blobs = {}
        broker.wrong_key = False
        os.environ["KLT_ARTIFACT_BROKER"] = f"http://127.0.0.1:{broker.server_port}"
        threading.Thread(target=broker.serve_forever, daemon=True).start()
        try:
            result = unittest.TextTestRunner(verbosity=2).run(Matrix(case))
        finally:
            broker.shutdown()
        return int(not result.wasSuccessful())


def main():
    for case in unittest.defaultTestLoader.getTestCaseNames(Matrix):
        with tempfile.TemporaryDirectory() as tmp:
            run("git", "clone", "--quiet", "--shared", "--no-checkout", str(ROOT), tmp)
            run("git", "-C", tmp, "checkout", "--quiet", "--detach", CONTROL)
            for name in ("verification/check_artifacts.py", "verification/test_artifacts.py",
                         "layout/layout_store.py", "layout/pnr/regen.py", "layout/assemble_column.py"):
                shutil.copyfile(ROOT / name, Path(tmp) / name)
            invoke = ("import sys; sys.path.insert(0, 'verification'); import test_artifacts; "
                      "sys.exit(test_artifacts.fixture(sys.argv[1]))")
            subprocess.run([sys.executable, "-I", "-c", invoke, case], cwd=tmp, check=True)


if __name__ == "__main__":
    main()
