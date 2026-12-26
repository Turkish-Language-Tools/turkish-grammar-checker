# Turkish Grammar Checker

Zero-Java Python-UNO (Lightproof) Turkish grammar and style checker for LibreOffice covering TDK spelling, punctuation, pleonasms, translationese (“çeviri kokan Türkçe” / “güzel dil kullanımı”), and TDK Turkish equivalents for common foreign/corporate expressions.

## Layout

```text
.
├── Lightproof.py                  # LibreOffice Python-UNO Proofreader entry point
├── Lightproof.components          # UNO component descriptor
├── Linguistic.xcu                 # GrammarCheckerList registry entry
├── pythonpath/tr_grammar_rules.py # Pure-Python Turkish grammar & style rule engine
├── tests/grammar_cases.tsv        # Positive & zero-false-positive regression suite
├── tools/test_grammar.py          # Standalone unit test runner
├── Makefile
└── LICENSE.md                     # MPL-2.0
```

## Test

```sh
make test   # Run the pure-Python grammar & style regression suite
```

## Licensing

This repository and all included source files are licensed under the **Mozilla Public License v2.0 (MPL-2.0)** — see [LICENSE.md](LICENSE.md).
