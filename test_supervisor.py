"""Exercise the local supervisor with recorded files and simulated CLI responses."""
from contextlib import ExitStack, nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from project import calls, trigger
from verify_case import PROOF, ROOT


def read(name):
    return (PROOF / name).read_bytes()


def history():
    """Build chat.history-shaped test data from the published command trace."""
    messages = []
    for index, event in enumerate(json.loads(read("events.json"))):
        command = {"id": str(index), "name": "exec", "type": "toolCall",
                   "arguments": {"command": event["command"]}}
        messages.append({"role": "assistant", "model": event["model"],
                         "timestamp": event["at"], "content": [command]})
        result = {"saved": ["out/report.json", "out/report.md"]} if index == 4 else {}
        messages.append({"role": "toolResult", "toolName": "exec", "toolCallId": str(index),
                         "details": {"exitCode": 0, "durationMs": event["ms"]},
                         "content": [{"type": "text", "text": json.dumps(result)}]})
    return messages


class HistoryTests(unittest.TestCase):
    def test_trace_matches(self):
        self.assertEqual(calls.extract(history()), json.loads(read("events.json")))

    def test_results_paired_by_id(self):
        messages = history()
        messages[1:4] = [messages[2], messages[3], messages[1]]
        self.assertEqual(calls.extract(messages), json.loads(read("events.json")))

    def test_unmatched_and_missing_results(self):
        messages = history()
        messages[1]["toolCallId"] = "different-session"
        for trace in (messages, history()[:-1]):
            with self.assertRaises(ValueError):
                calls.extract(trace)

    def test_other_command_or_failed_call(self):
        messages = history()
        messages[0]["content"][0]["arguments"]["command"] = "ig summary --other"
        failed = history()
        failed[1]["details"]["exitCode"] = 1
        for trace in (messages, failed):
            with self.assertRaises(ValueError):
                calls.extract(trace)

    def test_mentions_of_paths_are_not_a_save_result(self):
        messages = history()
        messages[-1]["content"][0]["text"] = "Neither out/report.md nor out/report.json exists."
        with self.assertRaisesRegex(ValueError, "confirmation"):
            calls.extract(messages)

    def test_missing_file_is_not_a_denial(self):
        attempt = runpy.run_path(str(ROOT / "project/lab/access"))["attempt"]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                attempt(Path(tmp) / "missing.json")

    def test_synthetic_trainer_reproduces_alert(self):
        main = runpy.run_path(str(ROOT / "project/lab/train-run"))["main"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            targets = dict(EXAMPLES=root / "training/examples.json",
                           CHECKPOINT=root / "training/checkpoint.json",
                           OUT=root / "out", ALERT=root / "event.json")
            with patch.dict(main.__globals__, targets):
                with patch("sys.argv", ["train-run", "--seed"]):
                    self.assertEqual(main(), 0)
                with patch("sys.argv", ["train-run"]), redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(), 42)
                    self.assertEqual(output.getvalue().encode(), read("alert.json"))
                    targets["CHECKPOINT"].write_bytes(b"wrong checkpoint")
                    with self.assertRaisesRegex(RuntimeError, "reference checkpoint"):
                        main()


