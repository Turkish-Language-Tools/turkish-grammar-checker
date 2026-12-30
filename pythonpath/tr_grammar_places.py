"""English spellings of place names in Turkish text: Warsaw'a -> Varşova'ya, Chelyabinsk -> Çelyabinsk."""

import re

from tr_grammar_common import WORD_BOUND_L, WORD_BOUND_R, overlaps, tr_lower
from tr_grammar_placenames import ENGLISH_PLACES

# Suffix patterns: I = ı/i/u/ü, A = a/e, D = d/t; (x) = buffer letter used after a vowel.
_PATTERNS = (
    "(y)I", "(y)A", "DA", "DAn", "(n)In", "(y)lA", "DAki", "DAkI", "DAkiler", "(n)Inki", "DIr", "DAyIm", "DAyIz", "DAydI",
    "DAydIm", "DAydIk", "DAymIş", "DAysA", "DAyken", "DAndIr", "(y)sA", "(y)dI", "(y)mIş",
)
_LI_ENDINGS = ("", "yI", "yA", "nIn", "DA", "DAn", "ylA", "DIr", "yIm", "yIz", "lAr", "lArI", "lArIn", "lArA", "lArDA", "lArDAn", "lArlA")
_VOWELS = {"a": "ıa", "ı": "ıa", "o": "ua", "u": "ua", "e": "ie", "i": "ie", "ö": "üe", "ü": "üe", "â": "ıa", "î": "ie", "û": "ua"}
# Possessive compounds take n instead of y: Fildişi Sahili'ne.
_POSSESSIVE = ("Adaları", "Adası", "Cumhuriyeti", "Sahili", "Emirlikleri", "Devletleri", "Polinezyası", "Guyanası", "Ginesi", "Samoası")


def _surfaces(pattern):
    """Every spelling a writer may use, right or wrong for the English name."""
    out = {""}
    for ch in pattern.replace("(y)", "Y").replace("(n)", "N"):
        options = {"I": "ıiuü", "A": "ae", "D": "dt", "Y": ("", "y"), "N": ("", "n")}.get(ch, ch)
        out = {s + o for s in out for o in options}
    return out


_SUFFIXES = {}
for _p in _PATTERNS:
    for _s in _surfaces(_p):
        _SUFFIXES.setdefault(_s, _p)
_LI_SUFFIXES = {s: end for end in _LI_ENDINGS for s in _surfaces("lI" + end)}


def _harmony(word):
    return next((_VOWELS[c] for c in reversed(tr_lower(word)) if c in _VOWELS), "ie")


def _fill(pattern, stem, harmony):
    """Attach a pattern to a stem that ends in stem[-1], returning only the suffix."""
    high, low = harmony
    vowel = tr_lower(stem)[-1] in _VOWELS
    buffer = "n" if stem.endswith(_POSSESSIVE) else "y"
    if stem.endswith(_POSSESSIVE) and pattern.startswith("D"):
        pattern = "n" + pattern
    if pattern in ("(y)lA", "(y)sA", "(y)dI", "(y)mIş"):
        buffer = "y"
    pattern = pattern.replace("(y)", buffer if vowel else "").replace("(n)", "n" if vowel else "")
    out = ""
    for ch in pattern:
        if ch == "I":
            # A low vowel inside the suffix resets rounding: Londra'daydı, Üsküp'teydi.
            ch = high if not any(c in "ae" for c in out) else ("ı" if low == "a" else "i")
        elif ch == "D":
            ch = "t" if (out or tr_lower(stem))[-1] in "çfhkpsşt" else "d"
        elif ch == "A":
            ch = low
        out += ch
    return out


def turkish_form(name, demonym, suffix):
    """'Varşova' + the suffix of Warsaw'a -> Varşova’ya; None when the suffix is unknown."""
    if not suffix:
        return name
    if suffix in _LI_SUFFIXES:
        return demonym + _fill(_LI_SUFFIXES[suffix], demonym, _harmony(demonym)) if demonym else None
    if suffix not in _SUFFIXES:
        return None
    # The -lı form knows irregular harmony: Senegalli -> Senegal'e.
    harmony = _harmony(demonym if demonym.startswith(name) else name)
    return name + "’" + _fill(_SUFFIXES[suffix], name, harmony)


def _key(text):
    return re.sub(r"\s+", " ", text.replace("İ", "i").replace("ı", "i").replace("’", "'").lower())


