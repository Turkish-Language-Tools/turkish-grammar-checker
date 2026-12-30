#!/usr/bin/env python3
"""Every complete official name must be silent; the special spellings must be flagged outside one."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pythonpath"))
from tr_grammar_institutions import _ONLY_IN_NAMES, _upper  # noqa: E402
from tr_grammar_instnames import INSTITUTIONS  # noqa: E402
from tr_grammar_rules import check_paragraph  # noqa: E402


def main():
    failures = []
    for name in INSTITUTIONS:
        for text in (f"Dün {name} açıklama yaptı.", f"{name} açıklama yaptı.", f"DÜN {_upper(name)} AÇIKLAMA YAPTI."):
            end = text.index(name if name in text else _upper(name)) + len(name)
            start = end - len(name)
            found = [f for f in check_paragraph(text) if f["start"] < end and f["end"] > start]
            if found:
                failures.append(f"{text!r}: {[(f['rule_id'], f['suggestions']) for f in found]}")
    for word in _ONLY_IN_NAMES:
        text = f"{word} konusu görüşüldü."
        if not any(f["rule_id"] == "kurum_adi_disi_yazim" for f in check_paragraph(text)):
            failures.append(f"Not flagged: {text!r}")
    for failure in failures[:40]:
        print("FAIL", failure)
    assert not failures, f"{len(failures)} failures"
    print(f"PASS: {len(INSTITUTIONS)} official names silent, {len(_ONLY_IN_NAMES)} spellings flagged outside them")


if __name__ == "__main__":
    main()
