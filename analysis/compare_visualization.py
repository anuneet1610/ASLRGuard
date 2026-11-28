#!/usr/bin/env python3

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt

REGIONS = ("executable", "heap", "stack", "libc")
LABELS = (
    "PIE, ASLR on",
    "non-PIE, ASLR on",
    "PIE, ASLR off",
    "non-PIE, ASLR off",
)
COLORS = ("steelblue", "darkorange", "seagreen", "firebrick")
MIB = 1024 ** 2
GIB = 1024 ** 3


def load_samples(path):
    data = {region: [] for region in REGIONS}

    with path.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            for region in REGIONS:
                value = row.get(region, "").strip()
                if value:
                    data[region].append((int(row["run"]), int(value, 0)))

    return data


def relative_offsets(samples):
    if not samples:
        return [], [], "MiB", MIB, 0

    runs, addresses = zip(*samples)
    base = min(addresses)
    offsets = [address - base for address in addresses]
    spread = max(offsets)

    if spread >= GIB:
        return runs, offsets, "GiB", GIB, spread
    return runs, offsets, "MiB", MIB, spread


def plot_address_panels(datasets, output_path, kind):
    fig, axes = plt.subplots(
        len(datasets), len(REGIONS), figsize=(16, 13), squeeze=False
    )

    for row, (dataset, label, color) in enumerate(
        zip(datasets, LABELS, COLORS)
    ):
        for col, region in enumerate(REGIONS):
            ax = axes[row, col]
            samples = dataset[region]
            runs, offsets, unit, divisor, spread = relative_offsets(samples)
            values = [offset / divisor for offset in offsets]

            if row == 0:
                ax.set_title(region)

            if col == 0:
                ax.set_ylabel(label)

            if not values:
                ax.text(0.5, 0.5, "No samples", ha="center", va="center",
                        transform=ax.transAxes)
                continue

            if kind == "histogram":
                ax.hist(values, bins=20, color=color, alpha=0.8)
                ax.set_ylabel(
                    f"{label}\nNumber of runs" if col == 0 else "Runs"
                )
            else:
                ax.scatter(runs, values, s=14, alpha=0.75, color=color)
                ax.set_ylabel(
                    f"{label}\nOffset ({unit})" if col == 0 else f"{unit}"
                )

            spread_value = spread / divisor
            ax.set_title(
                f"{region}\nobserved spread: {spread_value:.3g} {unit}"
            )
            ax.set_xlabel(
                f"Offset from this dataset's minimum ({unit})"
                if kind == "histogram"
                else "Run"
            )

    title = (
        "Address distributions by configuration (each panel has its own scale)"
        if kind == "histogram"
        else "Address offsets by run (each panel has its own scale)"
    )
    fig.suptitle(title)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    filename = (
        "address-comparison.png"
        if kind == "histogram"
        else "address-by-run.png"
    )
    fig.savefig(output_path / filename, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="Compare PIE/non-PIE samples with ASLR on and off."
    )
    parser.add_argument("pie_on_csv", type=Path)
    parser.add_argument("nonpie_on_csv", type=Path)
    parser.add_argument("pie_off_csv", type=Path)
    parser.add_argument("nonpie_off_csv", type=Path)
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("data/plots-four-way")
    )
    args = parser.parse_args()

    paths = (
        args.pie_on_csv,
        args.nonpie_on_csv,
        args.pie_off_csv,
        args.nonpie_off_csv,
    )
    datasets = [load_samples(path) for path in paths]
    args.output_dir.mkdir(parents=True, exist_ok=True)

    plot_address_panels(
        datasets, args.output_dir, kind="histogram"
    )
    plot_address_panels(
        datasets, args.output_dir, kind="scatter"
    )

    positions = list(range(len(REGIONS)))
    bar_width = 0.8 / len(datasets)
    fig, ax = plt.subplots(figsize=(11, 6))

    for index, (dataset, label, color) in enumerate(
        zip(datasets, LABELS, COLORS)
    ):
        distinct_counts = [
            len({address for _, address in dataset[region]})
            for region in REGIONS
        ]
        shift = (index - (len(datasets) - 1) / 2) * bar_width
        ax.bar(
            [position + shift for position in positions],
            distinct_counts,
            bar_width,
            label=label,
            color=color,
        )

    ax.set_xticks(positions, REGIONS)
    ax.set_ylabel("Distinct addresses in sample")
    ax.set_title("Observed address diversity across four configurations")
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.output_dir / "diversity-comparison.png", dpi=150)
    plt.close(fig)

    print(f"Saved four-way comparison plots in {args.output_dir}")
    print(
        "Address panels use independent scales. Each title reports that "
        "dataset's observed address spread."
    )


if __name__ == "__main__":
    main()

