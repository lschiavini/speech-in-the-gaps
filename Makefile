SHELL := /bin/bash
PY := .venv/bin/python
MODELS := tiny parakeet moonshine k110 global v3 small distil turbo large
export HF_HUB_OFFLINE := 1
.PHONY: setup benchmark hallucinations reproduce report test profile smoke
setup:
	HF_HUB_OFFLINE=0 bash setup.sh
hallucinations:
	$(PY) probe.py > results/probe.json
	$(PY) control.py gate
	for n in $(MODELS); do $(PY) pause.py $$n || exit 1; done
	$(PY) pause.py turbo stream
	$(PY) independent.py
	bash followup.sh
benchmark:
	$(PY) verify.py
	bash suite.sh $(MODELS)
	$(PY) stock.py
languages:
	bash language_setup.sh
	bash language_suite.sh $(MODELS)
	$(PY) language_report.py
profile:
	test ! -e results/timing.jsonl
	bash profile.sh
reproduce:
	$(MAKE) setup
	$(MAKE) test
	$(MAKE) hallucinations
	$(MAKE) benchmark
	$(MAKE) languages
	$(MAKE) profile
	$(MAKE) report
report:
	$(PY) analysis.py
	$(PY) charts.py
	$(PY) language_report.py
test:
	$(PY) -m unittest
smoke:
	$(PY) verify.py
	$(PY) -c 'from engine import *;print(make("tiny").run(load(W/"jobs.wav")[432000:560000],0))'
