"""User choices for the grammar checker, kept as one JSON file in the LibreOffice profile (no UNO)."""

import json
import os
import tempfile

from tr_grammar_common import tr_lower

FILE_NAME = "turkish_language_tools.json"
CATEGORIES = ("grammar", "punctuation", "typography", "style", "pleonasm", "turkish_word")


class Settings:
    """disabled_rules: {rule_id: label}; ignored_words: {rule_id: [lowercase text]}."""

    def __init__(self, path=None):
        self.path = path
        self._stamp = None
        self._reset()

    def _reset(self):
        self.strict = False
        self.disabled_categories = set()
        self.disabled_rules = {}
        self.ignored_words = {}

    def load(self):
        """Re-read the file if it changed; a missing or damaged file means defaults."""
        try:
            stat = os.stat(self.path)
            stamp = (stat.st_mtime_ns, stat.st_size)
        except (OSError, TypeError):
            return self
        if stamp == self._stamp:
            return self
        self._stamp = stamp
        self._reset()
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.strict = bool(data.get("strict", False))
            self.disabled_categories = set(data.get("disabled_categories", ())) & set(CATEGORIES)
            self.disabled_rules = {str(k): str(v) for k, v in data.get("disabled_rules", {}).items()}
            self.ignored_words = {
                str(k): [str(w) for w in v] for k, v in data.get("ignored_words", {}).items()
            }
        except (OSError, ValueError, AttributeError, TypeError):
            self._reset()
        return self

    def save(self):
        if not self.path:
            return
        data = {
            "strict": self.strict,
            "disabled_categories": sorted(self.disabled_categories),
            "disabled_rules": self.disabled_rules,
            "ignored_words": {k: sorted(v) for k, v in self.ignored_words.items() if v},
        }
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix=FILE_NAME)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            os.unlink(tmp)
            raise

    def disable_rule(self, rule_id, label=""):
        self.disabled_rules[rule_id] = label or rule_id

    def enable_rule(self, rule_id):
        self.disabled_rules.pop(rule_id, None)

    def ignore_word(self, rule_id, word):
        words = self.ignored_words.setdefault(rule_id, [])
        if tr_lower(word) not in words:
            words.append(tr_lower(word))

    def unignore_word(self, rule_id, word):
        words = [w for w in self.ignored_words.get(rule_id, ()) if w != tr_lower(word)]
        if words:
            self.ignored_words[rule_id] = words
        else:
            self.ignored_words.pop(rule_id, None)

    def allows(self, finding, text):
        rule_id = finding["rule_id"]
        if rule_id in self.disabled_rules or finding["category"] in self.disabled_categories:
            return False
        word = tr_lower(text[finding["start"]:finding["end"]])
        return word not in self.ignored_words.get(rule_id, ())
