"""Turkish de/da conjunction vs. locative -de/-da rules."""

import re

from tr_grammar_common import APOS_CHARS, WORD_BOUND_L, WORD_BOUND_R, overlaps, preserve_case, tr_lower
from tr_grammar_lexicon import DEDA_NOUNS, SASE_NOUNS, VERB_ROOTS

# --- Turkish -de/-da / de/da / te/ta rules & guards ---
_VOICELESS_STR = "fstkçşhp"

# Whole words that only look like locative + conjunction (base nouns live in DEDA_NOUNS).
_DEDA_DOUBLE_WHOLE_EXCL = frozenset({
    "dede", "dada", "büyükdede", "karadede", "aydede", "stada", "ötede",
})
_LOC_DEDA_STEM_SUFFIX_EXCL = ("zede", "zade", "site", "lite", "rite", "mite", "nite", "vite", "zite")

RE_MERGED_DEDA_APOS = re.compile(
    r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9]+)(['\u2019\u2018])(de|da|te|ta)(de|da)" + WORD_BOUND_R,
    re.UNICODE,
)
RE_MERGED_DEDA = re.compile(
    WORD_BOUND_L + r"([a-zçğıöşüâîû]{2,})(dede|dada|tede|tada)" + WORD_BOUND_R,
    re.UNICODE,
)

# Separate 'te'/'ta' after voiceless consonant (bağlaç 'de/da' never undergoes hardening).
RE_BAGLAC_TE_TA = re.compile(
    WORD_BOUND_L
    + r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9]+[" + _VOICELESS_STR + r"])[ \t]+(te|ta)"
    + WORD_BOUND_R,
    re.UNICODE,
)
# Metalinguistic uses ('te harfi', 'ta eki') and real Turkish adverbial 'ta' ('ta ki', 'ta baştan' ... 'ta ... kadar').
RE_TA_ADVERB_AFTER = re.compile(
    r"^[ \t]+(?:ki\b|baştan\b|başına\b|uzak|eski|kendisi|o[ \t]+zaman|bu[ \t]+zaman|"
    r"bugün|dün|sabah|akşam|yukarı|aşağı|içer|dışar|ger[iı]|iler[iı]|"
    r"çocukluk|gençlik|yıllar|asır|yüzyıl|oralar|buralar|şuralar|buradan\b|oradan\b|şuradan\b|nereden\b)",
    re.IGNORECASE,
)
RE_TETA_META_AFTER = re.compile(r"^[ \t]+(?:harfi\b|sesi\b|eki\b|bağlacı\b)", re.IGNORECASE)
# 'ta' + ablative ('Kuş ta tepeden uçtu') is either the adverb 'ta' with a missing comma or a misspelt 'da'.
RE_TA_ABLATIVE_AFTER = re.compile(
    r"^[ \t]+(?!(?:neden|zaten|birden|yeniden|aniden|sahiden|hepten)\b)[\w'\u2019]+[dt][ae]n\b", re.IGNORECASE
)
_TETA_CONJ_ONLY = frozenset({"çok", "yok", "artık", "kırk", "altmış", "pek", "hiç", "ancak", "fakat"})
_TETA_GERUND_ENDINGS = ("ıp", "ip", "up", "üp", "arak", "erek", "mak", "mek", "miş", "mış", "muş", "müş", "sek", "sak")

# Voiceless consonant + merged 'de'/'da' (locative MUST be -te/-ta; conjunction is separate 'de'/'da').
RE_DEDA_VOICELESS_MERGED = re.compile(
    WORD_BOUND_L
    + r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]+[" + _VOICELESS_STR + r"])(de|da)"
    + WORD_BOUND_R,
    re.UNICODE,
)
_VOICELESS_DEDA_EXCL = frozenset({
    "ahde", "akda", "akde", "başde", "istihda", "kasde", "mısda", "nakde",
    "uhde", "ukde", "vahde",
})

