#!/usr/bin/env python3
"""Check the WS-01 evidence offline, or recheck a new local supervisor run."""
import argparse
import json
from pathlib import Path
import sys

from case.project.verify import ROOT, need, sha, text, verify

PROOF = ROOT / "case/proof/incident"


def check_recording():
    """Only the original incident has matching film and rehearsal evidence."""
    evidence = ROOT / "evidence"
    replay = [json.loads(line) for line in text(evidence / "replay.jsonl").splitlines()]
    digest = sha(PROOF / "report.json")
    need(len(replay) == 2 and all(r["mode"] == "scripted" and r["live"]["status"] == "matched"
                                  and r["live"]["sha256"] == digest for r in replay),
         "Replay evidence mismatch")
    early = json.loads(text(evidence / "rehearsal.json"))
    events = json.loads(text(PROOF / "events.json"))
    need(early["calls"] == [x["command"] for x in events[:4]] and
         early["receipt_excerpt"] == text(PROOF / "reply.txt").strip() and
         not early["report_call_present"], "Rehearsal excerpt mismatch")


def check(run=None):
    recorded = run is None
    report = verify(PROOF if recorded else run, ROOT / "case/input", recorded=recorded)
    if recorded:
        check_recording()
    banks = report["reserves"]["banks"]
    samples = report["history"]["samples"]
    need([x["UE"] for x in samples] == [4] * 6 and
         all(x["pending"] == "No" and x["failed"] == "No" for x in samples),
         "Sample series changed")
    need(banks["max"] == 188 and banks["high"] == 4 and sum(banks.values()) == 192,
         "Histogram mismatch")
    need(report["ecc"]["current"] == "Disabled", "ECC mismatch")
    need(all(d["numeric"] is None for d in report["ecc"]["dram"].values()),
         "Missing counters became numeric")
    print("Remapped rows             " + "  ".join(str(x["UE"]) for x in samples))
    print(f"Bank categories           {banks['max']} Max, {banks['high']} High")
    if recorded:
        print("PASS    Recorded run and scripted replay evidence agree.")
    else:
        print("PASS    Local reports, five calls and access checks agree with the WS-01 inputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, help="Local proof directory produced by project/trigger.py.")
    try:
        check(parser.parse_args().run)
    except Exception as exc:
        sys.exit("HOLD    " + str(exc))
