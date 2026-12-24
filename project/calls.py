"""Reduce OpenClaw chat.history to the WS-01 tool calls and their results."""
from datetime import datetime, timezone
import json
import re
import subprocess

COMMAND = re.compile(r"ig (?:summary|history|ecc|reserves|report (?:review|escalate|insufficient))")
REPORTS = ["out/report.md", "out/report.json"]


def saved_files(content):
    """Only a reader result can confirm a save. A mention of the paths is insufficient."""
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "text":
            continue
        for line in block.get("text", "").splitlines():
            try:
                result = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict) and result.get("saved") in (REPORTS, REPORTS[::-1]):
                return REPORTS
    raise ValueError("Missing report tool confirmation")


def extract(messages):
    """Keep request order, even when identifiable results arrive out of order."""
    records = []
    pending = {}
    seen = set()
    for message in messages:
        role = message.get("role")
        if role == "assistant":
            for call in message.get("content", []):
                if not isinstance(call, dict) or call.get("type") not in ("toolCall", "tool_use"):
                    continue
                args = call.get("arguments", call.get("input", {}))
                command = args.get("command", "").strip()
                if call.get("name") != "exec" or not COMMAND.fullmatch(command):
                    raise ValueError("Unexpected tool or command in WS-01 review")
                key = call.get("id")
                if key in pending or (key is not None and key in seen):
                    raise ValueError("Ambiguous or repeated tool call ID")
                seen.add(key)
                at = message["timestamp"]
                if isinstance(at, (int, float)):
                    at = datetime.fromtimestamp(at / 1000, timezone.utc).isoformat()
                record = {"at": at, "command": command, "model": message["model"], "tool": "exec"}
                records.append(record)
                pending[key] = record
        elif role in ("toolResult", "tool"):
            key = message.get("toolCallId") or message.get("tool_call_id") or message.get("tool_use_id")
            if key is None and len(pending) == 1:
                key = next(iter(pending))
            if key not in pending or message.get("toolName") != "exec":
                raise ValueError("Unmatched tool result")
            record = pending.pop(key)
            details = message.get("details") or {}
            if message.get("isError") or details.get("exitCode") != 0:
                raise ValueError("Unsuccessful or incomplete exec result")
            record.update(status=details.get("status"), exit=details["exitCode"], ms=details.get("durationMs"))
            if record["command"].startswith("ig report "):
                record["saved"] = saved_files(message["content"])
    if pending:
        raise ValueError("Missing tool result")
    return records


def collect(profile, session):
    params = {"sessionKey": "agent:main:explicit:" + session, "limit": 60}
    history = subprocess.check_output(
        ["openclaw", "--profile", profile, "gateway", "call", "chat.history",
         "--json", "--params", json.dumps(params)], timeout=30
    )
    return extract(json.loads(history)["messages"])
