#!/usr/bin/env python3
"""Unit test suite for the pure-Python Turkish grammar & style rule engine."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pythonpath"))
import tr_grammar_rules  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Test Turkish grammar/style rules")
    parser.add_argument("--cases", type=Path, default=Path("tests/grammar_cases.tsv"))
    args = parser.parse_args()

    with open(args.cases, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))

    pos_total = pos_pass = neg_total = neg_pass = 0
    failures = []
    cat_counts = Counter()

    for row in rows:
        kind = row["kind"]
        sent = row["sentence"]
        exp_rule = row["expected_rule"]
        exp_sugg = row["expected_sugg"]
        findings = tr_grammar_rules.check_paragraph(sent)

        # Verify offsets are valid and non-overlapping
        prev_end = -1
        for fl in findings:
            assert 0 <= fl["start"] < fl["end"] <= len(sent), f"Bad span in {sent!r}: {fl}"
            assert fl["start"] >= prev_end, f"Overlapping span in {sent!r}: {findings}"
            prev_end = fl["end"]
            cat_counts[fl["category"]] += 1

        if kind == "pos":
            pos_total += 1
            matched = [fl for fl in findings if fl["rule_id"] == exp_rule]
            if not matched:
                failures.append(f"MISS [{exp_rule}] in {sent!r} (got {[x['rule_id'] for x in findings]})")
                continue
            if exp_sugg and not any(exp_sugg in m["suggestions"] for m in matched):
                failures.append(
                    f"BAD SUGG [{exp_rule}] in {sent!r}: expected {exp_sugg!r}, got {[m['suggestions'] for m in matched]}"
                )
                continue
            pos_pass += 1
        else:
            neg_total += 1
            if findings:
                failures.append(f"FALSE POS in {sent!r}: {[(x['rule_id'], sent[x['start']:x['end']]) for x in findings]}")
                continue
            neg_pass += 1

    print(f"Positive cases: {pos_pass}/{pos_total} passed")
    print(f"Negative cases: {neg_pass}/{neg_total} passed (0 false positives required)")
    print(f"Rule hits by category: {dict(sorted(cat_counts.items()))}")

    if failures:
        print("\nFAILURES:")
        for msg in failures:
            print(f"  - {msg}")
        return 1

    print("\nAll grammar & style test cases passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
