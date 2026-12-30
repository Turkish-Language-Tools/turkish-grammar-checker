# Turkish Grammar Checker

Zero-Java Python-UNO (Lightproof) Turkish grammar and style checker for LibreOffice covering TDK spelling, punctuation, pleonasms, translationese (“çeviri kokan Türkçe” / “güzel dil kullanımı”), and TDK Turkish equivalents for common foreign/corporate expressions.

## Layout

```text
.
├── Lightproof.py                  # LibreOffice Python-UNO Proofreader entry point
├── Lightproof.components          # UNO component descriptor
├── Linguistic.xcu                 # GrammarCheckerList registry entry
├── Jobs.xcu, OptionsDialog.xcu    # Context-menu job and options page registration
├── dialog/options.xdl             # Options page
├── pythonpath/tr_grammar_rules.py # Pure-Python Turkish grammar & style rule engine
├── pythonpath/tr_grammar_*.py     # de/da, ki, Roman numeral, nispet, number rules; settings; word lists
├── data/*_nouns.txt               # Curated nouns for tools/build_lexicon.py (`make lexicon`)
├── tests/grammar_cases.tsv        # Positive & zero-false-positive regression suite
├── tools/test_grammar.py          # Standalone unit test runner
├── Makefile
└── LICENSE.md                     # MPL-2.0
```

## Test

```sh
make test   # Run the pure-Python grammar & style regression suite
make places # Regenerate the English place-name table from turkish-spellcheck/data/tr_places.tsv
make institutions # Regenerate the official institution names from turkish-spellcheck/data/tr_institutions.tsv
```

## Reporting problems

Please report problems in the [extension repository](https://github.com/Turkish-Language-Tools/libreoffice-turkish-extension/issues/new/choose), which collects reports for all components.

## Licensing

This repository and all included source files are licensed under the **Mozilla Public License v2.0 (MPL-2.0)** — see [LICENSE.md](LICENSE.md).
