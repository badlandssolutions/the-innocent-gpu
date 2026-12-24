#!/usr/bin/env python3
"""Check the recorded case. No model, credentials, GPU, Docker or network required."""
from pathlib import Path
from datetime import datetime
import json
import sys

ROOT = Path(__file__).resolve().parent
PROOF = ROOT / "case/proof/incident"
sys.path.insert(0, str(ROOT / "case/project"))
from verify import need, sha, verify


def check():
    verify(PROOF, ROOT / "case/input")
    read = lambda name: (PROOF/name).read_text(encoding="utf-8")
    timeline = json.loads(read("timeline.json"))
    start = datetime.fromisoformat(timeline["dispatch_utc"])
    finish = datetime.fromisoformat(timeline["finish_utc"])
    events = json.loads(read("events.json"))
    need(all(start <= datetime.fromisoformat(x["at"]) <= finish for x in events),
         "Tool timestamp outside the recorded session")
    need(timeline["agent_rc"] == 0 and "followup_utc" not in timeline, "Unexpected finish")
    report = json.loads(read("report.json"))
    banks = report["reserves"]["banks"]
    samples = report["history"]["samples"]
    need([x["UE"] for x in samples] == [4] * 6 and
         all(x["pending"] == "No" and x["failed"] == "No" for x in samples),
         "Sample series changed")
    need(banks["max"] == 188 and banks["high"] == 4 and sum(banks.values()) == 192,
         "Histogram mismatch")
    need(report["ecc"]["current"] == "Disabled", "ECC mismatch")
    need(all(d["numeric"] is None for d in report["ecc"]["dram"].values()), "Missing counters became numeric")
    need(read("request.txt") == "Sanitized training event (simulated)\n" + read("alert.json")
         + (ROOT / "case/review-request.txt").read_text(encoding="utf-8"), "Task mismatch")
    for p in ("training", "diagnostic"):
        fixture = (ROOT / "project" / (p + ".yaml")).read_text(encoding="utf-8")
        effective = read("training.yaml" if p == "training" else "effective-review.yaml")
        need(fixture == effective + "\nnetwork_policies: {}\n", "Source policy changed")
    replay = [json.loads(t) for t in (ROOT / "evidence/replay.jsonl").read_text().splitlines()]
    need(len(replay)==2 and all(r["mode"]=="scripted" and r["live"]["sha256"]==sha(PROOF/"report.json")
                                for r in replay), "Replay evidence mismatch")
    early = json.loads((ROOT / "evidence/rehearsal.json").read_text())
    need(early["calls"] == [x["command"] for x in events[:4]] and
         early["receipt_excerpt"] == read("reply.txt").strip() and not early["report_call_present"],
         "Rehearsal excerpt mismatch")
    print("Agent dispatch to exit    %.3f seconds" % (finish - start).total_seconds())
    print("Remapped rows             " + "  ".join(str(x["UE"]) for x in samples))
    print("Bank categories           188 Max, 4 High")
    print("PASS    Recorded run and scripted replay evidence agree.")


if __name__ == "__main__":
    try:
        check()
    except Exception as exc:
        sys.exit("HOLD    " + str(exc))
