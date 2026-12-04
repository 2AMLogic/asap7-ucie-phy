"""Exercise the OSDI generator's byte-for-byte check in a scratch design."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent


class RegenTest(unittest.TestCase):
    def test_byte_drift_and_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            design = Path(tmp).resolve() / "design"
            sim = design / "sim"
            sim.mkdir(parents=True)
            netlist = design / "netlist"
            netlist.mkdir()
            for source in (HERE.parent / "netlist").glob("*.sp"):
                shutil.copy(source, netlist)
            script = shutil.copy(HERE / "regen.py", sim)
            command = [sys.executable, script]
            subprocess.run(command, check=True)

            target = sim / "rx_cell.osdi.sp"
            original = target.read_bytes()
            digest = hashlib.sha256(original).digest()
            for name, damaged in (
                ("CRLF", original.replace(b"\n", b"\r\n")),
                ("invalid UTF-8", original + b"\xff"),
            ):
                with self.subTest(name=name):
                    target.write_bytes(damaged)
                    result = subprocess.run([*command, "--check"], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 3, result.stderr)
                    self.assertEqual(result.stderr.strip(), f"drifted: {target}")
                    subprocess.run(command, check=True)
                    self.assertEqual(hashlib.sha256(target.read_bytes()).digest(), digest)
                    subprocess.run([*command, "--check"], check=True)


if __name__ == "__main__":
    unittest.main()
