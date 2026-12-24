"""Regression checks for the reader. These tests never access a GPU."""
from contextlib import redirect_stdout
import io
import subprocess
import unittest
from unittest.mock import patch

import row_watch as rw


class RowWatchTests(unittest.TestCase):
    def setUp(self):
        self.sample = (rw.ROOT / "case/input/05_sample_01.csv").read_text(encoding="utf-8-sig")
        self.row = rw.parse(self.sample)[0]

    def render(self, rows):
        out = io.StringIO()
        with redirect_stdout(out):
            rw.show(rows)
        return out.getvalue()

    def test_scoped_live_query(self):
        ok = subprocess.CompletedProcess([], 0, stdout=self.sample)
        with patch("row_watch.subprocess.run", return_value=ok) as run:
            self.assertEqual(rw.capture(0), self.row)
        args = run.call_args.args[0]
        self.assertEqual(args[:3], ["nvidia-smi", "-i", "0"])
        self.assertEqual(len(args), 5)
        self.assertEqual(args[3], "--query-gpu=" + ",".join(rw.FIELDS))
        self.assertEqual(args[4], "--format=csv,nounits")
        self.assertNotIn("uuid", args[3])
        self.assertNotIn("gpu_recovery_action", self.row)

    def test_unavailable_counters(self):
        other = self.row.copy()
        other["remapped_rows.uncorrectable"] = "[N/A]"
        other["remapped_rows.histogram.none"] = "N/A"
        output = self.render([self.row, other])
        self.assertIn("Uncorrectable rows: unknown", output)
        self.assertIn("Max: unavailable", output)
        self.assertNotIn("Max or High", output)

    def test_no_banks(self):
        blank = {**self.row, **{rw.PREFIX + k: "0" for k in rw.HIST}}
        self.assertIn("Max: unavailable", self.render([blank]))

    def test_intermediate_change_is_visible(self):
        middle = self.row.copy()
        middle["remapped_rows.uncorrectable"] = "5"
        middle["remapped_rows.pending"] = "Yes"
        output = self.render([self.row, middle, self.row])
        self.assertIn("Uncorrectable rows: 2 observed changes, net +0", output)
        self.assertIn("Check the pending", output)

    def test_invalid_export(self):
        for text in ["", "a,b\n1,2", self.sample.replace(", 188,", ", -1,"),
                     self.sample.replace(self.row["name"], ""),
                     self.sample.replace(self.row["timestamp"], "undated")]:
            with self.assertRaises(ValueError):
                rw.parse(text)

    def test_overlapping_exports_are_counted_once(self):
        later = rw.load_export(rw.ROOT / "case/input/08_later.csv")[0]
        self.assertEqual(rw.series([later, self.row, later.copy()]), [self.row, later])

    def test_ambiguous_measurements(self):
        for change in ({"name": "A different GPU"}, {"remapped_rows.uncorrectable": "5"}):
            with self.assertRaises(ValueError):
                rw.series([self.row, {**self.row, **change}])

    def test_driver_error(self):
        error = subprocess.CompletedProcess([], 1, stderr="Field unavailable\n")
        with patch("row_watch.subprocess.run", return_value=error):
            with self.assertRaisesRegex(ValueError, "Field unavailable"):
                rw.capture(0)

    def test_single_live_gpu_only(self):
        sample = self.sample + "\n" + self.sample.splitlines()[1]
        ok = subprocess.CompletedProcess([], 0, stdout=sample)
        with patch("row_watch.subprocess.run", return_value=ok):
            with self.assertRaisesRegex(ValueError, "exactly one GPU"):
                rw.capture(0)

    def test_csv_round_trip(self):
        stream = io.StringIO()
        with patch("sys.argv", ["row_watch.py", "--csv"]), redirect_stdout(stream):
            rw.main()
        rows = rw.parse(stream.getvalue())
        with patch.object(rw.Path, "read_bytes", return_value=stream.getvalue().encode("utf-16")):
            self.assertEqual(rw.load_export(rw.Path("readings.csv")), rows)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0], self.row)
        output = self.render(rows)
        self.assertIn("6 readings over 118.562 s", output)
        self.assertIn("188/192 (97.92%)", output)
        self.assertIn("(Max or High): 192/192", output)
        self.assertIn("Uncorrectable rows: 0 observed changes, net +0", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
