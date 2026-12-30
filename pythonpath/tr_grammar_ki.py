"""Turkish ki conjunction vs. suffix -ki rules."""

import re

from tr_grammar_common import WORD_BOUND_L, WORD_BOUND_R, overlaps, preserve_case, tr_lower
from tr_grammar_deda import _SAFE_PAST_VERBS_A, _SAFE_PAST_VERBS_E
from tr_grammar_lexicon import DEDA_NOUNS

# --- Turkish 'ki' (bağlaç vs. sıfat yapan -ki vs. ilgi zamiri -ki) rules & guards ---
_KI_SUFFIX_TAIL = r"(?:kiler(?:[ei]|d[ae]n?|in)?|kin(?:i|e|de|den|in)?|ki)"
_KI_TIME_FIX_MAP = {
    "dün ki": "dünkü", "dün kü": "dünkü", "dünki": "dünkü",
    "bugün ki": "bugünkü", "bugün kü": "bugünkü", "bugünki": "bugünkü",
    "bu günkü": "bugünkü", "bu günki": "bugünkü", "bu gün kü": "bugünkü",
    "öbür ki": "öbürkü", "öbür kü": "öbürkü", "öbürki": "öbürkü",
}
RE_KI_TIME_HARMONY = re.compile(
    WORD_BOUND_L + r"(" + "|".join(sorted(_KI_TIME_FIX_MAP, key=len, reverse=True)) + r")" + WORD_BOUND_R,
    re.UNICODE,
)
_KI_TIME_LOC_BASES = (
    "yarın", "şimdi", "önce", "sonra", "evvel", "demin", "sabah", "akşam",
    "gece", "öğle", "geçen", "öte", "beri", "karşı", "aşağı", "yukarı",
)
RE_KI_TIME_LOC_AYRI = re.compile(
    WORD_BOUND_L + r"(" + "|".join(_KI_TIME_LOC_BASES) + r")[ \t]+(" + _KI_SUFFIX_TAIL + r")" + WORD_BOUND_R,
    re.UNICODE,
)
# Locative -da/-de/-ta/-te + separate -ki (e.g., "evde ki", "masada kiler", "Türkiye'de ki").
RE_KI_LOC_AYRI = re.compile(
    WORD_BOUND_L
    + r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9]+(?:['\u2019\u2018](?:da|de|ta|te)|(?:da|de|ta|te)))[ \t]+("
    + _KI_SUFFIX_TAIL + r")"
    + WORD_BOUND_R,
    re.UNICODE,
)
RE_KI_CORRELATIVE_BEFORE = re.compile(r"\b(?:(?:öyle|böyle|şöyle)\s+(?:bir\s+)?|o\s+kadar\s+|ne\s+kadar\s+)$", re.IGNORECASE)
# Unambiguous genitive pronouns / possessives / ProperNoun'nın + separate -ki.
_KI_GENITIVE_PRONOUNS = (
    "benim", "senin", "onun", "bizim", "sizin", "onların", "kimin", "bunun", "şunun",
    "kendimin", "kendinin", "kendisinin", "kendimizin", "kendinizin", "kendilerinin",
    "birinin", "başkasının", "herkesin", "hiçbirinin", "kimsenin", "ötekinin",
    "berikinin", "diğerinin", "öncekinin", "sonrakinin", "babamın", "annemin",
    "kardeşimin", "arkadaşımın", "eşimin", "evimin", "işimin", "arabanın",
    "evin", "okulun", "ülkenin", "şehrin", "insanın", "çocuğun", "kadının",
    "adamın", "öğrencinin",
)
_KI_LOC_AYRI_EXCL = DEDA_NOUNS | frozenset({
    "de", "da", "elbette", "hatta", "yoksa", "acaba", "keşke", "işte", "sözde",
    "azda", "buda", "şuda", "hâlâ", "hala", "amada", "kısaca", "açıkça", "gerçi",
})
RE_KI_GEN_AYRI = re.compile(
    WORD_BOUND_L
    + r"(?:([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9]+['\u2019\u2018](?:n[ıiuü]n|[ıiuü]n|[ıiuü]m))|([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]+))[ \t]+("
    + _KI_SUFFIX_TAIL + r")"
    + WORD_BOUND_R,
    re.UNICODE,
)
_KI_GENITIVE_PRONOUNS_SET = frozenset(_KI_GENITIVE_PRONOUNS)
# Merged conjunction 'ki' after unambiguous discourse words & finite verbs.
_MERGED_KI_MAP = {
    "demekki": "demek ki",
    "kaldıki": "kaldı ki",
    "varki": "var ki",
    "yokki": "yok ki",
    "öyleki": "öyle ki",
    "böyleki": "böyle ki",
    "şöyleki": "şöyle ki",
    "elbetki": "elbet ki",
    "elbetteki": "elbette ki",
    "şuki": "şu ki",
    "buki": "bu ki",
    "oki": "o ki",
    "kimki": "kim ki",
    "nasılki": "nasıl ki",
    "nedenki": "neden ki",
    "hemki": "hem ki",
    "muhakkakki": "muhakkak ki",
    "şüphesizki": "şüphesiz ki",
    "kesinki": "kesin ki",
    "aşikârki": "aşikâr ki",
    "sanırımki": "sanırım ki",
    "korkarımki": "korkarım ki",
    "umarımki": "umarım ki",
    "dilerimki": "dilerim ki",
    "değilki": "değil ki",
    "hattaki": "hatta ki",
    "gerçiki": "gerçi ki",
    "bilki": "bil ki",
    "unutmaki": "unutma ki",
    "anlaşılanki": "anlaşılan ki",
}
RE_MERGED_KI_FIXED = re.compile(
    WORD_BOUND_L + r"(" + "|".join(sorted(_MERGED_KI_MAP, key=len, reverse=True)) + r")" + WORD_BOUND_R,
    re.UNICODE,
)
RE_MERGED_KI_VERB = re.compile(
    WORD_BOUND_L
    + r"("
    + r"[a-zçğıöşüâîû]{2,}[dt][ıiuü]r"
    + r"|[a-zçğıöşüâîû]{2,}yor(?:um|sun|uz|sunuz|lar)?"
    + r"|[a-zçğıöşüâîû]{2,}m[ıiuü]ş(?:[ıiuü]m|s[ıiuü]n|[ıiuü]z|s[ıiuü]n[ıi]z|l[ae]r)?"
    + r"|[a-zçğıöşüâîû]{2,}m[ae]l[ıi](?:y[ıi]m|s[ıi]n|y[ıi]z|s[ıi]n[ıi]z|l[ae]r)?"
    + r"|[a-zçğıöşüâîû]{2,}(?:se(?:m|n|k|ler|niz)?|sa(?:m|n|k|lar|nız)?)"
    + r"|(?:(?:" + "|".join(_SAFE_PAST_VERBS_E) + r")(?:m|n|k|niz|ler)?)"
    + r"|(?:(?:" + "|".join(_SAFE_PAST_VERBS_A) + r")(?:m|n|k|nız|lar)?)"
    + r")(ki)"
    + WORD_BOUND_R,
    re.UNICODE,
)
_MERGED_KI_VERB_EXCL = frozenset({"kawasaki", "kavasaki", "nagasaki", "çigasaki", "şimonoseki", "dımışki", "haseki", "imsaki", "mademki", "oysaki", "meğerki", "bıldırki", "iltisaki"})


def check(text, text_lower, add, url_spans):
    # 3c. Turkish 'ki' (bağlaç vs. sıfat yapan -ki vs. ilgi zamiri -ki) rules (before RE_APOSTROPHE).
    for m in RE_KI_TIME_HARMONY.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, _KI_TIME_FIX_MAP[m.group(1)])
        add(
            m.start(), m.end(),
            "ki_zaman_harmony", "grammar",
            f"Bitişik ve ünlü uyumlu yazım: ‘{sugg}’",
            "TDK kuralına göre ‘dünkü’, ‘bugünkü’ ve ‘öbürkü’ sözcükleri bitişik ve ‘-kü’ ile yazılır.",
            [sugg],
        )

    for m in RE_KI_TIME_LOC_AYRI.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, f"{m.group(1)}{m.group(2)}")
        add(
            m.start(), m.end(),
            "ki_ayri_ek", "grammar",
            f"Sıfat yapan ‘-ki’ bitişik yazılır: ‘{sugg}’",
            "Zaman ve yer bildiren sözcüklere gelen sıfat yapan ‘-ki’ eki bitişik yazılır (örn. yarınki, şimdiki, önceki, akşamki).",
            [sugg],
        )

    for m in RE_KI_LOC_AYRI.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        base_orig, ki_orig = m.group(1), m.group(2)
        base_l = tr_lower(base_orig)
        if base_l in _KI_LOC_AYRI_EXCL:
            continue
        ki_l = tr_lower(ki_orig)
        before = text[max(0, m.start() - 20):m.start()]
        if ki_l == "ki" and RE_KI_CORRELATIVE_BEFORE.search(before):
            continue
        base_norm = base_orig.replace("'", "\u2019").replace("\u2018", "\u2019")
        sugg = f"{base_norm}{ki_l}"
        add(
            m.start(), m.end(),
            "ki_ayri_ek", "grammar",
            f"Sıfat yapan ‘-ki’ bitişik yazılır: ‘{sugg}’",
            "Bulunma durumu ekinden (-da/-de/-ta/-te) sonra gelen sıfat yapan ‘-ki’ eki bitişik yazılır (örn. evdeki, masadaki, Türkiye’deki).",
            [sugg],
        )

    for m in RE_KI_GEN_AYRI.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        if m.group(2) is not None and tr_lower(m.group(2)) not in _KI_GENITIVE_PRONOUNS_SET:
            continue
        base_orig = m.group(1) or m.group(2)
        ki_l = tr_lower(m.group(3))
        base_norm = base_orig.replace("'", "\u2019").replace("\u2018", "\u2019")
        sugg = f"{base_norm}{ki_l}"
        add(
            m.start(), m.end(),
            "ki_ayri_ek", "grammar",
            f"İlgi zamiri ‘-ki’ bitişik yazılır: ‘{sugg}’",
            "Tamlayan ekinden sonra gelen ilgi zamiri ‘-ki’ bitişik yazılır (örn. benimki, seninki, Ali’ninki).",
            [sugg],
        )

    for m in RE_MERGED_KI_FIXED.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, _MERGED_KI_MAP[m.group(1)])
        add(
            m.start(), m.end(),
            "ki_baglac_bitisik", "grammar",
            f"Bağlaç olan ‘ki’ ayrı yazılır: ‘{sugg}’",
            "Kalıplaşmış bağlaçlar dışında bağlaç olan ‘ki’ kendinden önceki sözcükten ayrı yazılır (örn. demek ki, kaldı ki, elbette ki).",
            [sugg],
        )

    for m in RE_MERGED_KI_VERB.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        word = m.group(0)
        if word in _MERGED_KI_VERB_EXCL:
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, f"{m.group(1)} {m.group(2)}")
        add(
            m.start(), m.end(),
            "ki_baglac_bitisik", "grammar",
            f"Bağlaç olan ‘ki’ ayrı yazılır: ‘{sugg}’",
            "Çekimli eylemden sonra gelen bağlaç ‘ki’ her zaman ayrı yazılır (örn. dedi ki, biliyor ki, açıktır ki).",
            [sugg],
        )