_BY_KEY = {_key(en): (en, *names) for en, names in ENGLISH_PLACES.items()}
_NAMES = "|".join(re.escape(k).replace(r"\ ", " ").replace(" ", r"\s+") for k in sorted(_BY_KEY, key=len, reverse=True))
_NAMES = _NAMES.replace("i", "[iı]").replace("'", "['’]")
_LETTERS = "a-zçğıöşüâîû"
_RE_PLACE = re.compile(
    WORD_BOUND_L + rf"(?<![-./@#’'])({_NAMES})(?:(['’‘])([{_LETTERS}]+)|((?:[dt][ae]|l[ıiuü]|n[ıiuü]n)[{_LETTERS}]*))?" + WORD_BOUND_R
)
# Sentence openers after which a capitalized place name is not part of a longer name.
_OPENERS = frozenset(
    "ablam ailem annem arkadaşım babam bence eşim genellikle hatta herkes kardeşim nihayet oradan bir iki sadece sence tekrar "
    "uzun yalnızca yarım yıllarca yıllardır ayrıca bazı birkaç buradan bunun onun benim senin bizim sizin sonradan özellikle üstelik "
    "acaba ama ancak artık ay bana bazen belki ben biz bir birçok bu bugün burada bütün çoğu çünkü daha dün eğer en eski evet "
    "fakat geçen gelecek hafta hayır hem hep her hiç için ilk işte kimse ne neden nerede niye o onlar orada önce sabah sen siz "
    "sonra sonunda sonuçta şimdi şu şubatta tabiî tabii tüm ve veya ya yarın yaz yazın yeni yine yoksa".split()
)
# Also Turkish words (Kabul edildi, Gaza bastı): flagged only before an apostrophe.
_TURKISH_WORDS = frozenset({"Kabul", "Gaza", "Tirana", "Kassala", "Oman"})
# Words that make the name part of a foreign title: University of Warsaw, The London Eye, Tour de France.
_FOREIGN = frozenset("of the in at from to and for new de la le du van von visit air bank radio hotel fc ac".split())


def _in_longer_name(text, start, end, has_suffix):
    before = re.search(r"([\w&.]+)\s+$", text[:start])
    if before:
        word = before.group(1)
        opens = not text[:before.start()].strip() or text[:before.start()].rstrip()[-1] in ".!?…:“\"‘("
        if tr_lower(word) in _FOREIGN or word == "&":
            return True
        turkish = tr_lower(word) in _OPENERS or re.search("[çğışöü]", tr_lower(word))
        if word[0].isupper() and not word.endswith(".") and not (opens and turkish):
            return True
    if has_suffix:
        return False
    return re.match(r"\s+(?:[A-ZÇĞİÖŞÜ&]|of\b|and\b)|[-/.@]\w", text[end:]) is not None


def check(text, text_lower, add, url_spans):
    all_caps = text == text.upper()
    for m in _RE_PLACE.finditer(text_lower):
        if overlaps(m.span(), url_spans):
            continue
        original = text[m.start(1):m.end(1)]
        suffix = m.group(3) or m.group(4) or ""
        english, name, demonym = _BY_KEY[_key(original)]
        # 'ı' never occurs in an English spelling; only a capital I is folded to i.
        if tr_lower(original) == tr_lower(name) or "ı" in original:
            continue
        capital = original[0].isupper()
        # Lowercase 'china', 'turkey' are ordinary English words unless a Turkish suffix follows an apostrophe.
        if not m.group(2) and (not capital or english in _TURKISH_WORDS):
            continue
        if not all_caps and _in_longer_name(text, m.start(), m.end(), bool(suffix)):
            continue
        fixed = turkish_form(name, demonym, suffix)
        if fixed and len(original) > 1 and original.isupper():
            fixed = fixed.replace("i", "İ").replace("ı", "I").upper() if text[m.start():m.end()].isupper() else (
                name.replace("i", "İ").replace("ı", "I").upper() + fixed[len(name):] if fixed.startswith(name) else fixed
            )
        add(
            m.start(), m.end(), "yer_adi_ingilizce", "turkish_word",
            f"Yer adının Türkçesi: “{fixed or name}”",
            f"“{english}” İngilizce yazımdır; Türkçede “{name}” yazılır ve ekler buna göre gelir.",
            [fixed] if fixed else [],
        )
