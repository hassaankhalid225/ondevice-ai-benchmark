# Run from repo root. Windows without make: run the commands shown after each target manually.
PY ?= python
BENCH = PYTHONPATH=analysis $(PY) -m benchkit

.PHONY: help test lint validate summarize compare figures analyze paper clean devices check install run
.PHONY: phase1-macros phase2-models phase2-assets phase2-campaign phase2-analyze phase2-paper

help:
	@echo "make test | lint | validate | summarize | compare | figures | analyze | devices | check | install | run | paper | clean"
	@echo "Phase 2: make phase2-assets | phase2-campaign | phase2-analyze RECOVERY_TOL=<fraction> | phase2-paper"

devices:         ## list and inspect connected ADB devices
	$(BENCH) devices

check:           ## pre-flight check on connected device
	$(BENCH) check

install:         ## deploy release APKs to connected device
	$(BENCH) install

run:             ## execute experiment session (DEVICE=<id> SESSION=<k>)
	$(BENCH) run --device $(DEVICE) --session $(SESSION)

test:            ## unit tests for the analysis pipeline (synthetic fixtures only)
	cd analysis && $(PY) -m pytest -q

lint:
	cd analysis && $(PY) -m ruff check .

validate:        ## schema-check data/raw
	$(BENCH) validate data/raw

summarize: validate
	$(BENCH) summarize data/raw --out data/processed/summary.csv

compare: validate
	$(BENCH) compare data/raw --out data/processed/comparisons.csv

figures: summarize compare
	$(BENCH) figures --summary data/processed/summary.csv --comparisons data/processed/comparisons.csv \
	  --figures paper/figures --tables paper/tables

analyze: figures

paper:           ## needs a TeX distribution with latexmk (or upload paper/ to Overleaf)
	cd paper && latexmk -pdf -interaction=nonstopmode main.tex

clean:
	rm -f data/processed/*.csv
	cd paper && latexmk -C || true

# ---------------------------------------------------------------- Phase 2 (ADR-0011..0014)
phase2-assets:   ## protocol.json + knowledge base (priors from Phase 1 raw data) → app assets
	$(BENCH) export-protocol
	$(BENCH) knowledge-base data/raw

phase2-models:   ## manifest-phase2.yaml → app models.json; copies models/phase2/*.tflite + COCO inputs into the app
	$(BENCH) export-models --sync $(if $(LOCK),--lock $(LOCK),)

phase2-campaign: ## best_static / oracle / int8 agreement from Phase 2 calibration runs → app asset
	$(BENCH) validate data/raw/phase2
	$(BENCH) campaign-config data/raw/phase2/exp003

phase2-analyze:  ## controller comparisons, drift + overhead metrics, paper-phase2 figures/tables
	$(BENCH) validate data/raw/phase2
	$(BENCH) phase2-analyze data/raw/phase2/exp003 --recovery-tolerance $(RECOVERY_TOL)

phase1-macros:   ## Phase 1 headline numbers as LaTeX macros for the Phase 2 paper
	$(BENCH) phase1-macros data/raw

phase2-paper:    ## build paper-phase2/main.pdf (or upload paper-phase2/ to Overleaf)
	cd paper-phase2 && latexmk -pdf -interaction=nonstopmode main.tex