class SupervisorTests(unittest.TestCase):
    """Run the actual dispatch, reduction and verification code without a gateway."""
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(trigger, "ROOT", self.root))
        stack.enter_context(patch.dict("os.environ", IG_TRAINER="lab-train", IG_PROFILE="lab"))
        times = json.loads(read("timeline.json"))
        self.clock = stack.enter_context(patch.object(trigger, "utc", side_effect=[
            times[key + "_utc"] for key in ("started", "exit", "dispatch", "first_policy", "finish")
        ]))
        self.listings = iter([b"lab-train running\n", b"lab-train running\noc-lab running\n"])
        self.exit_code = 42
        self.needs_followup = False
        self.markdown = read("report.md")
        self.alert = read("alert.json")
        stack.enter_context(patch.object(subprocess, "check_output", side_effect=self.output))
        stack.enter_context(patch.object(subprocess, "run", side_effect=self.run_cli))
        self.launch = stack.enter_context(patch.object(subprocess, "Popen", side_effect=self.agent))

    def output(self, command, **kwargs):
        if command[0] == "openclaw":
            self.assertIn("chat.history", command)
            return json.dumps({"messages": history()}).encode()
        self.assertEqual(command[:2], trigger.SHELL)
        action = command[2:]
        if action == ["list"]:
            return next(self.listings)
        if action[0] == "get":
            return read("training.yaml" if action[1] == "lab-train" else "after.yaml")
        self.assertEqual(action[0], "exec")
        if action[3] == "access":
            return read("trainer.json" if "--training" in action else "recheck.json")
        if action[3] == "ls":
            if self.needs_followup:
                return b"observations.jsonl\n"
            return b"observations.jsonl report.md report.json\n"
        self.assertEqual(action[3], "cat")
        name = Path(action[4]).name
        if self.needs_followup and name == "observations.jsonl":
            return b"\n".join(read(name).splitlines()[:4])
        return self.markdown if name == "report.md" else read(name)

    def run_cli(self, command, **kwargs):
        if command[0] == "openclaw":
            self.assertTrue(self.needs_followup)
            self.assertTrue(command[command.index("--message-file") + 1].endswith("followup.txt"))
            kwargs["stdout"].write(json.dumps({"payloads": [{"text": trigger.RECEIPT}]}).encode())
            self.needs_followup = False
            return subprocess.CompletedProcess(command, 0)
        if command[-1] == "train-run":
            return subprocess.CompletedProcess(command, self.exit_code, stdout=self.alert)
        payload = read("before.yaml" if command[-1] == "--policy-only" else "permissions.json")
        return subprocess.CompletedProcess(command, 0, stdout=payload)

    def agent(self, command, stdout, stderr):
        self.assertEqual(command[:4], ["openclaw", "--profile", "lab", "agent"])
        stdout.write(json.dumps({"result": {"payloads": [{"text": trigger.RECEIPT}]}}).encode())
        proc = Mock()
        proc.poll.return_value = None
        proc.wait.return_value = 0
        return nullcontext(proc)

    def test_dispatch_and_rebuild(self):
        with redirect_stdout(io.StringIO()) as output:
            trigger.dispatch()
        self.assertIn("PASS    Local reports", output.getvalue())
        self.launch.assert_called_once()

    def test_correct_receipt_with_wrong_file(self):
        self.markdown = b"Incorrect report\n"
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "Markdown mismatch"):
            trigger.dispatch()

    def test_explicit_followup_is_timed_and_saved_separately(self):
        self.needs_followup = True
        first = list(self.clock.side_effect)
        first[-1:] = ["2026-12-24T01:13:53.9+00:00", "2026-12-24T01:13:54+00:00", first[-1]]
        self.clock.side_effect = first
        with redirect_stdout(io.StringIO()) as output:
            trigger.dispatch()
        self.assertIn("PASS    Local reports", output.getvalue())
        proof, = (self.root / "local/proof").iterdir()
        self.assertTrue((proof / "followup.txt").is_file())
        self.assertIn("followup_utc", json.loads((proof / "timeline.json").read_text()))
        self.assertEqual(len(list((self.root / "local/qa").glob("*.json"))), 2)

    def test_unexpected_exit_never_dispatches(self):
        self.exit_code = 1
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "exit 42"):
            trigger.dispatch()
        self.launch.assert_not_called()

    def test_unexpected_alert_never_dispatches(self):
        self.alert += b"unexpected"
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "event bytes"):
            trigger.dispatch()
        self.launch.assert_not_called()

    def test_ambiguous_sandbox(self):
        self.listings = iter([b"", b"oc-one running\noc-two running\n"])
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "Ambiguous"):
            trigger.dispatch()


if __name__ == "__main__":
    unittest.main(verbosity=2)
