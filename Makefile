PYTHON ?= $(shell command -v python3 >/dev/null 2>&1 && python3 -c "print('ok')" >/dev/null 2>&1 && echo python3 || echo /Library/Developer/CommandLineTools/usr/bin/python3)

.PHONY: all lexicon places institutions test

all: test

test:
	$(PYTHON) tools/test_grammar.py --cases tests/grammar_cases.tsv
	$(PYTHON) tools/test_settings.py
	$(PYTHON) tools/audit_messages.py
	$(PYTHON) tools/test_report.py
	$(PYTHON) tools/test_institutions.py

# Regenerate the word lists (needs the turkish-thesaurus checkout).
THES_IDX ?= ../turkish-thesaurus/th_tr_TR_v2.idx
lexicon:
	$(PYTHON) tools/build_lexicon.py --thes-idx "$(THES_IDX)"

# Regenerate the English place-name table (needs the turkish-spellcheck checkout).
PLACES ?= ../turkish-spellcheck/data/tr_places.tsv
places:
	$(PYTHON) tools/build_places.py --places "$(PLACES)"

# Regenerate the list of official institution names (needs the turkish-spellcheck checkout).
INSTITUTIONS ?= ../turkish-spellcheck/data/tr_institutions.tsv
institutions:
	$(PYTHON) tools/build_institutions.py --institutions "$(INSTITUTIONS)"
