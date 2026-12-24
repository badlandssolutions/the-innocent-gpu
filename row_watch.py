#!/usr/bin/env python3
"""Read NVIDIA row-remap counters or replay a CSV export. Standard library only."""
import argparse
import csv
from datetime import datetime
import io
import math
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PREFIX = "remapped_rows."
BUCKETS = ("max", "high", "partial", "low", "none")
COUNTERS = ("correctable", "uncorrectable")
FLAGS = ("pending", "failure")
HIST = tuple("histogram." + b for b in BUCKETS)
FIELDS = ("timestamp", "name", "ecc.mode.current") + tuple(
    PREFIX + k for k in COUNTERS + FLAGS + HIST
)


def parse(text):
    """Use column names, reject ambiguous rows and discard unrequested fields."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), skipinitialspace=True)
    header = reader.fieldnames or []
    if len(set(header)) != len(header) or not set(FIELDS).issubset(header):
        raise ValueError("Expected a row_watch CSV with one copy of each required field.")
    rows = []
    for raw in reader:
        if None in raw or None in raw.values():
            raise ValueError("Incomplete or misaligned CSV record.")
        row = {k: raw[k].strip() for k in FIELDS}
        if row["name"] in {"", "N/A", "[N/A]"}:
            raise ValueError("Missing GPU model.")
        stamp(row)
        for k in COUNTERS + HIST:
            v = row[PREFIX + k]
            if not v.isdecimal() and v not in {"N/A", "[N/A]", ""}:
                raise ValueError("Unexpected value for " + PREFIX + k)
        rows.append(row)
    if not rows:
        raise ValueError("No GPU readings found.")
    return rows


def capture(gpu):
    cmd = ["nvidia-smi", "-i", str(gpu), "--query-gpu=" + ",".join(FIELDS),
           "--format=csv,nounits"]
    result = subprocess.run(cmd, capture_output=True, timeout=15, text=True)
    if result.returncode:
        reason = (result.stderr or result.stdout).strip().splitlines()
        hint = reason[0] if reason else "Check the selected GPU and driver fields."
        raise ValueError(f"nvidia-smi exited with {result.returncode}. {hint}")
    rows = parse(result.stdout)
    if len(rows) != 1:
        raise ValueError("Select exactly one GPU.")
    return rows[0]


def stamp(record):
    value = record["timestamp"]
    fmt = "%Y/%m/%d %H:%M:%S" + (".%f" if "." in value else "")
    return datetime.strptime(value, fmt)


def load_export(path):
    # Windows PowerShell 5.1 redirects native stdout as UTF-16 by default.
    raw = path.read_bytes()
    codec = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return parse(raw.decode(codec))


def number(value):
    return int(value) if value.isdecimal() else None


def series(rows):
    """Merge overlapping exports without inventing an order for conflicting samples."""
    if len({r["name"] for r in rows}) != 1:
        raise ValueError("GPU models differ. Compare readings from one device.")
    by_time = {}
    for row in rows:
        when = stamp(row)
        if when in by_time:
            if any(by_time[when][key] != row[key] for key in FIELDS if key != "timestamp"):
                raise ValueError("Conflicting readings at the same timestamp. Check the device and clock.")
            continue
        by_time[when] = row
    return [by_time[when] for when in sorted(by_time)]


def show(rows):
    print(rows[0]["name"])
    print("Driver local time        ECC       CE    UE    Pending  Failure  Max / High / Partial / Low / None")
    for r in rows:
        def field(k):
            return r[PREFIX + k] or "N/A"
        banks = " / ".join(field(k) for k in HIST)
        print(f"{r['timestamp']:23}  {r['ecc.mode.current'] or 'N/A':9} "
              f"{field('correctable'):<5} {field('uncorrectable'):<5} "
              f"{field('pending'):<8} {field('failure'):<8} {banks}")
    if len(rows) > 1:
        seconds = (stamp(rows[-1]) - stamp(rows[0])).total_seconds()
        print(f"\n{len(rows)} readings over {seconds:.3f} s")
        for key in COUNTERS:
            counts = [number(r[PREFIX + key]) for r in rows]
            if None in counts:
                status = "unknown (missing reading)"
            else:
                changes = sum(a != b for a, b in zip(counts, counts[1:]))
                status = f"{changes} observed changes, net {counts[-1] - counts[0]:+d}"
            print(f"{key.capitalize()} rows: {status}")
    bins = [number(rows[-1][PREFIX + k]) for k in HIST]
    if None in bins or not sum(bins):
        print("Latest share of banks in Max: unavailable")
    else:
        total = sum(bins)
        print(f"Latest share of banks in Max: {bins[0]}/{total} ({bins[0] / total:.2%})")
        print(f"Banks in the top two spare-row availability categories (Max or High): {sum(bins[:2])}/{total}")
    if any(r[PREFIX + k].lower() in {"yes", "true", "1"} for r in rows for k in FLAGS):
        print("Check the pending and failure flags with the operator.")
    print("CE and UE count remapped rows by error class. N/A means unavailable.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Default: replay the six bundled RTX 4090 captures. Compare files only from "
        "the same physical GPU. Exports omit device identifiers."))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--gpu", type=int, help="Query this local NVIDIA GPU index, e.g. 0.")
    mode.add_argument("--read", type=Path, nargs="+", help="Read one or more compatible CSV files.")
    parser.add_argument("--samples", type=int, help="Live readings, 1 to 60 (default 1).")
    parser.add_argument("--interval", type=float, help="Seconds between live readings (default 5).")
    parser.add_argument("--csv", action="store_true", help="Print only the selected CSV fields.")
    args = parser.parse_args()
    if args.gpu is None:
        if args.samples is not None or args.interval is not None:
            parser.error("--samples and --interval require --gpu")
        folder = ROOT / "case/input"
        paths = args.read or [folder / f"05_sample_{i:02}.csv" for i in range(1, 6)] + [folder / "08_later.csv"]
        rows = [r for p in paths for r in load_export(p)]
    else:
        count = args.samples if args.samples is not None else 1
        delay = args.interval if args.interval is not None else 5
        if args.gpu < 0 or not 1 <= count <= 60 or not math.isfinite(delay) or delay < 1:
            parser.error("Use a nonnegative GPU index, 1 to 60 samples and an interval of at least 1 second.")
        rows = []
        for i in range(count):
            if i:
                time.sleep(delay)
            rows.append(capture(args.gpu))
    rows = series(rows)
    if args.csv:
        writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    else:
        show(rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Cannot read remap data. {exc}")
