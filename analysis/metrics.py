#!/usr/bin/env python3

import argparse
import csv
import math
import statistics
from collections import Counter
from pathlib import Path

REGIONS = ("executable", "heap", "stack", "libc")


def read_samples(path):
    samples = {region: [] for region in REGIONS}

    with path.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            for region in REGIONS:
                value = row.get(region, "").strip()
                if value:
                    samples[region].append(int(value, 0))

    return samples


def entropy_bits(values):
    counts = Counter(values)
    total = len(values)
    return -sum(
        (count / total) * math.log2(count / total)
        for count in counts.values()
    )


def analyze_region(values, low_threshold):
    if not values:
        return None

    distinct = len(set(values))
    baseline = values[0]
    varying_mask = 0
    for value in values:
        varying_mask |= value ^ baseline

    varying_bits = [
        bit for bit in range(varying_mask.bit_length())
        if varying_mask & (1 << bit)
    ]

    minimum = min(values)
    offsets = [value - minimum for value in values]

    if distinct == 1:
        flag = "STATIC in samples"
    elif math.log2(distinct) < low_threshold:
        flag = "LOW observed variation"
    else:
        flag = "variation observed"

    return {
        "count": len(values),
        "distinct": distinct,
        "distinct_bits": math.log2(distinct),
        "shannon": entropy_bits(values),
        "varying_bits": varying_bits,
        "mean_offset": statistics.mean(offsets),
        "median_offset": statistics.median(offsets),
        "flag": flag,
    }


def detect_elf_type(binary):
    try:
        data = binary.read_bytes()[:20]
    except OSError as error:
        return f"Could not read binary: {error}"

    if len(data) < 20 or data[:4] != b"\x7fELF":
        return "Not an ELF executable"

    byte_order = data[5]
    if byte_order == 1:
        endian = "little"
    elif byte_order == 2:
        endian = "big"
    else:
        return "ELF has invalid byte-order marker"

    elf_type = int.from_bytes(data[16:18], endian)
    if elf_type == 2:
        return "ET_EXEC: non-PIE executable"
    if elf_type == 3:
        return "ET_DYN: PIE executable type (also used by shared objects)"
    return f"ELF type {elf_type}: neither ET_EXEC nor ET_DYN"


def main():
    parser = argparse.ArgumentParser(
        description="Summarize ASLR address samples from the sampler CSV."
    )
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--table-only", action="store_true", help="print only the result table")
    parser.add_argument("--binary", type=Path, help="optional ELF binary to inspect")
    parser.add_argument(
        "--low-threshold",
        type=float,
        default=4.0,
        help="flag fewer than this many log2(distinct addresses) as low "
             "(default: 4)",
    )
    args = parser.parse_args()

    samples = read_samples(args.csv_file)

    if not args.table_only:
        print(f"Samples: {args.csv_file}")
    print(
        f"{'Region':<12} {'N':>5} {'Distinct':>9} {'log2(distinct)':>15} "
        f"{'Shannon':>9} {'Varying bits':>14} {'Mean offset':>15} "
        f"{'Median offset':>15}  Finding"
    )

    for region in REGIONS:
        result = analyze_region(samples[region], args.low_threshold)
        if result is None:
            print(f"{region:<12} No addresses collected")
            continue

        bits = result["varying_bits"]
        bit_range = (
            f"{bits[0]}..{bits[-1]} ({len(bits)})" if bits else "none"
        )
        print(
            f"{region:<12} {result['count']:>5} {result['distinct']:>9} "
            f"{result['distinct_bits']:>15.2f} {result['shannon']:>9.2f} "
            f"{bit_range:>14} {result['mean_offset']:>15,.0f} "
            f"{result['median_offset']:>15,.0f}  {result['flag']}"
        )

    if args.table_only:
        return

    if args.binary:
        print(f"\nELF check: {args.binary}")
        print(detect_elf_type(args.binary))

    print(
        "\nNotes: entropy values describe only this sample. "
        "log2(distinct) is a simple observed-diversity measure; "
        "Shannon entropy is calculated from the observed frequencies. "
        "Varying bits are bit positions that differed across these runs. "
        "Offsets are relative to the lowest observed address in each region."
    )


if __name__ == "__main__":
    main()
