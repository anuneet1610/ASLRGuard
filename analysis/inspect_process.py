#!/usr/bin/env python3

import argparse
import os
import sys
from pathlib import Path


def positive_pid(value):
    try:
        pid = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("PID must be a positive integer") from error
    if pid <= 0:
        raise argparse.ArgumentTypeError("PID must be a positive integer")
    return pid


def classify(path, executable):
    if path == "[heap]":
        return "heap"
    if path == "[stack]" or path.startswith("[stack:"):
        return "stack"
    if executable and path in (executable, executable + " (deleted)"):
        return "executable"
    if "libc.so" in path:
        return "libc"
    if not path:
        return "anonymous"
    if path.startswith("["):
        return "special"
    return "file-backed"


def read_mappings(pid, executable):
    mappings_path = Path(f"/proc/{pid}/maps")
    mappings = []

    with mappings_path.open(encoding="utf-8") as maps_file:
        for line_number, line in enumerate(maps_file, start=1):
            fields = line.rstrip("\n").split(maxsplit=5)
            if len(fields) < 5:
                continue

            try:
                start_text, end_text = fields[0].split("-", 1)
                start = int(start_text, 16)
                end = int(end_text, 16)
            except (ValueError, TypeError):
                print(
                    f"Warning: skipped malformed maps line {line_number}.",
                    file=sys.stderr,
                )
                continue

            permissions = fields[1]
            path = fields[5] if len(fields) == 6 else ""

            # vDSO output is intentionally omitted from this project.
            if path == "[vdso]":
                continue

            mappings.append({
                "start": start,
                "end": end,
                "permissions": permissions,
                "region": classify(path, executable),
                "path": path or "[anonymous mapping]",
            })

    return mappings


def main():
    parser = argparse.ArgumentParser(
        description="Show memory mappings for an already-running process."
    )
    parser.add_argument("pid", type=positive_pid, help="process ID to inspect")
    args = parser.parse_args()

    proc_dir = Path(f"/proc/{args.pid}")
    try:
        process_name = (proc_dir / "comm").read_text(encoding="utf-8").strip()
    except OSError:
        process_name = "unknown"

    try:
        executable = os.readlink(proc_dir / "exe")
    except PermissionError:
        executable = ""
        print(
            "Note: executable path is not accessible; mappings will still be shown if permitted.",
            file=sys.stderr,
        )
    except FileNotFoundError:
        print(
            f"Process {args.pid} does not exist or exited before inspection.",
            file=sys.stderr,
        )
        return 1
    except OSError as error:
        executable = ""
        print(f"Note: could not read executable link: {error}", file=sys.stderr)

    try:
        mappings = read_mappings(args.pid, executable)
    except PermissionError:
        print(
            f"Permission denied reading /proc/{args.pid}/maps. "
            "Try inspecting a process owned by your user.",
            file=sys.stderr,
        )
        return 1
    except FileNotFoundError:
        print(
            f"Process {args.pid} exited before its maps could be read.",
            file=sys.stderr,
        )
        return 1
    except OSError as error:
        print(f"Could not read process mappings: {error}", file=sys.stderr)
        return 1

    print(f"Process:    {process_name} (PID {args.pid})")
    print(f"Executable: {executable or 'unavailable'}")
    print(f"Mappings:   {len(mappings)} (vDSO omitted)")
    print()
    print(
        f"{'START':>18} {'END':>18} {'SIZE (KiB)':>11} "
        f"{'PERMS':<5} {'REGION':<12} MAPPED FILE / LABEL"
    )
    print("-" * 110)

    for mapping in mappings:
        size_kib = (mapping["end"] - mapping["start"]) // 1024
        print(
            f"0x{mapping['start']:016x} 0x{mapping['end']:016x} "
            f"{size_kib:>11} {mapping['permissions']:<5} "
            f"{mapping['region']:<12} {mapping['path']}"
        )

    if not mappings:
        print("No mappings were found.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

