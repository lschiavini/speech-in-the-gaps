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
	$(MAKE) followup
report:
	$(PY) analysis.py
	$(PY) charts.py
	$(PY) language_report.py
test:
	$(PY) -m unittest
smoke:
	$(PY) verify.py
	$(PY) -c 'from engine import *;print(make("tiny").run(load(W/"jobs.wav")[432000:560000],0))'

.PHONY: languages followup new-audio new-decode new-profile new-report verify-release
new-audio:
	$(PY) sample2.py
	$(PY) gate2.py
new-decode:
	for n in $(MODELS); do $(PY) second.py $$n || exit 1; done
	$(PY) options2.py
	$(PY) common.py
	$(PY) state_probe.py > results/state-probe.json
	$(PY) replay_filter.py
	$(PY) control2.py
new-profile:
	clang -dynamiclib -Wl,-force_load,work/tinyasr/target/release/libtinyasr.a -o work/tinyresident.dylib
	$(PY) profile2.py
	$(PY) latency_report.py
new-report:
	for n in $(MODELS); do $(PY) second.py $$n --rescore || exit 1; done
	$(PY) audit.py
	$(PY) audit_followup.py
	$(PY) crosscheck.py
	$(PY) report2.py
	$(PY) verify_release.py results
followup:
	$(MAKE) new-audio
	$(MAKE) new-decode
	$(MAKE) new-profile
	$(MAKE) new-report
verify-release:
	$(PY) verify_release.py evidence

# Additional study. The historical targets and the pinned inference code stay intact.
.PHONY: validation-inputs validation-decode validation-scores validation-history validation-shared verify-validation
validation-inputs:
	$(PY) -m validation.weights --check
	for arm in accounts sounds panels; do $(PY) -m validation.select $$arm || exit 1; done
	$(PY) -m validation.provenance
	$(PY) -m validation.overlap
	$(PY) -m validation.archive_audit
	$(PY) -m validation.partitions --cached
	$(PY) -m validation.fields --cached --verify-scorer
validation-decode:
	$(PY) -m validation.run cpu sounds accounts panels
	$(PY) -m validation.run mlx sounds accounts panels
validation-scores:
	for arm in sounds accounts panels; do $(PY) -m validation.scoring $$arm && $(PY) -m validation.results $$arm --local || exit 1; done
	for arm in accounts panels; do $(PY) -m validation.separation $$arm && $(PY) -m validation.robustness $$arm --local || exit 1; done
	$(PY) -m validation.exposure --local
	$(PY) -m validation.unobserved sounds --local
	$(PY) -m validation.unobserved accounts --local
	$(PY) -m validation.grouped --local
validation-history:
	$(PY) -m validation.anchors controls
	$(PY) -m validation.anchors replays
	$(PY) -m validation.anchors summary
	$(PY) -m validation.rescore
	$(PY) -m validation.retrospective --local
	$(PY) -m validation.separation history
	$(PY) -m validation.robustness history --local
validation-shared:
	$(PY) -m validation.shared --local
verify-validation:
	$(PY) -m unittest test_validation
	$(PY) -m validation.verify