# High-precision merged conjunction 'de/da' (non-verb fixed forms + inflected finite verbs).
_MERGED_BAGLAC_MAP = {
    "yinede": "yine de",
    "genede": "gene de",
    "belkide": "belki de",
    "sadecede": "sadece de",
    "zatende": "zaten de",
    "henüzde": "henüz de",
    "sankide": "sanki de",
    "hattada": "hatta da",
    "acabada": "acaba da",
    "keşkede": "keşke de",
    "pekide": "peki de",
    "çünküde": "çünkü de",
    "böylede": "böyle de",
    "öylede": "öyle de",
    "şöylede": "şöyle de",
    "eğerde": "eğer de",
    "yoksada": "yoksa da",
    "hâlâda": "hâlâ da",
    "isede": "ise de",
    "bilede": "bile de",
    "kide": "ki de",
    "dahide": "dahi de",
    "amada": "ama da",
    "şuda": "şu da",
}
RE_MERGED_BAGLAC_FIXED = re.compile(
    WORD_BOUND_L + r"(" + "|".join(sorted(_MERGED_BAGLAC_MAP, key=len, reverse=True)) + r")" + WORD_BOUND_R,
    re.UNICODE,
)
# Finite conditional verbs (-se/-sa + person + de/da, plus -sakta/-sekte) — guarded against real nouns.
RE_MERGED_BAGLAC_COND = re.compile(
    WORD_BOUND_L
    + r"([a-zçğıöşüâîû]{2,}(?:se(?:m|n|k|ler|niz)?|sa(?:m|n|k|lar|nız)?))(de|da|te|ta)"
    + WORD_BOUND_R,
    re.UNICODE,
)
# Stems whose locative breaks vowel harmony (saatte, kontrolde).
_FRONT_LOC_LOANS = frozenset({
    "saat", "hal", "hâl", "hayal", "kontrol", "rol", "gol", "alkol", "petrol", "protokol",
    "sembol", "kalp", "harp", "festival", "ihtimal", "sinyal", "meşgul", "kabul", "dikkat",
})
# What may follow a verb root before the conditional: voice, negation, ability and tense suffixes.
_VERB_TAIL_RE = re.compile(
    r"(?:[ıiuü]?[lnş]|[dt][ıiuü]r|[ae]r|[ıiuü]r|t)*"
    r"(?:y?[ae]m[ae]|m[ae]|y?[ae]bil)?"
    r"(?:[ıiuüae]?r|z|[ıiuü]yor|m[ıiuü]ş|y?[ae]c[ae][kğ]|m[ae]l[ıi]y|[dt][ıiuü]y)?"
    r"(?:l[ae]r)?"
)


def _is_locative(word):
    """True if word can be stem + locative by vowel harmony and consonant assimilation."""
    stem, suffix = word[:-2], word[-2:]
    vowel = _last_tr_vowel(stem)
    if not vowel:
        return False
    if (suffix[0] == "t") != (stem[-1] in _VOICELESS_STR):
        return False
    front = vowel in "eiöüî" or stem in _FRONT_LOC_LOANS
    return front == (suffix[1] == "e")


def _is_verbal(stem):
    """True if stem is a known verb root, optionally followed by verb suffixes."""
    if stem in VERB_ROOTS or stem.endswith(("yor", "yorlar")):
        return True
    for cut in range(2, len(stem)):
        root, tail = stem[:cut], stem[cut:]
        known = root in VERB_ROOTS or (root[-1] == "d" and root[:-1] + "t" in VERB_ROOTS)
        if known and _VERB_TAIL_RE.fullmatch(tail):
            return True
    return False


def _is_conditional(stem):
    """True if stem ('ölsem', 'gelseler') is a verb in the conditional, not a noun ('masam', 'yasalar')."""
    m = re.fullmatch(r"(.+?)(s[ae])(m|n|k|l[ae]r|n[ıi]z)?", stem)
    if not m:
        return False
    base, cond, person = m.group(1), m.group(2), m.group(3) or ""
    if base + cond in SASE_NOUNS or (len(person) == 1 and base + cond + person in SASE_NOUNS):
        return False
    vowel = _last_tr_vowel(base)
    if not vowel or (vowel in "eiöüî") != (cond == "se"):
        return False
    # Copular -ysa/-yse after a vowel ('doğruysa da') has no noun look-alikes.
    if len(base) > 3 and base[-1] == "y" and base[-2] in "aeıioöuüâîû" and base[:-1] not in VERB_ROOTS:
        return True
    return _is_verbal(base)


