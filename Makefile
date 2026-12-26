PYTHON ?= $(shell command -v python3 >/dev/null 2>&1 && python3 -c "print('ok')" >/dev/null 2>&1 && echo python3 || echo /Library/Developer/CommandLineTools/usr/bin/python3)

.PHONY: all test

all: test

test:
	$(PYTHON) tools/test_grammar.py --cases tests/grammar_cases.tsv
