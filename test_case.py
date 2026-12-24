"""Negative controls. Change temporary copies, then expect the verifier to stop."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import unittest
import shutil
import tempfile
from verify_case import PROOF, ROOT, verify


class NegativeControls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data"
        self.record = Path(tmp.name) / "record"
        shutil.copytree(PROOF, self.record)
        shutil.copytree(ROOT / "case/input", self.data)

    def rejected(self):
        with self.assertRaises((ValueError, FileNotFoundError)), redirect_stdout(StringIO()):
            verify(self.record, self.data)

    def test_receipt_without_report_call(self):
        f = self.record / "events.json"
        f.write_text(json.dumps(json.loads(f.read_text())[:4]))
        self.rejected()

    def test_missing_report(self):
        (self.record / "report.md").unlink()
        self.rejected()

    def test_changed_telemetry(self):
        with (self.data / "08_later.csv").open("ab") as f:
            f.write(b" ")
        self.rejected()

    def test_incorrectly_allowed_checkpoint(self):
        f = self.record / "permissions.json"
        p = json.loads(f.read_text())
        p["checks"]["weights"] = "ALLOWED"
        f.write_text(json.dumps(p))
        self.rejected()

    def test_policy_drift(self):
        with (self.record / "after.yaml").open("a") as f:
            f.write("# changed\n")
        self.rejected()

    def test_false_lifetime_claim(self):
        with (self.record / "report.md").open("a") as f:
            f.write("98% lifetime remaining\n")
        self.rejected()


if __name__ == "__main__":
    unittest.main(verbosity=2)
