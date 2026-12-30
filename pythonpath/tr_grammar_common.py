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


_QUOTE_OPEN_AFTER = " \t\n([{/–—-:;,.=+→“‘\"'"


def turkish_quotes(message):
    """Quote a message the Turkish way: “…” outside, ‘…’ only inside “…”; apostrophes become ’.

    Handles straight and curly input, and suffixes on quoted words ('Tabi'nin → “Tabi”nin).
    """

    def opens(i, end):
        return (i == 0 or message[i - 1] in _QUOTE_OPEN_AFTER) and i + 1 < end and not message[i + 1].isspace()

    def find_close(i, end):
        """Index of the quote closing the one at i, or -1 if it is a lone apostrophe."""
        if message[i] in "\"“":
            j = message.find("”" if message[i] == "“" else '"', i + 1, end)
            return j
        last_mid = -1
        for j in range(i + 1, end):
            if message[j] not in "'’‘":
                continue
            if message[j] == "‘" or opens(j, end) and message[j] == "'" and message[j - 1] in " \t([":
                if last_mid != -1:
                    return last_mid
                continue
            if j + 1 == end or not message[j + 1].isalnum():
                return j
            last_mid = j
        return last_mid

    def convert(start, end, depth):
        out = []
        i = start
        while i < end:
            ch = message[i]
            if ch in "\"“‘" or (ch == "'" and opens(i, end)):
                close = find_close(i, end)
                if close > i + 1:
                    left, right = "“”" if depth == 0 else "‘’"
                    out.append(left + convert(i + 1, close, depth + 1) + right)
                    i = close + 1
                    continue
                # A shortened message ('… değil, 'koyuverilm…') lost its closing quote.
                if close == -1 and depth == 0 and message.endswith("…"):
                    out.append("“" + convert(i + 1, end, 1) + "”")
                    return "".join(out)
            out.append("’" if ch == "'" else ch)
            i += 1
        return "".join(out)

    return convert(0, len(message), 0)
