# ASLRGuard

ASLRGuard is an operating-systems project for observing Linux Address Space Layout Randomization (ASLR). It launches small test programs, reads their process memory maps through `/proc`, compares PIE and non-PIE executables with ASLR enabled or disabled, analyzes the collected addresses, and produces plots.

The project uses actual Linux processes and `/proc` interfaces. It does not implement a kernel ASLR mechanism or claim to measure the full theoretical entropy of a system.

## Features

- A small C probe that allocates stack, heap, prints addresses, and stays alive while the sampler reads its maps.
- A Python sampler that launches fresh probe processes, waits for a readiness line, reads `/proc/<pid>/maps`, and records the executable, heap, stack, and libc mapping starts in CSV.
- A C launcher that uses Linux `personality(ADDR_NO_RANDOMIZE)` to disable ASLR for an individual launched process, without changing the machine-wide sysctl.
- PIE and non-PIE probe builds for comparison.
- A Python analyzer that summarizes distinct addresses, empirical sample entropy, varying address bits, and address offsets; it also reports the ELF type.
- Visualizations for address distributions and a four-way PIE/non-PIE, ASLR-on/off comparison.
- An optional live auditor that scans accessible processes and flags non-PIE executables.

## Requirements

- Ubuntu on WSL2 or another Linux environment
- GCC and GNU Make
- Python 3
- Matplotlib for generating plots

On Ubuntu, install the tools with:

```bash
sudo apt update
sudo apt install build-essential python3 python3-matplotlib
```

Keep the project under the WSL Linux filesystem (for example, `~/ASLRGuard`) rather than under `/mnt/c` for smoother compilation.

## Build

From the project directory:

```bash
make
```

This builds:

- `aslr-launch` — per-process ASLR launcher
- `attack_lab/layout_probe` — PIE probe
- `attack_lab/layout_probe_nopie` — non-PIE probe

To remove the generated executables while preserving CSV data and plots:

```bash
make clean
```

## Inspect a running process

Inspect memory mappings for a process that is already running:

```bash
make inspect PID=1234
```

Replace `1234` with the process ID. For example, start the included C probe in the background and inspect it:

```bash
./attack_lab/layout_probe &
pid=$!
make inspect PID="$pid"
wait "$pid"
```

The inspector reads `/proc/<PID>/maps` and reports each mapping's start, end, size, permissions, and label or backing file. It shows the executable, heap, stack, libc, and other mappings, while omitting vDSO. This is a snapshot of one running process, not a multi-run ASLR measurement. Some processes may be inaccessible or may exit before inspection.

## Run the four-way experiment

Collect the four data sets with 100 fresh processes per configuration:

```bash
make collect RUNS=100
```

The sampler writes:

- `data/pie-samples.csv` — PIE with the system's normal ASLR policy
- `data/nopie-samples.csv` — non-PIE with the system's normal ASLR policy
- `data/pie-noaslr-samples.csv` — PIE launched with ASLR disabled for that process
- `data/nopie-noaslr-samples.csv` — non-PIE launched with ASLR disabled for that process

Use a larger sample count with, for example, `make collect RUNS=500`. Collection overwrites the four CSV files.

Analyze the collected samples:

```bash
make analyze
```

Generate the four-way plots:

```bash
make plots
```

The plots are saved under `data/plots-four-way/`.

To analyze or plot existing CSV files without collecting new samples, run `make analyze` or `make plots` directly. These targets expect the CSV files to exist.

## Live auditor

Run the live auditor:

```bash
python3 analysis/live_auditor.py
python3 analysis/live_auditor.py --all
```

The default auditor output shows non-PIE executables among processes it can read. `--all` also displays PIE and other recognized ELF types.

## Understanding the results

With ASLR enabled, the expected comparison is that a PIE executable's mapped code base varies between fresh runs, while a non-PIE executable's code base remains fixed. Other process regions can still vary for a non-PIE program. With per-process ASLR disabled, the sampled addresses are expected to repeat for both builds.

In the collected 100-run samples, a region with 100 distinct addresses has `log2(100) = 6.64` bits of observed diversity. This is limited by the number of samples and is not the system's full ASLR entropy. Shannon entropy and varying-bit summaries are also empirical descriptions of the collected data, not security guarantees.

The live auditor checks executable ELF type. A non-PIE finding means the main executable image has a fixed base; it does not by itself mean the program is vulnerable. It only reports processes that are accessible during the scan; processes can exit or be unreadable.

ASLR-off experiments use the per-process personality flag and do not write to `/proc/sys/kernel/randomize_va_space`. The launcher cannot force ASLR on if the machine-wide ASLR policy is disabled. If the personality operation is blocked by the environment, the launcher reports an error.

## Project layout

```text
ASLRGuard/
├── src/                    C ASLR launcher
├── attack_lab/             C probe source and built PIE/non-PIE probes
├── analysis/               Python sampler, analyzer, visualizers, auditor
├── data/                   Collected CSV files and generated plots
├── Makefile
└── README.md
```

## Limitations

- Results depend on the Linux kernel, architecture, compiler, and runtime environment.
- The entropy summaries use finite samples; larger samples may reveal more distinct addresses.
- The auditor is a read-only snapshot and may skip inaccessible or short-lived processes.
- The project studies process address randomization; it does not demonstrate exploitability or replace kernel-level security controls.
