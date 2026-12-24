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

    def edit(self, name, change):
        path = self.record / name
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_trainer_read_a_different_export(self):
        self.edit("trainer.json", lambda d: d.update(telemetry_sha256="wrong"))
        self.rejected()

    def test_agent_failed_after_receipt(self):
        self.edit("timeline.json", lambda d: d.update(agent_rc=1))
        self.rejected()

    def test_report_call_before_history(self):
        self.edit("events.json", lambda d: d[-1].update(at=d[0]["at"]))
        self.rejected()

    def test_stale_report_timestamp(self):
        self.edit("report.json", lambda d: d.update(created_utc="2001-01-01T00:00:00+00:00"))
        self.rejected()

    def test_wrong_report_contents(self):
        self.edit("report.json", lambda d: d["summary"].update(active_UE_rows=5))
        self.rejected()

    def test_same_wrong_policy_before_and_after(self):
        for name in ("before.yaml", "after.yaml", "effective-review.yaml", "filmed.yaml"):
            shutil.copyfile(self.record / "training.yaml", self.record / name)
        self.rejected()

    def test_unrelated_agent_task(self):
        (self.record / "request.txt").write_text("Another task")
        self.rejected()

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