# Progressive -yor verbs + optional person + da (no Turkish noun ends in -yorda/-yorumda...).
RE_MERGED_BAGLAC_YOR = re.compile(
    WORD_BOUND_L
    + r"([a-zçğıöşüâîû]{2,}yor(?:um|sun|uz|sunuz|lar)?)(da)"
    + WORD_BOUND_R,
    re.UNICODE,
)
# Curated common past-tense verb stems + person + de/da (avoids nouns like 'hayatımda').
_SAFE_PAST_VERBS_E = (
    "geldi", "gitti", "gördü", "verdi", "bildi", "söyledi", "istedi", "bekledi",
    "dinledi", "izledi", "döndü", "düştü", "geçti", "seçti", "sevdi", "içti",
    "bitti", "öldü", "güldü", "sürdü", "üzdü", "etti", "dedi", "yedi",
)
_SAFE_PAST_VERBS_A = (
    "yaptı", "aldı", "kaldı", "oldu", "baktı", "çıktı", "buldu", "durdu", "sordu",
    "okudu", "yazdı", "anladı", "başladı", "oturdu", "kalktı", "duydu", "koştu",
    "attı", "tuttu", "sattı", "unuttu", "konuştu", "çalıştı", "koydu",
    "bıraktı", "vurdu", "kurdu", "kaçtı", "yattı", "uyudu", "taşıdı", "kazandı",
)
RE_MERGED_BAGLAC_PAST = re.compile(
    WORD_BOUND_L
    + r"(?:((?:" + "|".join(_SAFE_PAST_VERBS_E) + r")(?:m|n|k|niz|ler)?)(de)"
    + r"|((?:" + "|".join(_SAFE_PAST_VERBS_A) + r")(?:m|n|k|nız|lar)?)(da))"
    + WORD_BOUND_R,
    re.UNICODE,
)

