#!/usr/bin/env python3

import argparse
import csv
import os
import selectors
import subprocess
import sys
import time
from pathlib import Path

REGIONS = ("executable", "heap", "stack", "libc")


def read_maps(pid):
    entries = []

    with open(f"/proc/{pid}/maps", encoding="utf-8") as maps_file:
        for line in maps_file:
            fields = line.rstrip("\n").split(maxsplit=5)
            if len(fields) < 5:
                continue

            start_text, end_text = fields[0].split("-", 1)
            pathname = fields[5] if len(fields) == 6 else ""
            entries.append({
                "start": int(start_text, 16),
                "end": int(end_text, 16),
                "pathname": pathname,
            })

    return entries


def find_region_starts(pid, entries):
    exe_path = os.path.realpath(f"/proc/{pid}/exe")
    matches = {name: [] for name in REGIONS}

    for entry in entries:
        path = entry["pathname"]

        if path == exe_path or path == exe_path + " (deleted)":
            matches["executable"].append(entry["start"])
        elif path == "[heap]":
            matches["heap"].append(entry["start"])
        elif path == "[stack]":
            matches["stack"].append(entry["start"])
        elif "libc.so" in path:
            matches["libc"].append(entry["start"])

    return {
        name: min(addresses) if addresses else None
        for name, addresses in matches.items()
    }


def sample_one(binary, launcher=None, aslr="on"):
    command = [str(binary)]
    if launcher is not None:
        command = [str(launcher), f"--aslr={aslr}", str(binary)]

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            ready = selector.select(timeout=3.0)

        if not ready:
            raise RuntimeError("timed out waiting for probe readiness marker")

        marker = process.stdout.readline()
        if not marker.startswith("READY "):
            error = process.stderr.read()
            raise RuntimeError(
                f"probe exited or did not become ready; "
                f"marker={marker!r}; stderr={error}"
            )

        return find_region_starts(process.pid, read_maps(process.pid))
    finally:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    parser = argparse.ArgumentParser(
        description="Collect process memory-region addresses across fresh runs."
    )
    parser.add_argument("binary", type=Path)
    parser.add_argument("-n", "--runs", type=int, default=100)
    parser.add_argument("-o", "--output", type=Path, default=Path("data/samples.csv"))
    parser.add_argument("--launcher", type=Path)
    parser.add_argument("--aslr", choices=("on", "off"), default="on")
    args = parser.parse_args()

    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"binary does not exist: {binary}")
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    
    launcher = args.launcher.resolve() if args.launcher else None
    if args.aslr == "off" and launcher is None:
        parser.error("--aslr off requires --launcher")
    if launcher is not None and not launcher.is_file():
        parser.error(f"launcher does not exist: {launcher}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    columns = ["run"] + list(REGIONS)

    with args.output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=columns)
        writer.writeheader()

        for run_number in range(1, args.runs + 1):
            addresses = sample_one(binary, launcher, args.aslr)
            row = {"run": run_number}
            row.update({
                name: f"0x{address:x}" if address is not None else ""
                for name, address in addresses.items()
            })
            writer.writerow(row)
            print(f"Collected run {run_number}/{args.runs}", file=sys.stderr)

    print(f"Saved samples to {args.output}")


if __name__ == "__main__":
    main()
