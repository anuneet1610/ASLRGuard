CC = gcc
CFLAGS = -Wall -Wextra -Wpedantic -std=c11
CPPFLAGS = -D_GNU_SOURCE
RUNS ?= 100

.PHONY: all probes collect analyze plots inspect clean

all: aslr-launch probes

aslr-launch: src/aslr_launch.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $< -o $@

probes: attack_lab/layout_probe attack_lab/layout_probe_nopie

attack_lab/layout_probe: attack_lab/layout_probe.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -fPIE -pie $< -o $@

attack_lab/layout_probe_nopie: attack_lab/layout_probe.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -fno-pie -no-pie $< -o $@

collect: all
	python3 analysis/experiments.py attack_lab/layout_probe \
	    --runs $(RUNS) --output data/pie-samples.csv
	python3 analysis/experiments.py attack_lab/layout_probe_nopie \
	    --runs $(RUNS) --output data/nopie-samples.csv
	python3 analysis/experiments.py attack_lab/layout_probe \
	    --launcher ./aslr-launch --aslr off --runs $(RUNS) \
	    --output data/pie-noaslr-samples.csv
	python3 analysis/experiments.py attack_lab/layout_probe_nopie \
	    --launcher ./aslr-launch --aslr off --runs $(RUNS) \
	    --output data/nopie-noaslr-samples.csv

analyze:
	@printf '\n=== PIE, ASLR on ===\n'
	@python3 analysis/metrics.py data/pie-samples.csv --table-only
	@printf '\n=== non-PIE, ASLR on ===\n'
	@python3 analysis/metrics.py data/nopie-samples.csv --table-only
	@printf '\n=== PIE, ASLR off ===\n'
	@python3 analysis/metrics.py data/pie-noaslr-samples.csv --table-only
	@printf '\n=== non-PIE, ASLR off ===\n'
	@python3 analysis/metrics.py data/nopie-noaslr-samples.csv --table-only
inspect:
	python3 analysis/inspect_process.py "$(PID)"
plots:
	python3 analysis/compare_visualization.py \
	    data/pie-samples.csv \
	    data/nopie-samples.csv \
	    data/pie-noaslr-samples.csv \
	    data/nopie-noaslr-samples.csv

clean:
	rm -f aslrguard aslr-launch \
	    attack_lab/layout_probe attack_lab/layout_probe_nopie
