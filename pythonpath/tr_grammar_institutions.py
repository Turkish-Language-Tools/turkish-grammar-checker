"""Official names of institutions: silent when complete (Makina Mühendisleri Odası), checked as usual otherwise."""

import re

from tr_grammar_common import APOS_CHARS, WORD_BOUND_L, WORD_BOUND_R, overlaps, tr_lower
from tr_grammar_instnames import INSTITUTIONS

_LETTERS = "a-zçğıöşüâîû"


def _upper(text):
    return text.replace("i", "İ").replace("ı", "I").upper()


# First word -> names (longest first), as written and in capitals.
_BY_FIRST = {}
for _name in sorted(INSTITUTIONS, key=len, reverse=True):
    for _form in (_name, _upper(_name)):
        _BY_FIRST.setdefault(re.match(r"\w+", _form).group(), []).append(_form)
_RE_WORD = re.compile(r"\b[A-ZÇĞİÖŞÜ]\w*")
_COMPILED = {}


def _name_regex(name):
    if name not in _COMPILED:
        # A suffix may follow with or without an apostrophe: Odası’nda, Üniversitesinde.
        suffix = f"(?:[{''.join(APOS_CHARS)}]?[{_LETTERS}{_upper(_LETTERS[3:])}A-Z]+)?"
        _COMPILED[name] = re.compile(f"({re.escape(name)})".replace(r"\ ", r"\s+") + suffix + WORD_BOUND_R)
    return _COMPILED[name]


def name_spans(text):
    """Spans of the complete official names in the text, without their suffixes."""
    spans = []
    for word in _RE_WORD.finditer(text):
        for name in _BY_FIRST.get(word.group(), ()):
            m = _name_regex(name).match(text, word.start())
            if m:
                spans.append(m.span(1))
                break
    return spans


# Spellings the dictionary accepts only because an official name has them -> TDK spelling.
_ONLY_IN_NAMES = {
    "Acentaları": "Acenteleri",
    "Atıksu": "Atık su",
    "Bankalararası": "Bankalar arası",
    "Cimnastik": "Jimnastik",
    "Demiryolları": "Demir yolları",
    "Demiryolu": "Demir yolu",
    "Etüd": "Etüt",
    "Etüdler": "Etütler",
    "Sosyaldemokrat": "Sosyal demokrat",
    "Standardları": "Standartları",
    "Taşkömürü": "Taş kömürü",
    "Yurtdışı": "Yurt dışı",
}
_FORMS = {**{_upper(k): (k, _upper(v)) for k, v in _ONLY_IN_NAMES.items()}, **{k: (k, v) for k, v in _ONLY_IN_NAMES.items()}}
_RE_ONLY = re.compile(
    WORD_BOUND_L + f"({'|'.join(sorted(_FORMS, key=len, reverse=True))})(?:['’‘]([{_LETTERS}]+))?" + WORD_BOUND_R
)


def check(text, add, url_spans):
    """Flag those spellings; add() drops the findings that lie inside a complete name."""
    for m in _RE_ONLY.finditer(text):
        if overlaps(m.span(), url_spans):
            continue
        word, fixed = _FORMS[m.group(1)]
        suffix = m.group(2) or ""
        if word == "Etüd" and suffix[:1] and suffix[0] in "aeıioöuü":
            fixed = fixed[:-1] + ("D" if fixed.isupper() else "d")  # etüt -> etüdü
        elif re.match(r"\s+[A-ZÇĞİÖŞÜ]", text[m.end():]) and not fixed.isupper():
            fixed = " ".join(w[0].replace("i", "İ").upper() + w[1:] for w in fixed.split())  # Demir Yolu Müzesi
        right = tr_lower(_ONLY_IN_NAMES[word])
        add(
            m.start(), m.end(), "kurum_adi_disi_yazim", "grammar",
            f"Yazım yanlışı: “{right}”",
            f"“{word}” yazımı yalnızca resmî kurum adının tamamında geçerlidir; bunun dışında “{right}” yazılır (TDK).",
            [fixed + suffix],
        )
