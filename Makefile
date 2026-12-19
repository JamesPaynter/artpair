.DEFAULT_GOAL := test
PYTHON ?= python3
SPLIT ?= tune
EFFORT ?= high
LIMIT ?= 0
EVAL = $(PYTHON) -m obf.eval --effort $(EFFORT) --limit $(LIMIT)
DESC ?= data/desc_full.jsonl.gz
TARGET ?= 3850000

.PHONY: test pack deep dry-run tune eval summary

test:
	$(PYTHON) -m unittest discover -s tests -v

pack:
	$(PYTHON) -m obf.pack

deep:
	$(PYTHON) -m obf.deepen --desc $(DESC) --target-tokens $(TARGET)

dry-run:
	$(EVAL) --split $(SPLIT) --condition A --dry-run
	$(EVAL) --split $(SPLIT) --condition B --dry-run

tune:
	$(EVAL) --split tune --condition A
	$(EVAL) --split tune --condition B

eval:
	$(EVAL) --split eval --condition A
	$(EVAL) --split eval --condition B

summary:
	$(PYTHON) -m obf.eval --summary
