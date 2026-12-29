"""Helpers shared by the Turkish grammar rule modules."""

WORD_BOUND_L = r"(?<![\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])"
WORD_BOUND_R = r"(?![\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])"

# 1-to-1 Turkish lowercase translation table (deduplicated).
# Avoids Python re.IGNORECASE conflating Turkish dotless 'ı' (U+0131) with 'i'/'I'
# and preserves exact character offsets so matches map 1:1 back to original text.
TR_LOWER_TABLE = str.maketrans(
    "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZÂÎÛQWX",
    "abcçdefgğhıijklmnoöprsştuüvyzâîûqwx",
)

APOS_CHARS = ("'", "\u2019", "\u2018")


def tr_lower(text):
    return text.translate(TR_LOWER_TABLE).lower()


def preserve_case(src, dst):
    if not src or not dst:
        return dst
    if src[0].isupper() and src[0] in "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZÂÎÛ":
        first = "İ" if dst[0] == "i" else ("I" if dst[0] == "ı" else dst[0].upper())
        return first + dst[1:]
    return dst


def overlaps(span, seen_spans):
    s, e = span
    for ps, pe in seen_spans:
        if s < pe and ps < e:
            return True
    return False
