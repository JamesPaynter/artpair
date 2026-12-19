.DEFAULT_GOAL := test
PYTHON ?= python3
SPLIT ?= tune
EFFORT ?= high
LIMIT ?= 0
EVAL = $(PYTHON) -m obf.eval --effort $(EFFORT) --limit $(LIMIT)
DESC ?= data/desc_full.jsonl.gz
TARGET ?= 3850000
CUT ?= 0
N ?= 0
SHARD ?= 0/1
APP ?= 13330607

.PHONY: test pack deep dry-run tune eval summary size-step eval-a eval-b requote search

test:
	$(PYTHON) -m unittest discover -s tests -v

pack:
	$(PYTHON) -m obf.pack

# CUT=0 fits the description cut to TARGET; CUT=8528 rebuilds the committed deep corpus.
deep:
	$(PYTHON) -m obf.deepen --desc $(DESC) --target-tokens $(TARGET) --cut $(CUT)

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

# Size step: application 13330607 alone, whole-corpus arm, N patents (N=0: the full corpus).
# It is the 4th of the eval split, so --limit 4 --shard 3/4 runs only it. Writes
# runs/eval/A-eval.shard3of4.n<N>.json, or A-eval.shard3of4.json for N=0.
size-step:
	$(PYTHON) -m obf.eval --effort $(EFFORT) --split eval --condition A --limit 4 --shard 3/4 --corpus-limit $(N)

# One arm, or one shard of it with SHARD=i/n. The default SHARD=0/1 is the whole run.
eval-a:
	$(EVAL) --split $(SPLIT) --condition A --shard $(SHARD)

eval-b:
	$(EVAL) --split $(SPLIT) --condition B --shard $(SHARD)

# Serial: one stage 2 call at a time, more than 2 hours per arm of new calls. For replays only,
# e.g. rewriting the files from the archive. New calls run as shards: colab.md cell 9.
requote:
	$(PYTHON) -m obf.requote --split $(SPLIT) --condition A --desc $(DESC)
	$(PYTHON) -m obf.requote --split $(SPLIT) --condition B --desc $(DESC)

search:
	$(PYTHON) -m obf.search --app-id $(APP) --effort $(EFFORT)
