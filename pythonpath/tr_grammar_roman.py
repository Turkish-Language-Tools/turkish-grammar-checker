"""Turkish Roman numeral rules."""

import re

from tr_grammar_common import overlaps

# --- Turkish Roman numeral rules ---
_ROMAN_VAL = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_ROMAN_CANON_RE = re.compile(r"^M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


def _roman_to_int(s):
    total = 0
    prev = 0
    for ch in reversed(s):
        v = _ROMAN_VAL[ch]
        total += -v if v < prev else v
        prev = v
    return total


def _int_to_roman(n):
    if not (1 <= n <= 3999):
        return None
    vals = (
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    )
    out = []
    for v, sym in vals:
        c, n = divmod(n, v)
        if c:
            out.append(sym * c)
    return "".join(out)


def _is_canonical_roman(s):
    return bool(s) and bool(_ROMAN_CANON_RE.match(s))


_ROMAN_CONTEXT_WORDS = (
    r"yüzyıl|yy\.?|Dünya|Savaşı|Balkan|İnönü|Bölüm|Cilt|Madde|Kısım|Fasıl|"
    r"Murat|Mehmet|Selim|Mahmut|Abdülhamit|Süleyman|Ahmet|Mustafa|Osman|Orhan|"
    r"Bayezit|Henry|Louis|Elizabeth|Charles|George|John|Paul|Pius|Benedict|Leo"
)
# Roman numerals corrupted with Turkish dotted 'İ' (e.g., İİ., İV., XVİİİ., XXİ., İ. Dünya Savaşı).
RE_ROMAN_DOTTED_I = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])([İIVXLCDM]*İ[İIVXLCDM]*)(?=\.|['\u2019]|(?=[ \t]+(?:"
    + _ROMAN_CONTEXT_WORDS + r")\b))"
)
# Non-canonical Roman numerals (IIII, VV, VIIII, XXXX, LL, CCCC, DD, LXXXX, DCCCC) in Roman context.
RE_ROMAN_INVALID = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])([IVXLCDM]{2,})(?=\.|['\u2019]|[ \t]+(?:"
    + _ROMAN_CONTEXT_WORDS + r")\b)"
)
# Canonical Roman numeral missing period before 'yüzyıl', 'yy.', 'Dünya Savaşı', etc.
RE_ROMAN_MISSING_DOT = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))"
    r"([ \t]+)(yüzyıl[a-zçğıöşü]*|yy\.|Dünya[ \t]+Savaşı|Balkan[ \t]+Savaşı|İnönü[ \t]+Savaşı)"
)
# Missing space after dot in Roman numerals (e.g., XIV.yüzyıl -> XIV. yüzyıl, II.Dünya -> II. Dünya).
RE_ROMAN_SPACE_AFTER_DOT = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))\."
    r"(?=(?:yüzyıl|yy\.|Dünya|Balkan|İnönü|Bölüm|Cilt|Madde|Kısım|Fasıl|"
    r"Murat|Mehmet|Selim|Mahmut|Abdülhamit|Süleyman|Ahmet|Mustafa|Osman|Orhan|Bayezit|Louis|Elizabeth|Henry|Charles|George))"
)
# TDK: ordinal Roman numeral takes dot OR apostrophe suffix, never both (II.'nci -> II’nci).
RE_ROMAN_DOT_APOS = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))"
    r"\.['\u2019\u2018]([a-zçğıöşü]+)"
)


# Acronyms made of Roman digits; never read as malformed numerals.
_ROMAN_LOOKALIKES = frozenset({"DVD", "LCD", "CCD", "DVI", "DLL", "MIDI", "VLC", "LLC", "MMC", "CDC"})
_ROMAN_CONTEXT_AFTER = re.compile(r"\.?[ \t]*(?:" + _ROMAN_CONTEXT_WORDS + r")\b")
_ROMAN_OVERLONG = re.compile(r"I{4}|X{4}|C{4}")


def check(text, text_lower, add, url_spans):
    # 3d. Turkish Roman numeral rules (runs before RE_APOSTROPHE and punctuation spacing).
    for m in RE_ROMAN_DOTTED_I.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        raw_rn = m.group(1)
        fixed_rn = raw_rn.replace("İ", "I")
        if not _is_canonical_roman(fixed_rn):
            continue
        # Single 'İ.' can be a person's initial (e.g., "İ. Yılmaz"); require Roman context word.
        if raw_rn == "İ":
            after = text[m.end():m.end() + 24]
            if not re.match(r"^\.?[ \t]+(?:" + _ROMAN_CONTEXT_WORDS + r")\b", after):
                continue
        add(
            m.start(), m.end(),
            "roman_turkish_dotted_i", "grammar",
            f"Romen rakamında noktasız ‘I’ kullanılır: ‘{fixed_rn}’",
            "Romen rakamlarında Türkçe noktalı ‘İ’ değil, noktasız ‘I’ kullanılır (örn. II. Dünya Savaşı, XVIII. yüzyıl).",
            [fixed_rn],
        )

    for m in RE_ROMAN_INVALID.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        raw_rn = m.group(1)
        if _is_canonical_roman(raw_rn) or raw_rn in _ROMAN_LOOKALIKES:
            continue
        # Without 'yüzyıl', 'Savaşı' etc. only unmistakable runs such as VIIII are numerals.
        if not _ROMAN_OVERLONG.search(raw_rn) and not _ROMAN_CONTEXT_AFTER.match(text, m.end()):
            continue
        val = _roman_to_int(raw_rn)
        canon = _int_to_roman(val)
        if not canon or canon == raw_rn:
            continue
        add(
            m.start(), m.end(),
            "roman_invalid_canonical", "grammar",
            f"Geçersiz Romen rakamı: ‘{canon}’",
            f"‘{raw_rn}’ standart Romen rakamı yazımına uymuyor; doğru biçim ‘{canon}’ ({val}) olmalıdır.",
            [canon],
        )

    for m in RE_ROMAN_DOT_APOS.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        rn, suf = m.group(1), m.group(2)
        if not rn:
            continue
        add(
            m.start(), m.end(),
            "roman_dot_apostrophe", "punctuation",
            f"Nokta ve kesme birlikte kullanılmaz: ‘{rn}\u2019{suf}’",
            "TDK kuralına göre sıra sayılarına gelen ek kesme işaretiyle ayrıldığında ayrıca nokta konmaz (örn. II’nci, IV’üncü).",
            [f"{rn}\u2019{suf}"],
        )

    for m in RE_ROMAN_MISSING_DOT.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        rn, sp, nxt = m.group(1), m.group(2), m.group(3)
        if not rn:
            continue
        add(
            m.start(1), m.end(1),
            "roman_missing_dot", "punctuation",
            f"Sıra bildiren Romen rakamından sonra nokta: ‘{rn}.’",
            "TDK kuralına göre yüzyıl, savaş ve sıra bildiren Romen rakamlarından sonra nokta konur (örn. XIV. yüzyıl, II. Dünya Savaşı).",
            [f"{rn}."],
        )

    for m in RE_ROMAN_SPACE_AFTER_DOT.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        rn = m.group(1)
        if not rn:
            continue
        add(
            m.start(), m.end(),
            "roman_space_after_dot", "punctuation",
            f"Noktadan sonra boşluk: ‘{rn}. ’",
            "Romen rakamındaki noktadan sonra bir boşluk bırakılır (örn. XIV. yüzyıl, II. Dünya Savaşı).",
            [f"{rn}. "],
        )
