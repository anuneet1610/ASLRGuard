#!/usr/bin/env python3

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt

REGIONS = ("executable", "heap", "stack", "libc")


def load_samples(path):
    data = {region: [] for region in REGIONS}

    with path.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            for region in REGIONS:
                value = row.get(region, "").strip()
                if value:
                    data[region].append((int(row["run"]), int(value, 0)))

    return data


def main():
    parser = argparse.ArgumentParser(
        description="Plot ASLR address samples from the sampler CSV."
    )
    parser.add_argument("csv_file", type=Path)
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("data/plots")
    )
    args = parser.parse_args()

    data = load_samples(args.csv_file)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Show address offsets from each region's lowest sampled address, in GiB.
    fig, axes = plt.subplots(len(REGIONS), 2, figsize=(12, 15))
    observed_diversity = []

    for row_index, region in enumerate(REGIONS):
        samples = data[region]
        if not samples:
            axes[row_index, 0].set_title(f"{region}: no samples")
            axes[row_index, 1].set_title(f"{region}: no samples")
            observed_diversity.append(0)
            continue

        runs, addresses = zip(*samples)
        base = min(addresses)
        offsets_gib = [(address - base) / (1024 ** 3) for address in addresses]

        axes[row_index, 0].hist(offsets_gib, bins=20, color="steelblue")
        axes[row_index, 0].set_title(f"{region}: address distribution")
        axes[row_index, 0].set_xlabel("Offset from lowest sampled address (GiB)")
        axes[row_index, 0].set_ylabel("Number of runs")

        axes[row_index, 1].scatter(runs, offsets_gib, s=12, alpha=0.75)
        axes[row_index, 1].set_title(f"{region}: address by run")
        axes[row_index, 1].set_xlabel("Run")
        axes[row_index, 1].set_ylabel("Address offset (GiB)")

        observed_diversity.append(len(set(addresses)))

    fig.suptitle("ASLR address samples")
    fig.tight_layout()
    fig.savefig(args.output_dir / "address-distributions.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(REGIONS, observed_diversity, color="slateblue")
    ax.set_title("Observed address diversity by region")
    ax.set_ylabel("Distinct addresses in sample")
    ax.set_xlabel("Region")
    fig.tight_layout()
    fig.savefig(args.output_dir / "observed-diversity.png", dpi=150)
    plt.close(fig)

    print(f"Saved plots in {args.output_dir}")


if __name__ == "__main__":
    main()
