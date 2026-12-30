#!/usr/bin/env python3
"""Unit tests for the problem-report links."""

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pythonpath"))
from tr_grammar_report import MAX_TEXT, false_alarm_url  # noqa: E402
from tr_grammar_rules import check_paragraph  # noqa: E402


def fields(url):
    assert url.isascii() and " " not in url
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def main():
    text = "Gizli müşteri Ayşe için kağıt & kalem aldık."
    f = next(f for f in check_paragraph(text) if f["rule_id"] == "sapka_kagit")
    url = false_alarm_url(f["rule_id"], text[f["start"]:f["end"]], f["suggestions"], "0.8.2", "26.8.3")
    assert fields(url) == {
        "template": "yanlis-uyari.yml", "title": "Yanlış uyarı: kağıt", "kural": "sapka_kagit",
        "isaretlenen": "kağıt", "oneri": "kâğıt", "surum": "0.8.2", "libreoffice": "26.8.3",
    }
    # Special characters stay inside their field; long text is cut.
    assert fields(false_alarm_url("r", "a&kural=x #1", ["ve"], "", ""))["isaretlenen"] == "a&kural=x #1"
    assert len(fields(false_alarm_url("r", "ş" * 5000, [], "", ""))["isaretlenen"]) == MAX_TEXT
    print("PASS: report links")


if __name__ == "__main__":
    main()
