#!/usr/bin/env python3

import argparse
import os
from pathlib import Path


def elf_type(executable):
    try:
        with executable.open("rb") as file:
            header = file.read(20)
    except OSError:
        return None

    if len(header) < 20 or header[:4] != b"\x7fELF":
        return None

    if header[5] == 1:
        endian = "little"
    elif header[5] == 2:
        endian = "big"
    else:
        return None

    return int.from_bytes(header[16:18], endian)


def process_name(pid):
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return "?"


def main():
    parser = argparse.ArgumentParser(
        description="Scan accessible processes for non-PIE executables."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="show PIE and non-PIE processes, not only non-PIE findings",
    )
    args = parser.parse_args()

    scanned = 0
    skipped = 0
    findings = []

    try:
        process_ids = [
            entry.name
            for entry in os.scandir("/proc")
            if entry.name.isdigit()
        ]
    except OSError as error:
        parser.error(f"cannot scan /proc: {error}")

    for pid in process_ids:
        executable = Path(f"/proc/{pid}/exe")
        kind = elf_type(executable)
        if kind is None:
            skipped += 1
            continue

        scanned += 1
        if kind == 2:
            status = "NON-PIE: fixed executable image"
        elif kind == 3:
            status = "PIE/shared-object ELF type"
        else:
            status = f"other ELF type ({kind})"

        if args.all or kind == 2:
            try:
                target = os.readlink(executable)
            except OSError:
                target = "unavailable"
            findings.append(
                (int(pid), process_name(pid), status, target)
            )

    print(f"{'PID':>7}  {'PROCESS':<20} {'FINDING':<35} EXECUTABLE")
    print("-" * 110)
    for pid, name, status, target in sorted(findings):
        print(f"{pid:>7}  {name[:20]:<20} {status:<35} {target}")

    if not findings:
        print("No matching processes found among the accessible processes.")

    #print(
    #    f"\nAccessible ELF processes checked: {scanned}; "
    #    f"unreadable, exited, or non-ELF processes skipped: {skipped}"
    #)
    print()
    print(
        "A non-PIE finding means the main executable image has a fixed base; "
        "it does not by itself establish that the process is vulnerable."
    )


if __name__ == "__main__":
    main()
