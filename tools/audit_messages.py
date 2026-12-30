#!/usr/bin/env python3
"""Check that every rule message uses “…” outside and ‘…’ only inside “…”."""

import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pythonpath"))
import tr_grammar_rules as rules  # noqa: E402
from tr_grammar_common import turkish_quotes  # noqa: E402


EXAMPLES = (
    ("TDK yazımında ‘kâğıt’ sözcüğü", "TDK yazımında “kâğıt” sözcüğü"),
    ("'Tabi'nin 'uyruk' karşılığı", "“Tabi”nin “uyruk” karşılığı"),
    ("‘Türkiye’de de’ ayrı yazılır", "“Türkiye’de de” ayrı yazılır"),
    ("TDK'ye göre \"x 'y' z\" yazılır", "TDK’ye göre “x ‘y’ z” yazılır"),
    ("“Ali ‘geldi’ yazdı.”", "“Ali ‘geldi’ yazdı.”"),
)


def problems(msg):
    found = []
    if "'" in msg or '"' in msg:
        found.append("straight quote")
    depth = 0
    for ch in msg:
        depth += (ch == "“") - (ch == "”")
        if depth not in (0, 1):
            found.append("unbalanced “ ”")
            break
        if ch == "‘" and depth == 0:
            found.append("‘ outside “ ”")
    if depth:
        found.append("unbalanced “ ”")
    # A closing ’ outside “…” that is not an apostrophe between letters/digits.
    if re.search(r"(?<!\w)’|’(?!\w)", re.sub(r"“[^”]*”", "", msg)):
        found.append("stray ’")
    return found


def all_messages():
    for table in (
        rules.COMPILED_WORD_RULES, rules.COMPILED_DY_CASE_RULES, rules.COMPILED_DY_WORD_RULES, rules.COMPILED_AKSOY_RULES
    ):
        for row in table:
            for raw in (row[3], row[4]):
                yield row[0], raw, turkish_quotes(raw)
    with open(ROOT / "tests" / "grammar_cases.tsv", encoding="utf-8", newline="") as f:
        for case in csv.DictReader(f, delimiter="\t"):
            for finding in rules.check_paragraph(case["sentence"]):
                for msg in (finding["short_msg"], finding["full_msg"]):
                    if finding["rule_id"] not in rules.QUOTE_RULE_IDS:
                        yield finding["rule_id"], msg, msg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="print every message that changes")
    args = parser.parse_args()
    for raw, expected in EXAMPLES:
        assert turkish_quotes(raw) == expected, (raw, turkish_quotes(raw))
    seen = {}
    for rule_id, raw, msg in all_messages():
        seen.setdefault((rule_id, msg), raw)
    bad = [(rid, problems(msg), msg) for rid, msg in seen if problems(msg)]
    if args.show:
        for (rid, msg), raw in seen.items():
            if raw != msg:
                print(f"{rid}\n  - {raw}\n  + {msg}")
    for rid, why, msg in bad:
        print(f"BAD {rid} {why}: {msg}")
    print(f"{'FAIL' if bad else 'PASS'}: {len(seen)} messages, {len(bad)} with wrong quotes")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
