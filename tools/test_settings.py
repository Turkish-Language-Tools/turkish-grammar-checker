#!/usr/bin/env python3
"""Unit tests for persistent user choices and strict mode."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pythonpath"))
from tr_grammar_rules import check_paragraph  # noqa: E402
from tr_grammar_settings import Settings  # noqa: E402

SIYASI = "Siyasi parti kuruldu."


def rules(settings, text, **kw):
    return [f["rule_id"] for f in check_paragraph(text, **kw) if settings.allows(f, text)]


def main():
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "settings.json")
        s = Settings(path).load()
        assert rules(s, SIYASI) == ["nispet_i_missing"]

        # A word exception survives a restart, ignores case and leaves other words alone.
        s.ignore_word("nispet_i_missing", "Siyasi")
        s.save()
        s = Settings(path).load()
        assert rules(s, SIYASI) == [] and rules(s, "Yeni siyasi parti kuruldu.") == []
        assert rules(s, "Hukuki süreç başladı.") == ["nispet_i_missing"]
        s.unignore_word("nispet_i_missing", "siyasi")
        assert rules(s, SIYASI) == ["nispet_i_missing"] and s.ignored_words == {}

        s.disable_rule("nispet_i_missing", "Nispet eki")
        s.save()
        s = Settings(path).load()
        assert rules(s, SIYASI) == [] and s.disabled_rules == {"nispet_i_missing": "Nispet eki"}
        s.enable_rule("nispet_i_missing")
        s.disabled_categories.add("grammar")
        assert rules(s, SIYASI) == []

        # A damaged file falls back to defaults.
        Path(path).write_text("{broken", encoding="utf-8")
        assert rules(Settings(path).load(), SIYASI) == ["nispet_i_missing"]

    ambiguous = "Komutan askeri hastaneye götürdü. Otobüs 5 B durağında."
    assert rules(Settings(), ambiguous) == []
    assert rules(Settings(), ambiguous, strict=True) == ["nispet_i_missing", "typo_unit_nbsp"]
    print("PASS: settings and strict mode")


if __name__ == "__main__":
    main()