# Separate locative suffix that must be attached (apostrophe + space, or unambiguous postpositional -(s)ın da).
RE_APOS_SPACE_LOC = re.compile(
    r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9]+)(['\u2019\u2018])[ \t]+(de|da|te|ta)" + WORD_BOUND_R,
    re.UNICODE,
)
_AYRI_HAL_BASES = {
    "bun": "bunda", "şun": "şunda",
    "arasın": "arasında", "arkasın": "arkasında", "ortasın": "ortasında",
    "esnasın": "esnasında", "sırasın": "sırasında", "sayesin": "sayesinde",
    "çevresin": "çevresinde", "bölgesin": "bölgesinde", "içerisin": "içerisinde",
    "dışarısın": "dışarısında", "konusun": "konusunda", "karşısın": "karşısında",
    "neticesin": "neticesinde", "çerçevesin": "çerçevesinde",
    "doğrultusun": "doğrultusunda", "noktasın": "noktasında",
    "aşamasın": "aşamasında", "süresin": "süresinde", "üzerin": "üzerinde",
    "kapsamın": "kapsamında", "durumun": "durumunda", "sonucun": "sonucunda",
    "ortamın": "ortamında", "dönemin": "döneminde",
}
RE_AYRI_HAL_EKI = re.compile(
    WORD_BOUND_L + r"(" + "|".join(sorted(_AYRI_HAL_BASES, key=len, reverse=True)) + r")[ \t]+(de|da)" + WORD_BOUND_R,
    re.UNICODE,
)

# Wrong vowel harmony on separate 'de'/'da' (conservative: skips mid-sentence proper nouns, acronyms, loanword finals).
RE_DEDA_HARMONY = re.compile(
    WORD_BOUND_L + r"([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]{1,})[ \t]+(de|da)" + WORD_BOUND_R,
    re.UNICODE,
)
_DEDA_HARMONY_LOAN_FINALS = frozenset("ltkpf")
_DEDA_HARMONY_EXCL = frozenset({
    "saat", "hayal", "kalp", "hal", "hâl", "alkol", "kontrol", "rol", "gol",
    "sembol", "normal", "lokal", "ideal", "harf", "kabul", "meşgul", "usul",
    "dikkat", "hakikat", "sıhhat", "vakit", "mahsul", "mefhum", "idrak", "misal",
    "ihlal", "ihtimal", "ikmal", "imal", "intikal", "işgal", "ithal", "kemal",
    "mahal", "melal", "parol", "petrol", "protokol", "sinyal", "sosyal", "tahlil",
    "tahvil", "vebal", "zeval", "ekol", "ya", "ve", "ki", "ne", "de", "da",
})


def _last_tr_vowel(word):
    for ch in reversed(word):
        if ch in "aıouâûeiöüî":
            return ch
    return None


def check(text, text_lower, add, url_spans):
    # 3b. Turkish -de/-da / de/da / te/ta rules (runs before RE_APOSTROPHE to keep full-word suggestions clean).
    for m in RE_MERGED_DEDA_APOS.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        base, apos, loc, conj = m.group(1), m.group(2), m.group(3), m.group(4)
        loc_l, conj_l = tr_lower(loc), tr_lower(conj)
        if (loc_l in ("de", "te") and conj_l != "de") or (loc_l in ("da", "ta") and conj_l != "da"):
            continue
        add(
            m.start(), m.end(),
            "deda_merged_double", "grammar",
            f"Bağlaç ayrı yazılır: ‘{loc_l} {conj_l}’",
            "Bulunma durumu ekinden sonra gelen bağlaç olan ‘de/da’ ayrı yazılır (örn. Türkiye’de de, Ankara’da da).",
            [f"{base}\u2019{loc_l} {conj_l}"],
        )

    for m in RE_MERGED_DEDA.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        word = m.group(0)
        # Skip capitalized proper-noun entries without apostrophe (e.g., Alidede, Karadede).
        if text[m.start()].isupper() and m.start() > 0 and text[m.start() - 1] not in ".!?\n\t \"“‘(":
            continue
        if word in _DEDA_DOUBLE_WHOLE_EXCL:
            continue
        loc_stem = word[:-2]
        if (
            loc_stem in DEDA_NOUNS
            or loc_stem.endswith(_LOC_DEDA_STEM_SUFFIX_EXCL)
            or not _is_locative(loc_stem)
        ):
            continue
        orig = text[m.start():m.end()]
        loc_part, conj_part = word[:-2], word[-2:]
        sugg = preserve_case(orig, f"{loc_part} {conj_part}")
        add(
            m.start(), m.end(),
            "deda_merged_double", "grammar",
            f"Bağlaç ayrı yazılır: ‘{sugg}’",
            "Bulunma durumu ekinden (-de/-da/-te/-ta) sonra gelen bağlaç ‘de/da’ ayrı yazılır (örn. evde de, okulda da, sokakta da).",
            [sugg],
        )

    for m in RE_BAGLAC_TE_TA.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        prev_orig, teta_orig = m.group(1), m.group(2)
        prev_l, teta_l = tr_lower(prev_orig), tr_lower(teta_orig)
        after = text[m.end():m.end() + 24]
        before = text[max(0, m.start() - 2):m.start()]
        if RE_TETA_META_AFTER.match(after):
            continue
        if before.endswith(("/", "'", "\u2018", "\u201c", '"')):
            continue
        if teta_l == "ta":
            if RE_TA_ADVERB_AFTER.match(after):
                continue
            # Skip 'ta ... kadar' adverbial distance/time constructions.
            if re.search(r"\bkadar\b", text_lower[m.end():m.end() + 40]):
                continue
        lv = _last_tr_vowel(prev_l)
        if not lv:
            continue
        # Only flag matching harmony (front + 'te', back + 'ta') so odd typos aren't mis-corrected.
        is_front = lv in "eiöüî"
        if (is_front and teta_l != "te") or (not is_front and teta_l != "ta"):
            continue
        conj = "de" if is_front else "da"
        if prev_orig[0].isupper() and m.start() > 0 and text[m.start() - 1] not in ".!?\n\t \"“‘(":
            loc_form = f"{prev_orig}\u2019{teta_l}"
        else:
            loc_form = f"{prev_orig}{teta_l}"
        if prev_l in _TETA_CONJ_ONLY or prev_l.endswith(_TETA_GERUND_ENDINGS):
            suggs = [f"{prev_orig} {conj}"]
        else:
            suggs = [f"{prev_orig} {conj}", loc_form]
            if teta_l == "ta" and RE_TA_ABLATIVE_AFTER.match(text[m.end():m.end() + 48]):
                add(
                    m.start(), m.end(),
                    "ta_virgul_sorusu", "grammar",
                    "Burada virgülü unutmuş olabilir misiniz?",
                    "‘Ta’ uzaklık bildiriyorsa önüne virgül koymak anlamı netleştirir (örn. Kuş, ta tepeden uçtu). "
                    "‘Dahi’ anlamındaysa ‘da’ biçiminde ayrı, bulunma durumu ekiyse bitişik yazılır.",
                    [f"{prev_orig}, {teta_orig}"] + suggs,
                )
                continue
        add(
            m.start(), m.end(),
            "dy_gr_baglac_te_ta", "grammar",
            f"Bağlaç olan ‘{conj}’ ayrı yazılırken ‘{teta_l}’ olmaz",
            "Bağlaç olan ‘de/da’ ayrı yazılır ve sertleşerek ‘te/ta’ olmaz; bulunma durumu eki ise bitişik yazılır.",
            suggs,
        )

    for m in RE_DEDA_VOICELESS_MERGED.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        word_orig = m.group(0)
        word_l = tr_lower(word_orig)
        if word_l in _VOICELESS_DEDA_EXCL:
            continue
        stem_orig, suf_orig = m.group(1), m.group(2)
        stem_l, suf_l = tr_lower(stem_orig), tr_lower(suf_orig)
        lv = _last_tr_vowel(stem_l)
        if not lv:
            continue
        is_front = lv in "eiöüî"
        if (is_front and suf_l != "de") or (not is_front and suf_l != "da"):
            continue
        hard = "te" if is_front else "ta"
        if stem_orig[0].isupper() and m.start() > 0 and text[m.start() - 1] not in ".!?\n\t \"“‘(":
            loc_form = f"{stem_orig}\u2019{hard}"
        else:
            loc_form = f"{stem_orig}{hard}"
        conj_form = f"{stem_orig} {suf_l}"
        if stem_l in _TETA_CONJ_ONLY or stem_l.endswith(("miş", "mış", "muş", "müş", "sek", "sak")):
            suggs = [conj_form]
        else:
            suggs = [loc_form, conj_form]
        add(
            m.start(), m.end(),
            "deda_voiceless_merged", "grammar",
            f"Ünsüz benzeşmesi veya ayrı bağlaç: ‘{suggs[0]}’",
            "Sert ünsüzden (f, s, t, k, ç, ş, h, p) sonra bulunma durumu eki ‘-te/-ta’ olur; bağlaç ‘de/da’ ise ayrı yazılır.",
            suggs,
        )

    for m in RE_MERGED_BAGLAC_FIXED.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, _MERGED_BAGLAC_MAP[m.group(1)])
        add(
            m.start(), m.end(),
            "deda_baglac_bitisik", "grammar",
            f"Bağlaç ayrı yazılır: ‘{sugg}’",
            "Dahi anlamındaki ‘de/da’ bağlacı kendinden önceki sözcükten ayrı yazılır.",
            [sugg],
        )

    for m in RE_MERGED_BAGLAC_COND.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        stem, conj = m.group(1), m.group(2)
        if not _is_conditional(stem):
            continue
        if conj in ("te", "ta"):
            if not ((conj == "te" and stem.endswith("sek")) or (conj == "ta" and stem.endswith("sak"))):
                continue
            fixed_conj = "de" if conj == "te" else "da"
        else:
            if (conj == "de" and not stem.endswith(("se", "sem", "sen", "sek", "seler", "seniz"))) or (
                conj == "da" and not stem.endswith(("sa", "sam", "san", "sak", "salar", "sanız"))
            ):
                continue
            fixed_conj = conj
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, f"{stem} {fixed_conj}")
        add(
            m.start(), m.end(),
            "deda_baglac_bitisik", "grammar",
            f"Bağlaç ayrı yazılır: ‘{sugg}’",
            "Şart kipindeki eylemden sonra gelen bağlaç ‘de/da’ ayrı yazılır (örn. gelse de, olsa da, ölsem de).",
            [sugg],
        )

    for m in RE_MERGED_BAGLAC_YOR.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, f"{m.group(1)} {m.group(2)}")
        add(
            m.start(), m.end(),
            "deda_baglac_bitisik", "grammar",
            f"Bağlaç ayrı yazılır: ‘{sugg}’",
            "Şimdiki zamanlı eylemden sonra gelen bağlaç ‘da’ ayrı yazılır (örn. geliyor da, istiyorum da).",
            [sugg],
        )

    for m in RE_MERGED_BAGLAC_PAST.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        if m.group(0) == "yedide":  # 'saat yedide' (numeral + locative)
            continue
        stem = m.group(1) or m.group(3)
        conj = m.group(2) or m.group(4)
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, f"{stem} {conj}")
        add(
            m.start(), m.end(),
            "deda_baglac_bitisik", "grammar",
            f"Bağlaç ayrı yazılır: ‘{sugg}’",
            "Görülen geçmiş zamanlı eylemden sonra gelen bağlaç ‘de/da’ ayrı yazılır (örn. geldi de, yaptım da).",
            [sugg],
        )

    for m in RE_APOS_SPACE_LOC.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        base, _, loc = m.group(1), m.group(2), m.group(3)
        add(
            m.start(), m.end(),
            "deda_ayri_hal_eki", "grammar",
            f"Kesme işaretinden sonra boşluk bırakılmaz: ‘{base}\u2019{tr_lower(loc)}’",
            "Özel adlara ve sayılara gelen bulunma durumu eki kesme işaretinden sonra bitişik yazılır.",
            [f"{base}\u2019{tr_lower(loc)}"],
        )

    for m in RE_AYRI_HAL_EKI.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        base, deda = m.group(1), m.group(2)
        expected = _AYRI_HAL_BASES[base]
        if not expected.endswith(deda):
            continue
        orig = text[m.start():m.end()]
        sugg = preserve_case(orig, expected)
        add(
            m.start(), m.end(),
            "deda_ayri_hal_eki", "grammar",
            f"Bulunma durumu eki bitişik yazılır: ‘{sugg}’",
            "Bu yapıdaki ‘-de/-da’ bulunma durumu ekidir ve önceki sözcüğe bitişik yazılır.",
            [sugg],
        )

    for m in RE_DEDA_HARMONY.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        prev_orig, deda_w = m.group(1), m.group(2)
        # Skip mid-sentence capitalized proper nouns / acronyms (e.g., "Kemal de", "Paris de", "ABD de").
        if prev_orig[0].isupper() and m.start() > 0 and text[m.start() - 1] not in ".!?\n\t \"“‘(":
            continue
        if prev_orig.isupper() and len(prev_orig) > 1:
            continue
        prev_w = tr_lower(prev_orig)
        if prev_w in _DEDA_HARMONY_EXCL:
            continue
        if len(prev_w) == 1 and prev_w not in ("o",):
            continue
        if prev_w[-1] in _DEDA_HARMONY_LOAN_FINALS:
            continue
        if m.start() > 0 and text[m.start() - 1] in APOS_CHARS:
            continue
        lv = _last_tr_vowel(prev_w)
        if not lv:
            continue
        is_front = lv in "eiöüî"
        expected = "de" if is_front else "da"
        if deda_w == expected:
            continue
        add(
            m.start(2), m.end(2),
            "deda_vowel_harmony", "grammar",
            f"Ünlü uyumu: ‘{prev_orig} {expected}’",
            f"Büyük ünlü uyumuna göre ‘{prev_orig}’ sözcüğünden sonra bağlaç olan ‘{expected}’ kullanılır (‘{deda_w}’ değil).",
            [expected],
        )
