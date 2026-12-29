#!/usr/bin/env python3
"""Pure-Python Turkish grammar, punctuation, pleonasm, typography & 'güzel dil' style engine.

Zero UNO dependency so rules can be thoroughly unit-tested outside LibreOffice.
Loaded directly by Lightproof.py inside LibreOffice's Python-UNO runtime.

Sections:
  1. Constants, Case Folding & Guards
  2. Turkish Verb & Noun Morphological Transfer Engine
  3. Rule Compilers & Formatters
  4. Core Rules (RAW_RULES: spacing, question clitic, pleonasm, style, plaza dili)
  5. Dil Yâresi & Ömer Asım Aksoy Rule Tables
  6. Dynamic, Punctuation & Typography Patterns
  7. Context- & Morphology-Aware Suggestion Builders
  8. Main Entry Point (check_paragraph)

Each finding returned by check_paragraph() is a dict:
    {
        "start": int,            # 0-indexed start offset within paragraph
        "end": int,              # exclusive end offset
        "rule_id": str,
        "category": str,         # "grammar" | "punctuation" | "pleonasm" | "style" | "turkish_word" | "typography"
        "short_msg": str,
        "full_msg": str,
        "suggestions": list[str],
    }
"""

import re

# ===========================================================================
# 1. Constants, Case Folding & Guards
# ===========================================================================

WORD_BOUND_L = r"(?<![\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])"
WORD_BOUND_R = r"(?![\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])"

# 1-to-1 Turkish lowercase translation table (deduplicated).
# Avoids Python re.IGNORECASE conflating Turkish dotless 'ı' (U+0131) with 'i'/'I'
# and preserves exact character offsets so matches map 1:1 back to original text.
TR_LOWER_TABLE = str.maketrans(
    "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZÂÎÛQWX",
    "abcçdefgğhıijklmnoöprsştuüvyzâîûqwx",
)

# Valid Turkish reduplications / ikilemeler that must NEVER be flagged as duplicate words.
VALID_REDUPLICATIONS = frozenset({
    "yavaş", "adım", "zaman", "ara", "tek", "bir", "yıl", "gün", "ay",
    "sıra", "az", "çok", "dizi", "küme", "parça", "tür", "renk", "kat",
    "yer", "iki", "üç", "beş", "on", "ha", "oy", "kısa", "uzun", "sık",
    "ince", "kalın", "küçük", "büyük", "hızlı", "sessiz", "tatlı", "acı",
    "güzel", "hoş", "sıcak", "soğuk", "açık", "kapalı", "dolu", "boş",
    "tıklım", "rahat",
})

# Real Turkish words ending in -(a/e/ı/i/u/ü)r + m(ı/i/u/ü) that q_gordunmu must not split.
Q_GORDUNMU_EXCLUDED = frozenset({
    "cirmi", "cırmı", "yirmi", "mermi", "permi", "termi",
    "ekzotermi", "kirmi", "firmi", "zermi", "nermi", "bermu",
})

# High-frequency '-yor olacağım/...' translationese calques with exact natural Turkish forms.
FUTURE_CONT_EXACT = {
    "yapıyor olacağım": "yapacağım",
    "yapıyor olacağız": "yapacağız",
    "yapıyor olacak": "yapacak",
    "yapıyor olacaksın": "yapacaksın",
    "yapıyor olacaksınız": "yapacaksınız",
    "dönüyor olacağım": "döneceğim",
    "dönüyor olacağız": "döneceğiz",
    "dönüyor olacak": "dönecek",
    "bekliyor olacağım": "bekleyeceğim",
    "bekliyor olacağız": "bekleyeceğiz",
    "bekliyor olacak": "bekleyecek",
    "inceliyor olacağım": "inceleyeceğim",
    "inceliyor olacağız": "inceleyeceğiz",
    "çalışıyor olacağım": "çalışacağım",
    "çalışıyor olacağız": "çalışacağız",
    "çalışıyor olacak": "çalışacak",
    "bilgilendiriyor olacağım": "bilgilendireceğim",
    "bilgilendiriyor olacağız": "bilgilendireceğiz",
    "paylaşıyor olacağım": "paylaşacağım",
    "paylaşıyor olacağız": "paylaşacağız",
    "görüyor olacağım": "göreceğim",
    "görüyor olacağız": "göreceğiz",
    "görüyor olacak": "görecek",
    "görüyor olacaksınız": "göreceksiniz",
    "geliyor olacağım": "geleceğim",
    "geliyor olacağız": "geleceğiz",
    "geliyor olacak": "gelecek",
    "gidiyor olacağım": "gideceğim",
    "gidiyor olacağız": "gideceğiz",
    "gidiyor olacak": "gidecek",
    "arıyor olacağım": "arayacağım",
    "arıyor olacağız": "arayacağız",
    "anlıyor olacağım": "anlayacağım",
    "anlıyor olacağız": "anlayacağız",
    "gönderiyor olacağım": "göndereceğim",
    "gönderiyor olacağız": "göndereceğiz",
    "aktarıyor olacağım": "aktaracağım",
    "aktarıyor olacağız": "aktaracağız",
    "hazırlıyor olacağım": "hazırlayacağım",
    "hazırlıyor olacağız": "hazırlayacağız",
    "ayarlıyor olacağım": "ayarlayacağım",
    "ayarlıyor olacağız": "ayarlayacağız",
    "ilgileniyor olacağım": "ilgileneceğim",
    "ilgileniyor olacağız": "ilgileneceğiz",
    "konuşuyor olacağız": "konuşacağız",
    "görüşüyor olacağız": "görüşeceğiz",
    "izliyor olacağız": "izleyeceğiz",
    "takip ediyor olacağım": "takip edeceğim",
    "takip ediyor olacağız": "takip edeceğiz",
    "kontrol ediyor olacağım": "kontrol edeceğim",
    "kontrol ediyor olacağız": "kontrol edeceğiz",
    "ediyor olacağım": "edeceğim",
    "ediyor olacağız": "edeceğiz",
    "ediyor olacak": "edecek",
    "oluyor olacak": "olacak",
    "oluyor olacağız": "olacağız",
}


def tr_lower(text):
    return text.translate(TR_LOWER_TABLE).lower()


def preserve_case(src, dst):
    if not src or not dst:
        return dst
    if src[0].isupper() and src[0] in "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZÂÎÛ":
        first = "İ" if dst[0] == "i" else ("I" if dst[0] == "ı" else dst[0].upper())
        return first + dst[1:]
    return dst


def _overlaps(span, seen_spans):
    s, e = span
    for ps, pe in seen_spans:
        if s < pe and ps < e:
            return True
    return False


# ===========================================================================
# 2. Turkish Verb & Noun Morphological Transfer Engine
# ===========================================================================

_PRESERVE_VERB_CONTEXT_RIDS = frozenset({
    'dy_col_hakliligi_tevdi',
    'dy_col_olum_yildonumu_kutla',
    'dy_st_aclik_bastirdi',
    'dy_st_borc_otelemek',
    'dy_tesrif_tefris',
    'dy_tr_etkinlik_gercek',
    'dy_wr_zarar_tanzim_tazmin',
    'dy_yayinlamak_yayimlamak',
    'oa_ww_isik_yankilanmak',
    'oa_ww_kendini_tanistirmak',
    'oa_ww_tarihi_carptirmak',
})


_VOWELS = frozenset("aeıioöuüâîû")


_BACK_VOWELS = frozenset("aıouâû")


_VOICELESS = frozenset("fstkçşhp")


_SOFTEN_VERB_STEMS = {
    "et": "ed",
    "git": "gid",
    "tat": "tad",
    "güt": "güd",
    "dit": "did",
}


_COMPOUND_ET_SUFFIXES = (
    "kaybet", "kaydet", "affet", "bahset", "sabret", "hisset", "reddet",
    "zannet", "addet", "gasbet", "emret", "mahvet", "azmet", "devret",
    "keşfet", "naklet", "seyret", "katlet", "fethet", "lağvet", "menet",
    "defet", "hapset", "zaptet", "gaspet", "aşket", "akşet",
)


_IRREG_AORIST = {
    "al": "alır", "bil": "bilir", "bul": "bulur", "dur": "durur",
    "gel": "gelir", "gör": "görür", "kal": "kalır", "ol": "olur",
    "öl": "ölür", "san": "sanır", "var": "varır", "ver": "verir",
    "vur": "vurur", "et": "eder", "git": "gider", "tat": "tadar",
    "güt": "güder", "dit": "dider", "de": "der", "ye": "yer",
}


_ALREADY_PASSIVE_STEMS = (
    "edil", "olun", "alın", "kılın", "kaçırıl", "alıkonul", "görül",
    "bulun", "tutul", "veril", "yapıl", "atıl", "sayıl", "anıl", "çekil",
    "kesil", "dövül", "sövül", "kovul", "kurul", "sorul", "vurul",
    "yıkıl", "kırıl", "açıl", "seçil",
)


_PERS_GEN = (
    ("yım", "1sg"), ("yim", "1sg"), ("yum", "1sg"), ("yüm", "1sg"),
    ("ım", "1sg"), ("im", "1sg"), ("um", "1sg"), ("üm", "1sg"),
    ("sınız", "2pl"), ("siniz", "2pl"), ("sunuz", "2pl"), ("sünüz", "2pl"),
    ("sın", "2sg"), ("sin", "2sg"), ("sun", "2sg"), ("sün", "2sg"),
    ("yız", "1pl"), ("yiz", "1pl"), ("yuz", "1pl"), ("yüz", "1pl"),
    ("ız", "1pl"), ("iz", "1pl"), ("uz", "1pl"), ("üz", "1pl"),
    ("lar", "3pl"), ("ler", "3pl"),
    ("", "3sg"),
)


_PERS_PAST = (
    ("nız", "2pl"), ("niz", "2pl"), ("nuz", "2pl"), ("nüz", "2pl"),
    ("lar", "3pl"), ("ler", "3pl"),
    ("m", "1sg"), ("n", "2sg"), ("k", "1pl"),
    ("", "3sg"),
)


_KNOWN_SRC_VERB_STEMS = tuple(sorted({
    "gerçekleştir", "gerçekleş", "seslendirmemezlik",
    "teşekkür et", "kabul et", "muhafaza et", "hakaret et",
    "hakaretleş", "kavgalaş", "becelleş", "tasdikle", "tavsiyele", "tarifle",
    "gambazla", "infazla", "fokuslan", "fokusla", "teğelle", "yayınla", "okeyle",
    "hazzet", "akşet", "addet", "tasarla", "atlat", "haykır", "yinele", "mektuplaş",
    "gözük", "görük", "arttır", "kitle", "korut", "öğün", "abar", "ötele", "çarpıl",
    "edin", "tat", "davran", "çıkar", "kaldır", "karart", "sıyrıl", "boşal", "kımılda",
    "bastır", "kutla", "getir", "koy", "çek", "geçir", "yaşa", "başla", "uyu", "yak",
    "bak", "sor", "kur", "vur", "kıl", "bas", "aç", "tak", "dök", "yat", "dur", "kal",
    "düş", "gel", "git", "ver", "al", "yap", "ol", "et",
    "hissettir", "kap", "es", "tıka", "kullan", "yağ", "kak", "haz et",
    "bırak", "dokun", "uğra", "sür", "ger", "çalış", "konuş", "yaz", "bitir", "anla",
    "bekle", "izle", "dinle", "iste", "oyna", "oku", "söyle", "de", "ye", "gör", "bil",
    "bul", "at", "tut", "sev", "kaç", "öl", "gir", "çık", "geç", "koş", "sat", "iç",
    "unut", "otur", "kalk", "götür", "farket", "terket", "arzet", "gaspet", "gapset",
    "kaybet", "kaydet", "yarat",
    "kaçtır", "yiyil", "arıtlan", "koktur", "alıkoyul", "koyuluver", "geçtiril",
    "pahalılat", "çirkinlet", "arınla", "okunul", "tanıştır", "çarptır", "yankılan",
    "takibet", "takibed", "takipet", "takiped", "sahibol", "isnadolun", "isnatolun",
    "yeral", "sözet", "yolaç", "bulun", "sayıl", "salıveril", "üret", "pişir",
    "salla", "çal", "konuş", "ek", "sin", "eğ", "ara", "bulaştır", "ettir", "duy",
    "göster", "meczet", "meczed", "yık", "tutul",
}, key=len, reverse=True))


def _last_vowel(s):
    for ch in reversed(s):
        if ch in _VOWELS:
            return ch
    return "e"


def _harm2(v):
    return "a" if v in _BACK_VOWELS else "e"


def _harm4(v):
    if v in ("a", "ı", "â"):
        return "ı"
    if v in ("e", "i", "î"):
        return "i"
    if v in ("o", "u", "û"):
        return "u"
    return "ü"


def _d_or_t(stem):
    return "t" if stem and stem[-1] in _VOICELESS else "d"


def _soft_verb_stem(stem):
    for k, v in _SOFTEN_VERB_STEMS.items():
        if stem == k or stem.endswith(" " + k):
            return stem[:-len(k)] + v
    if stem.endswith(_COMPOUND_ET_SUFFIXES):
        return stem[:-2] + "ed"
    return stem


def _split_person(s, table):
    for suf, pers in table:
        if suf and s.endswith(suf):
            return s[:-len(suf)], pers
    return s, "3sg"


def _reharm_suffix(stem, suf):
    lv = _last_vowel(stem)
    h2 = _harm2(lv)
    h4 = _harm4(lv)
    i2 = "ı" if h2 == "a" else "i"
    mapping = {
        "": "",
        "ım": h4+"m", "im": h4+"m", "um": h4+"m", "üm": h4+"m",
        "ın": h4+"n", "in": h4+"n", "un": h4+"n", "ün": h4+"n",
        "ı": h4, "i": h4, "u": h4, "ü": h4,
        "yım": "y"+h4+"m", "yim": "y"+h4+"m",
        "yız": "y"+h4+"z", "yiz": "y"+h4+"z",
        "ımız": h4+"m"+h4+"z", "imiz": h4+"m"+h4+"z", "umuz": h4+"m"+h4+"z", "ümüz": h4+"m"+h4+"z",
        "ınız": h4+"n"+h4+"z", "iniz": h4+"n"+h4+"z", "unuz": h4+"n"+h4+"z", "ünüz": h4+"n"+h4+"z",
        "ları": "l"+h2+"r"+i2, "leri": "l"+h2+"r"+i2,
        "lar": "l"+h2+"r", "ler": "l"+h2+"r",
        "a": h2, "e": h2,
        "ya": "y"+h2, "ye": "y"+h2,
        "yı": "y"+i2, "yi": "y"+i2,
        "da": "d"+h2, "de": "d"+h2, "dan": "d"+h2+"n", "den": "d"+h2+"n",
        "sı": "s"+i2, "si": "s"+i2,
        "sına": "s"+i2+"n"+h2, "sine": "s"+i2+"n"+h2,
        "sını": "s"+i2+"n"+i2, "sini": "s"+i2+"n"+i2,
        "sında": "s"+i2+"nd"+h2, "sinde": "s"+i2+"nd"+h2,
        "sından": "s"+i2+"nd"+h2+"n", "sinden": "s"+i2+"nd"+h2+"n",
        "sının": "s"+i2+"n"+i2+"n", "sinin": "s"+i2+"n"+i2+"n",
        "ıma": h4+"m"+h2, "ime": h4+"m"+h2, "ımı": h4+"m"+h4, "imi": h4+"m"+h4, "umu": h4+"m"+h4, "ümü": h4+"m"+h4,
        "ına": h4+"n"+h2, "ine": h4+"n"+h2,
        "ını": h4+"n"+h4, "ini": h4+"n"+h4,
        "ında": h4+"nd"+h2, "inde": h4+"nd"+h2, "ından": h4+"nd"+h2+"n", "inden": h4+"nd"+h2+"n",
        "ımıza": h4+"m"+h4+"z"+h2, "imize": h4+"m"+h4+"z"+h2,
        "ımızı": h4+"m"+h4+"z"+h4, "imizi": h4+"m"+h4+"z"+h4,
        "ımızda": h4+"m"+h4+"zd"+h2, "imizde": h4+"m"+h4+"zd"+h2,
        "ımızdan": h4+"m"+h4+"zd"+h2+"n", "imizden": h4+"m"+h4+"zd"+h2+"n",
        "yla": "yl"+h2, "yle": "yl"+h2,
        "sıyla": "s"+i2+"yl"+h2, "siyle": "s"+i2+"yl"+h2,
    }
    return mapping.get(suf, suf)


def _parse_verb_tail(tail):
    """Parse a Turkish verb suffix tail (after stem) into morphological features."""
    t = tail
    if t == "":
        return {"voice": "", "abil": "", "neg": False, "form": "imp_2sg", "pers": "2sg", "cop": ""}

    feat = {"voice": "", "abil": "", "neg": False, "form": "", "pers": "3sg", "cop": ""}

    # Passive voice only when followed by another morpheme (avoid misreading 2pl imp '-in'/'-ın').
    m_pass = re.match(r"^(?:([ıiuü]l|[ıiuü]n)(?=[aeıioöuü]|m|d|t|s|y|k)|n(?=[aeıioöuü]|m|d|t|s|y))", t)
    if m_pass:
        feat["voice"] = "pass"
        t = t[m_pass.end():]

    if t in ("mak", "mek"):
        feat["form"] = "inf"
        return feat
    if t in ("madan", "meden"):
        feat["form"] = "conv_madan"
        return feat
    if t in ("makta", "mekte", "maktan", "mekten"):
        feat["form"] = "inf_loc"
        feat["cop"] = t[2:]
        return feat

    m_abil = re.match(r"^(?:[ae]bil)", t)
    if m_abil:
        feat["abil"] = "pos"
        t = t[m_abil.end():]
    elif t.startswith(("eme", "ama", "emiyor", "amıyor", "emez", "amaz", "emem", "amam", "emey", "amay")):
        feat["abil"] = "neg"
        feat["neg"] = True
        t = t[2:]
        if t.startswith(("e", "a")):
            t = t[1:]

    if not feat["neg"]:
        if re.match(r"^m[ıiuü]yor", t):
            feat["neg"] = True
            t = t[1:]
        elif re.match(r"^m[ae](?:z|m\b|y[ae](?!$|k\b|n\b)|y[ıi](?!$)|y[ou]|y[uü]|d[ıiuü]|m[ıiuü]ş|s[ae]|n\b|m[ae]l[ıi]|c[ae])", t) or t in ("ma", "me"):
            if re.match(r"^m[ae](?:y[ae]|y[ıi]|s[ıi](?:n[aeı]|nd[ae]n?)?)$", t) and not t.endswith(("yayım", "yeyim", "yalım", "yelim", "yın", "yin")):
                feat["form"] = "vn"
                feat["cop"] = t[2:]
                return feat
            feat["neg"] = True
            t = t[2:]
            if t == "":
                feat["form"] = "imp_2sg_neg"
                feat["pers"] = "2sg"
                return feat

    if not feat["neg"] and re.match(r"^m[ae](?:y[ae]|y[ıi]|s[ıi](?:n[aeı]|nd[ae]n?|n[ıi]n)?|k(?:t[ae]n?)?|d[ae]n?)$", t):
        if t in ("madan", "meden"):
            feat["form"] = "conv_madan"
        elif t in ("mak", "mek"):
            feat["form"] = "inf"
        elif t.startswith(("makta", "mekte")):
            feat["form"] = "inf_loc"
            feat["cop"] = t[2:]
        else:
            feat["form"] = "vn"
            feat["cop"] = t[2:]
        return feat

    if t in ("sana", "sene"):
        feat["form"] = "imp_sana"
        return feat
    if t in ("sanıza", "senize"):
        feat["form"] = "imp_saniza"
        return feat
    if re.match(r"^y?[ıiuü]n(?:[ıiuü]z)?$", t):
        feat["form"] = "imp_2pl"
        feat["pers"] = "2pl_pol" if len(t) > 3 else "2pl"
        return feat
    if re.match(r"^s[ıiuü]n(?:l[ae]r)?$", t):
        feat["form"] = "imp_3"
        feat["pers"] = "3pl" if t.endswith(("lar", "ler")) else "3sg"
        return feat
    if re.match(r"^y?[ae](?:y[ıi]m|l[ıi]m)$", t):
        feat["form"] = "opt"
        feat["pers"] = "1sg" if t.endswith(("yım", "yim")) else "1pl"
        return feat
    if re.match(r"^y?[ıiuü]p$", t):
        feat["form"] = "conv_ip"
        return feat
    if re.match(r"^y?[ae]r[ae]k$", t):
        feat["form"] = "conv_arak"
        return feat
    if re.match(r"^y?[ıiuü]nc[ae]$", t):
        feat["form"] = "conv_inca"
        return feat
    if re.match(r"^[dt][ıiuü]kç[ae]$", t):
        feat["form"] = "conv_dikce"
        return feat

    m_an = re.match(r"^y?[ae]n(l[ae]r(?:[ıi](?:n[aeı])?|[ae]|d[ae]n?)?)?$", t)
    if m_an:
        feat["form"] = "part_an"
        feat["cop"] = m_an.group(1) or ""
        return feat

    m_dik = re.match(r"^[dt][ıiuü][kğ](.*)$", t)
    if m_dik:
        rest = m_dik.group(1)
        if rest in ("", "ım", "im", "um", "üm", "ın", "in", "un", "ün", "ı", "i", "u", "ü",
                    "ımız", "imiz", "umuz", "ümüz", "ınız", "iniz", "unuz", "ünüz", "ları", "leri",
                    "ıma", "ime", "ımı", "imi", "umu", "ümü", "ına", "ine", "ını", "ini", "ında", "inde", "ından", "inden",
                    "ımıza", "imize", "ımızı", "imizi", "ımızda", "imizde", "ımızdan", "imizden"):
            feat["form"] = "part_dik"
            feat["cop"] = rest
            return feat

    m_fut = re.match(r"^y?[ae]c[ae][kğ](.*)$", t)
    if m_fut:
        rest = m_fut.group(1)
        if rest in ("lardır", "lerdir"):
            feat["form"] = "fut"
            feat["cop"] = "dir"
            feat["pers"] = "3pl"
            return feat
        if rest in ("ım", "im", "sın", "sin", "", "ız", "iz", "sınız", "siniz", "lar", "ler", "tır", "tir"):
            feat["form"] = "fut"
            if rest in ("tır", "tir"):
                feat["cop"] = "dir"
            else:
                _, feat["pers"] = _split_person(rest, _PERS_GEN)
            return feat
        if rest.startswith(("tı", "ti")):
            feat["form"] = "fut"
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
            return feat
        if rest.startswith(("mış", "miş", "sa", "se")):
            feat["form"] = "fut"
            feat["cop"] = "evid" if rest.startswith(("mış", "miş")) else "cond"
            _, feat["pers"] = _split_person(rest[3:] if feat["cop"] == "evid" else rest[2:], _PERS_GEN if feat["cop"] == "evid" else _PERS_PAST)
            return feat
        feat["form"] = "part_acak"
        feat["cop"] = rest
        return feat

    m_yor = re.match(r"^[ıiuü]?yor(.*)$", t)
    if m_yor:
        rest = m_yor.group(1)
        feat["form"] = "pres"
        if rest.startswith("du"):
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest.startswith("muş"):
            feat["cop"] = "evid"
            _, feat["pers"] = _split_person(rest[3:], _PERS_GEN)
        elif rest.startswith("sa"):
            feat["cop"] = "cond"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest == "ken":
            feat["cop"] = "ken"
        elif rest in ("dur", "tur"):
            feat["cop"] = "dir"
        else:
            _, feat["pers"] = _split_person(rest, _PERS_GEN)
        return feat

    m_mal = re.match(r"^m[ae]l[ıi](.*)$", t)
    if m_mal:
        rest = m_mal.group(1)
        feat["form"] = "nec"
        if rest.startswith(("ydı", "ydi")):
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[3:], _PERS_PAST)
        else:
            _, feat["pers"] = _split_person(rest, _PERS_GEN)
        return feat

    m_past = re.match(r"^[dt][ıiuü](.*)$", t)
    if m_past:
        rest = m_past.group(1)
        if rest in ("", "m", "n", "k", "nız", "niz", "nuz", "nüz", "lar", "ler"):
            feat["form"] = "past"
            _, feat["pers"] = _split_person(rest, _PERS_PAST)
            return feat
        if rest in ("ysa", "yse", "ysam", "ysem", "ysan", "ysen", "ysak", "ysek", "ysanız", "yseniz", "ysalar", "yseler"):
            feat["form"] = "past"
            feat["cop"] = "cond"
            _, feat["pers"] = _split_person(rest[3:], _PERS_PAST)
            return feat

    m_evid = re.match(r"^m[ıiuü]ş(.*)$", t)
    if m_evid:
        rest = m_evid.group(1)
        feat["form"] = "evid"
        if rest.startswith(("tı", "ti", "tu", "tü")):
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest.startswith(("sa", "se")):
            feat["cop"] = "cond"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest in ("tır", "tir", "tur", "tür"):
            feat["cop"] = "dir"
        elif rest == "ken":
            feat["cop"] = "ken"
        else:
            _, feat["pers"] = _split_person(rest, _PERS_GEN)
        return feat

    m_cond = re.match(r"^s[ae](.*)$", t)
    if m_cond:
        rest = m_cond.group(1)
        if rest in ("", "m", "n", "k", "nız", "niz", "lar", "ler"):
            feat["form"] = "cond"
            _, feat["pers"] = _split_person(rest, _PERS_PAST)
            return feat
        if rest.startswith(("ydı", "ydi")):
            feat["form"] = "cond"
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[3:], _PERS_PAST)
            return feat

    if feat["neg"] and t.startswith("z"):
        rest = t[1:]
        feat["form"] = "aor"
        if rest.startswith(("dı", "di")):
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest.startswith(("sa", "se")):
            feat["cop"] = "cond"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest == "ken":
            feat["cop"] = "ken"
        else:
            _, feat["pers"] = _split_person(rest, _PERS_GEN)
        return feat
    if feat["neg"] and t in ("m", "yız", "yiz"):
        feat["form"] = "aor"
        feat["pers"] = "1sg" if t == "m" else "1pl"
        return feat

    m_aor = re.match(r"^[aeıiuü]?r(.*)$", t)
    if m_aor:
        rest = m_aor.group(1)
        feat["form"] = "aor"
        if rest.startswith(("dı", "di", "du", "dü")):
            feat["cop"] = "past"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest.startswith(("mış", "miş", "muş", "müş")):
            feat["cop"] = "evid"
            _, feat["pers"] = _split_person(rest[3:], _PERS_GEN)
        elif rest.startswith(("sa", "se")):
            feat["cop"] = "cond"
            _, feat["pers"] = _split_person(rest[2:], _PERS_PAST)
        elif rest == "ken":
            feat["cop"] = "ken"
        else:
            _, feat["pers"] = _split_person(rest, _PERS_GEN)
        return feat

    return None


def _apply_passive(stem):
    if not stem or stem.endswith(_ALREADY_PASSIVE_STEMS):
        return stem
    s = _soft_verb_stem(stem)
    lv = _last_vowel(s)
    if s[-1] in _VOWELS:
        return s + "n"
    if s[-1] == "l":
        return s + _harm4(lv) + "n"
    return s + _harm4(lv) + "l"


def _apply_person_gen(base, pers):
    if pers == "3sg":
        return base
    lv = _last_vowel(base)
    h2 = _harm2(lv)
    h4 = _harm4(lv)
    y = "y" if base[-1] in _VOWELS else ""
    if pers == "1sg":
        return base + y + h4 + "m"
    if pers == "2sg":
        return base + "s" + h4 + "n"
    if pers == "1pl":
        return base + y + h4 + "z"
    if pers == "2pl":
        return base + "s" + h4 + "n" + h4 + "z"
    if pers == "3pl":
        return base + "l" + h2 + "r"
    return base


def _apply_person_past(base, pers):
    if pers == "3sg":
        return base
    lv = _last_vowel(base)
    h2 = _harm2(lv)
    h4 = _harm4(lv)
    if pers == "1sg":
        return base + "m"
    if pers == "2sg":
        return base + "n"
    if pers == "1pl":
        return base + "k"
    if pers == "2pl":
        return base + "n" + h4 + "z"
    if pers == "3pl":
        return base + "l" + h2 + "r"
    return base


def _conjugate_verb(target_inf, feat):
    """Conjugate a Turkish infinitive (ending in -mak/-mek) using parsed features."""
    if not target_inf.endswith(("mak", "mek")):
        return target_inf
    stem = target_inf[:-3]
    if not stem:
        return target_inf

    if feat["voice"] == "pass" and not stem.endswith(_ALREADY_PASSIVE_STEMS):
        stem = _apply_passive(stem)

    if feat["abil"] == "pos":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        stem = s_soft + y + _harm2(_last_vowel(s_soft)) + "bil"
    elif feat["abil"] == "neg":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h2a = _harm2(_last_vowel(s_soft))
        stem = s_soft + y + h2a + "m" + h2a

    neg = feat["neg"] and feat["abil"] != "neg"
    if neg:
        stem = stem + "m" + _harm2(_last_vowel(stem))

    form = feat["form"]
    pers = feat["pers"]
    cop = feat["cop"]
    lv = _last_vowel(stem)
    h2 = _harm2(lv)
    h4 = _harm4(lv)

    if form == "inf":
        return stem + "m" + h2 + "k"
    if form == "inf_loc":
        suf = "t" + h2 + ("n" if cop.endswith("n") else "")
        return stem + "m" + h2 + "k" + suf
    if form == "vn":
        vn_base = stem + "m" + h2
        return vn_base + _reharm_suffix(vn_base, cop)
    if form in ("imp_2sg", "imp_2sg_neg"):
        return stem
    if form == "imp_sana":
        return stem + "s" + h2 + "n" + h2
    if form == "imp_saniza":
        return stem + "s" + h2 + "n" + ("ı" if h2 == "a" else "i") + "z" + h2
    if form == "imp_2pl":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h4s = _harm4(_last_vowel(s_soft))
        base = s_soft + y + h4s + "n"
        return base + (h4s + "z" if pers == "2pl_pol" else "")
    if form == "imp_3":
        base = stem + "s" + h4 + "n"
        return base + ("l" + h2 + "r" if pers == "3pl" else "")
    if form == "opt":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h2s = _harm2(_last_vowel(s_soft))
        i2 = "ı" if h2s == "a" else "i"
        return s_soft + y + h2s + ("y" if pers == "1sg" else "l") + i2 + "m"

    if form == "conv_ip":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        return s_soft + y + _harm4(_last_vowel(s_soft)) + "p"
    if form == "conv_arak":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h2s = _harm2(_last_vowel(s_soft))
        return s_soft + y + h2s + "r" + h2s + "k"
    if form == "conv_inca":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        return s_soft + y + _harm4(_last_vowel(s_soft)) + "nc" + _harm2(_last_vowel(s_soft))
    if form == "conv_madan":
        return stem + "m" + h2 + "d" + h2 + "n"
    if form == "conv_dikce":
        dt = _d_or_t(stem)
        return stem + dt + h4 + "kç" + h2

    if form == "part_an":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        base = s_soft + y + _harm2(_last_vowel(s_soft)) + "n"
        return base + _reharm_suffix(base, cop)

    if form == "part_dik":
        dt = _d_or_t(stem)
        if cop in ("", "lar", "ler"):
            return stem + dt + h4 + "k" + _reharm_suffix(stem, cop)
        return stem + dt + h4 + "ğ" + _reharm_suffix(stem, cop)

    if form == "part_acak":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h2s = _harm2(_last_vowel(s_soft))
        if cop in ("", "lar", "ler"):
            return s_soft + y + h2s + "c" + h2s + "k" + _reharm_suffix(s_soft, cop)
        return s_soft + y + h2s + "c" + h2s + "ğ" + _reharm_suffix(s_soft, cop)

    if form == "pres":
        if stem.endswith(("de", "ye")) and (len(stem) == 2 or stem[-3] == " "):
            s_pre = stem[:-1]
            v_pre = "i"
        elif stem[-1] in _VOWELS:
            s_pre = stem[:-1]
            v_pre = _harm4(_last_vowel(s_pre)) if s_pre else "i"
        else:
            s_pre = _soft_verb_stem(stem)
            v_pre = _harm4(_last_vowel(s_pre))
        base = s_pre + v_pre + "yor"
        if cop == "past":
            return _apply_person_past(base + "du", pers)
        if cop == "evid":
            return _apply_person_gen(base + "muş", pers)
        if cop == "cond":
            return _apply_person_past(base + "sa", pers)
        if cop == "ken":
            return base + "ken"
        if cop == "dir":
            return base + "dur"
        return _apply_person_gen(base, pers)

    if form == "fut":
        s_soft = _soft_verb_stem(stem)
        y = "y" if s_soft[-1] in _VOWELS else ""
        h2s = _harm2(_last_vowel(s_soft))
        i2 = "ı" if h2s == "a" else "i"
        if cop == "past":
            return _apply_person_past(s_soft + y + h2s + "c" + h2s + "kt" + i2, pers)
        if cop == "evid":
            return _apply_person_gen(s_soft + y + h2s + "c" + h2s + "km" + i2 + "ş", pers)
        if cop == "cond":
            return _apply_person_past(s_soft + y + h2s + "c" + h2s + "ks" + h2s, pers)
        if cop == "dir":
            base = s_soft + y + h2s + "c" + h2s + "k"
            if pers == "3pl":
                return base + "l" + h2s + "rd" + i2 + "r"
            return base + "t" + i2 + "r"
        if pers in ("1sg", "1pl"):
            return s_soft + y + h2s + "c" + h2s + "ğ" + i2 + ("m" if pers == "1sg" else "z")
        return _apply_person_gen(s_soft + y + h2s + "c" + h2s + "k", pers)

    if form == "past":
        dt = _d_or_t(stem)
        base = stem + dt + h4
        if cop == "cond":
            return _apply_person_past(base + "ys" + h2, pers)
        return _apply_person_past(base, pers)

    if form == "evid":
        base = stem + "m" + h4 + "ş"
        if cop == "past":
            return _apply_person_past(base + "t" + h4, pers)
        if cop == "cond":
            return _apply_person_past(base + "s" + h2, pers)
        if cop == "dir":
            return base + "t" + h4 + "r"
        if cop == "ken":
            return base + "ken"
        return _apply_person_gen(base, pers)

    if form == "cond":
        base = stem + "s" + h2
        if cop == "past":
            return _apply_person_past(base + "yd" + ("ı" if h2 == "a" else "i"), pers)
        return _apply_person_past(base, pers)

    if form == "nec":
        base = stem + "m" + h2 + "l" + ("ı" if h2 == "a" else "i")
        if cop == "past":
            return _apply_person_past(base + "yd" + ("ı" if h2 == "a" else "i"), pers)
        return _apply_person_gen(base, pers)

    if form == "aor":
        if neg or feat["abil"] == "neg":
            if pers == "1sg" and not cop:
                return stem + "m"
            if pers == "1pl" and not cop:
                return stem + "y" + ("ı" if h2 == "a" else "i") + "z"
            base = stem + "z"
        else:
            last_tok = stem.split()[-1]
            if last_tok in _IRREG_AORIST:
                base = (stem[:-len(last_tok)] + _IRREG_AORIST[last_tok]) if " " in stem else _IRREG_AORIST[last_tok]
            elif stem.endswith(_COMPOUND_ET_SUFFIXES):
                base = stem[:-2] + "eder"
            elif stem[-1] in _VOWELS:
                base = stem + "r"
            else:
                sylls = sum(1 for ch in last_tok if ch in _VOWELS)
                base = stem + (h2 if sylls <= 1 else h4) + "r"
        if cop == "past":
            return _apply_person_past(base + "d" + _harm4(_last_vowel(base)), pers)
        if cop == "evid":
            return _apply_person_gen(base + "m" + _harm4(_last_vowel(base)) + "ş", pers)
        if cop == "cond":
            return _apply_person_past(base + "s" + _harm2(_last_vowel(base)), pers)
        if cop == "ken":
            return base + "ken"
        return _apply_person_gen(base, pers)

    return target_inf


def _strip_verb_stem(word, src_stems):
    for st in src_stems:
        alts = [st]
        if st.endswith("et"):
            alts.append(st[:-2] + "ed")
        elif st in _SOFTEN_VERB_STEMS:
            alts.append(_SOFTEN_VERB_STEMS[st])
        for a in alts:
            if word.startswith(a):
                return word[len(a):]
        if st[-1] in ("a", "e"):
            base = st[:-1]
            if word.startswith(base):
                rem = word[len(base):]
                if re.match(r"^[ıiuü]yor", rem):
                    return rem
    return None


def _find_verb_features(phrase_l, src_stems=None):
    """Locate the inflected verb token in phrase_l and parse its features."""
    tokens = phrase_l.split()
    if not tokens:
        return None
    stems = src_stems if src_stems is not None else _KNOWN_SRC_VERB_STEMS
    order = [len(tokens) - 1] + list(range(len(tokens) - 1))
    for i in order:
        w = tokens[i].strip(".,;:!?\"'’“”")
        tail = _strip_verb_stem(w, stems)
        if tail is not None:
            feat = _parse_verb_tail(tail)
            if feat is not None:
                return i, feat
    return None


def _transfer_verb_suggestions(phrase_l, target_infs, src_stems=None, preserve_context=False):
    """Conjugate target infinitives to match the inflected verb inside phrase_l."""
    parsed = _find_verb_features(phrase_l, src_stems)
    if parsed is None:
        return list(target_infs)
    tok_i, feat = parsed
    tokens = phrase_l.split()
    out = []
    for tg in target_infs:
        if tg.endswith(("mak", "mek")) and not tg.startswith(("…", "-")):
            conj = _conjugate_verb(tg, feat)
            if preserve_context:
                conj = " ".join(tokens[:tok_i] + [conj] + tokens[tok_i + 1:])
            if conj not in out:
                out.append(conj)
        else:
            if tg not in out:
                out.append(tg)
    return out


def _reharm_noun_rest(stem, rest):
    if not rest:
        return ""
    lv = _last_vowel(stem)
    h2 = _harm2(lv)
    h4 = _harm4(lv)
    dt = _d_or_t(stem)
    v_end = stem[-1] in _VOWELS
    table = {
        "a": ("y" if v_end else "") + h2, "e": ("y" if v_end else "") + h2,
        "ya": ("y" if v_end else "") + h2, "ye": ("y" if v_end else "") + h2,
        "ı": ("y" if v_end else "") + h4, "i": ("y" if v_end else "") + h4,
        "u": ("y" if v_end else "") + h4, "ü": ("y" if v_end else "") + h4,
        "yı": ("y" if v_end else "") + h4, "yi": ("y" if v_end else "") + h4,
        "yu": ("y" if v_end else "") + h4, "yü": ("y" if v_end else "") + h4,
        "da": dt + h2, "de": dt + h2, "ta": dt + h2, "te": dt + h2,
        "dan": dt + h2 + "n", "den": dt + h2 + "n", "tan": dt + h2 + "n", "ten": dt + h2 + "n",
        "ın": ("n" if v_end else "") + h4 + "n", "in": ("n" if v_end else "") + h4 + "n",
        "un": ("n" if v_end else "") + h4 + "n", "ün": ("n" if v_end else "") + h4 + "n",
        "nın": ("n" if v_end else "") + h4 + "n", "nin": ("n" if v_end else "") + h4 + "n",
        "nun": ("n" if v_end else "") + h4 + "n", "nün": ("n" if v_end else "") + h4 + "n",
        "la": ("y" if v_end else "") + "l" + h2, "le": ("y" if v_end else "") + "l" + h2,
        "yla": ("y" if v_end else "") + "l" + h2, "yle": ("y" if v_end else "") + "l" + h2,
        "sı": ("s" if v_end else "") + h4, "si": ("s" if v_end else "") + h4,
        "su": ("s" if v_end else "") + h4, "sü": ("s" if v_end else "") + h4,
        "sına": ("s" if v_end else "") + h4 + "n" + h2, "sine": ("s" if v_end else "") + h4 + "n" + h2,
        "sını": ("s" if v_end else "") + h4 + "n" + h4, "sini": ("s" if v_end else "") + h4 + "n" + h4,
        "sında": ("s" if v_end else "") + h4 + "nd" + h2, "sinde": ("s" if v_end else "") + h4 + "nd" + h2,
        "sından": ("s" if v_end else "") + h4 + "nd" + h2 + "n", "sinden": ("s" if v_end else "") + h4 + "nd" + h2 + "n",
        "sının": ("s" if v_end else "") + h4 + "n" + h4 + "n", "sinin": ("s" if v_end else "") + h4 + "n" + h4 + "n",
        "ına": ("s" if v_end else "") + h4 + "n" + h2, "ine": ("s" if v_end else "") + h4 + "n" + h2,
        "una": ("s" if v_end else "") + h4 + "n" + h2, "üne": ("s" if v_end else "") + h4 + "n" + h2,
        "ını": ("s" if v_end else "") + h4 + "n" + h4, "ini": ("s" if v_end else "") + h4 + "n" + h4,
        "unu": ("s" if v_end else "") + h4 + "n" + h4, "ünü": ("s" if v_end else "") + h4 + "n" + h4,
        "ında": ("s" if v_end else "") + h4 + "nd" + h2, "inde": ("s" if v_end else "") + h4 + "nd" + h2,
        "unda": ("s" if v_end else "") + h4 + "nd" + h2, "ünde": ("s" if v_end else "") + h4 + "nd" + h2,
        "ından": ("s" if v_end else "") + h4 + "nd" + h2 + "n", "inden": ("s" if v_end else "") + h4 + "nd" + h2 + "n",
        "undan": ("s" if v_end else "") + h4 + "nd" + h2 + "n", "ünden": ("s" if v_end else "") + h4 + "nd" + h2 + "n",
        "ının": ("s" if v_end else "") + h4 + "n" + h4 + "n", "inin": ("s" if v_end else "") + h4 + "n" + h4 + "n",
        "unun": ("s" if v_end else "") + h4 + "n" + h4 + "n", "ünün": ("s" if v_end else "") + h4 + "n" + h4 + "n",
        "na": ("s" if v_end else "") + h4 + "n" + h2, "ne": ("s" if v_end else "") + h4 + "n" + h2,
        "nı": ("s" if v_end else "") + h4 + "n" + h4, "ni": ("s" if v_end else "") + h4 + "n" + h4,
        "nda": ("s" if v_end else "") + h4 + "nd" + h2, "nde": ("s" if v_end else "") + h4 + "nd" + h2,
        "ndan": ("s" if v_end else "") + h4 + "nd" + h2 + "n", "nden": ("s" if v_end else "") + h4 + "nd" + h2 + "n",
        "nın": ("s" if v_end else "") + h4 + "n" + h4 + "n",
        "ımız": ("" if v_end else h4) + "m" + h4 + "z", "imiz": ("" if v_end else h4) + "m" + h4 + "z",
        "umuz": ("" if v_end else h4) + "m" + h4 + "z", "ümüz": ("" if v_end else h4) + "m" + h4 + "z",
        "ınız": ("" if v_end else h4) + "n" + h4 + "z", "iniz": ("" if v_end else h4) + "n" + h4 + "z",
        "unuz": ("" if v_end else h4) + "n" + h4 + "z", "ünüz": ("" if v_end else h4) + "n" + h4 + "z",
        "ımızdan": ("" if v_end else h4) + "m" + h4 + "zd" + h2 + "n",
        "imizden": ("" if v_end else h4) + "m" + h4 + "zd" + h2 + "n",
        "lı": "l" + h4, "li": "l" + h4, "lu": "l" + h4, "lü": "l" + h4,
        "sız": "s" + h4 + "z", "siz": "s" + h4 + "z", "suz": "s" + h4 + "z", "süz": "s" + h4 + "z",
        "lık": "l" + h4 + "k", "lik": "l" + h4 + "k", "luk": "l" + h4 + "k", "lük": "l" + h4 + "k",
        "ca": "c" + h2, "ce": "c" + h2, "ça": "ç" + h2, "çe": "ç" + h2,
    }
    return table.get(rest, rest)


def _inflect_noun(dst_stem, tail):
    """Attach a re-harmonized Turkish noun/adjective suffix tail to dst_stem."""
    if not tail:
        return dst_stem
    apos = ""
    if tail[0] in ("'", "’"):
        apos = tail[0]
        tail = tail[1:]
        if not tail:
            return dst_stem + apos
    m_pl = re.match(r"^l[ae]r(.*)$", tail)
    if m_pl:
        lv = _last_vowel(dst_stem)
        pl_stem = dst_stem + apos + "l" + _harm2(lv) + "r"
        return pl_stem + _reharm_noun_rest(pl_stem, m_pl.group(1))
    stem_soft = dst_stem
    if not apos and tail[0] in _VOWELS and dst_stem.endswith("k") and len(dst_stem) > 3 and not dst_stem.endswith(("ok", "ek", "ak")):
        stem_soft = dst_stem[:-1] + "ğ"
    return (stem_soft if not apos else dst_stem) + apos + _reharm_noun_rest(dst_stem, tail)


def _transfer_noun_suggestions(word_l, src_root_pat, dst_stems):
    """Strip matched src_root prefix from single-word word_l and re-inflect dst_stems."""
    m = re.match(r"^(" + src_root_pat + r")(.*)$", word_l)
    if not m:
        return list(dst_stems)
    tail = m.group(2)
    return [_inflect_noun(st, tail) for st in dst_stems]


# ===========================================================================
# 3. Rule Compilers & Formatters
# ===========================================================================

def _compile_word_rules(items):
    """Compile case-insensitive word rules without re.IGNORECASE (matched on TR_LOWER_TABLE)."""
    compiled = []
    for rule_id, cat, pattern, short_msg, full_msg, suggs in items:
        compiled.append((
            rule_id,
            cat,
            re.compile(WORD_BOUND_L + "(?:" + pattern + ")" + WORD_BOUND_R, re.UNICODE),
            short_msg,
            full_msg,
            suggs,
        ))
    return compiled


def _compile_static_rules(items):
    """Compile static tuple-suggestion rules from Dil Yâresi."""
    compiled = []
    for rule_id, cat, pattern, short_msg, full_msg, suggs in items:
        has_inf = any(s.endswith(("mak", "mek")) and not s.startswith(("…", "-")) for s in suggs)
        compiled.append((
            rule_id,
            cat,
            re.compile(WORD_BOUND_L + "(?:" + pattern + ")" + WORD_BOUND_R, re.UNICODE),
            short_msg,
            full_msg,
            suggs,
            has_inf,
        ))
    return compiled


def _format_static_suggestions(orig, suggs):
    if not suggs:
        return []
    out = []
    for s in suggs:
        if s and s[0].islower() and orig and orig[0].isupper():
            out.append(preserve_case(orig, s))
        else:
            out.append(s)
    return out


# ===========================================================================
# 4. Core Rules (RAW_RULES)
# ===========================================================================

RAW_RULES = [
    # --- 1. Question clitic -mi/-mı/-mu/-mü attached ---
    ("q_geldimi", "grammar", r"(geldi|gitti|oldu|bitti|kaldı|verdi|aldı|yaptı|baktı|duydu|bildi|çıktı|girdi|gördü|sordu|okudu|yazdı|söyledi|anladı)(m[ıiuü])",
     "Soru eki ayrı yazılır", "TDK kuralına göre soru eki olan 'mi/mı/mu/mü' her zaman ayrı yazılır.",
     lambda m: [f"{m.group(1)} {m.group(2)}"]),
    ("q_yormusun", "grammar", r"([a-zçğıöşüâîû]+yor)(m[ıiuü](?:sun|sınız|yum|yuz|lar|ler|yd[ıiuü]|ym[ıiuü]ş)?)",
     "Soru eki ayrı yazılır", "TDK kuralına göre şimdiki zamanla gelen soru eki ayrı yazılır.",
     lambda m: [f"{m.group(1)} {m.group(2)}"]),
    ("q_gordunmu", "grammar", r"([a-zçğıöşüâîû]+(?:d[ıiuü]n|t[ıiuü]n|d[ıiuü]k|t[ıiuü]k|d[ıiuü]n[ıiuü]z|t[ıiuü]n[ıiuü]z|acak|ecek|m[ıiuü]ş|ir|ır|ur|ür|ar|er))(m[ıiuü](?:s[ıiuü]n|s[ıiuü]n[ıiuü]z|y[ıiuü]m|y[ıiuü]z)?)",
     "Soru eki ayrı yazılır", "TDK kuralına göre soru eki olan 'mi/mı/mu/mü' kendinden önceki sözcükten ayrı yazılır.",
     lambda m: [] if m.group(0) in Q_GORDUNMU_EXCLUDED else [f"{m.group(1)} {m.group(2)}"]),

    # --- 2. Compound & 'şey' spacing errors ---
    ("sp_hersey", "grammar", r"herşey", "‘her şey’ ayrı yazılır", "‘Şey’ sözcüğü her zaman ayrı yazılır (TDK).", lambda m: ["her şey"]),
    ("sp_birsey", "grammar", r"birşey", "‘bir şey’ ayrı yazılır", "‘Şey’ sözcüğü her zaman ayrı yazılır (TDK).", lambda m: ["bir şey"]),
    ("sp_hicbirsey", "grammar", r"hiçbirşey", "‘hiçbir şey’ ayrı yazılır", "‘Şey’ sözcüğü her zaman ayrı yazılır (TDK).", lambda m: ["hiçbir şey"]),
    ("sp_bisey", "grammar", r"bişey", "‘bir şey’ olarak yazılır", "Ölçünlü yazıda ‘bir şey’ tercih edilir (TDK).", lambda m: ["bir şey"]),
    ("sp_pekcok", "grammar", r"pekçok", "‘pek çok’ ayrı yazılır", "TDK kuralına göre ‘pek çok’ ayrı yazılır.", lambda m: ["pek çok"]),
    ("sp_yada", "grammar", r"yada", "‘ya da’ ayrı yazılır", "TDK kuralına göre ‘ya da’ bağlacı ayrı yazılır.", lambda m: ["ya da"]),
    ("sp_hosgeldin", "grammar", r"hoşgeldin(iz)?", "‘hoş geldin’ ayrı yazılır", "TDK kuralına göre ‘hoş geldin’ ayrı yazılır.", lambda m: [f"hoş geldin{m.group(1) or ''}"]),
    ("sp_sagol", "grammar", r"sağol(un|asın)?", "‘sağ ol’ ayrı yazılır", "TDK kuralına göre ‘sağ ol’ ayrı yazılır.", lambda m: [f"sağ ol{m.group(1) or ''}"]),
    ("sp_farket", "grammar", r"farke(?:t|d)[a-zçğıöşü]*", "‘fark et-’ ayrı yazılır", "Ses düşmesi veya türemesi olmadığı için ‘fark etmek’ ayrı yazılır (TDK).",
     lambda m: _transfer_verb_suggestions(m.group(0), ["fark etmek"], ("farket",))),
    ("sp_terket", "grammar", r"terke(?:t|d)[a-zçğıöşü]*", "‘terk et-’ ayrı yazılır", "Ses olayı olmadığı için ‘terk etmek’ ayrı yazılır (TDK).",
     lambda m: _transfer_verb_suggestions(m.group(0), ["terk etmek"], ("terket",))),
    ("sp_ardarda", "grammar", r"ardarda", "‘art arda’ ayrı yazılır", "TDK kuralına göre ‘art arda’ ayrı ve ‘t’ ile yazılır.", lambda m: ["art arda"]),
    ("sp_apartopar", "grammar", r"apartopar", "‘apar topar’ ayrı yazılır", "TDK kuralına göre ‘apar topar’ ayrı yazılır.", lambda m: ["apar topar"]),
    ("sp_onyuz", "grammar", r"önyüz([a-zçğıöşü]*)", "‘ön yüz’ ayrı yazılır", "TDK kuralına göre ‘ön yüz’ ayrı yazılır.", lambda m: [f"ön yüz{m.group(1) or ''}"]),
    ("sp_birkac", "grammar", r"bir\s+kaç", "‘birkaç’ bitişik yazılır", "Belirsizlik sıfatı ‘birkaç’ bitişik yazılır (TDK).", lambda m: ["birkaç"]),
    ("sp_bircok", "grammar", r"bir\s+çok", "‘birçok’ bitişik yazılır", "Belirsizlik sıfatı ‘birçok’ bitişik yazılır (TDK).", lambda m: ["birçok"]),
    ("sp_hicbir", "grammar", r"hiç\s+bir", "‘hiçbir’ bitişik yazılır", "Belirsizlik sıfatı ‘hiçbir’ bitişik yazılır (TDK).", lambda m: ["hiçbir"]),
    ("sp_herhangi", "grammar", r"her\s+hangi", "‘herhangi’ bitişik yazılır", "TDK kuralına göre ‘herhangi’ bitişik yazılır.", lambda m: ["herhangi"]),

    # --- 3. Lexicalized 'ki' errors ---
    ("ki_mademki", "grammar", r"madem\s+ki", "‘mademki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘mademki’ bitişik yazılır (TDK).", lambda m: ["mademki"]),
    ("ki_halbuki", "grammar", r"(h[aâ]lbu)\s+ki", "‘hâlbuki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘hâlbuki’ bitişik yazılır (TDK).", lambda m: ["hâlbuki"]),
    ("ki_oysaki", "grammar", r"oysa\s+ki", "‘oysaki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘oysaki’ bitişik yazılır (TDK).", lambda m: ["oysaki"]),
    ("ki_sanki", "grammar", r"san\s+ki", "‘sanki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘sanki’ bitişik yazılır (TDK).", lambda m: ["sanki"]),
    ("ki_megerki", "grammar", r"meğer\s+ki", "‘meğerki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘meğerki’ bitişik yazılır (TDK).", lambda m: ["meğerki"]),
    ("ki_cunku", "grammar", r"(?:çün\s+k[iü]|çünki)", "‘çünkü’ bitişik yazılır", "Kalıplaşmış bağlaç ‘çünkü’ bitişik yazılır (TDK).", lambda m: ["çünkü"]),
    ("ki_belki", "grammar", r"bel\s+ki", "‘belki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘belki’ bitişik yazılır (TDK).", lambda m: ["belki"]),
    ("ki_illaki", "grammar", r"ill[aâ]\s+ki", "‘illaki’ bitişik yazılır", "Kalıplaşmış bağlaç ‘illaki’ bitişik yazılır (TDK).", lambda m: ["illaki"]),
    ("ki_tabiiki", "grammar", r"(?:tabi{1,2}ki|tabi\s+ki)", "‘tabii ki’ olarak ayrı yazılır", "‘Tabii’ çift ‘i’ ile yazılır ve bağlaç olan ‘ki’ ayrı bırakılır (TDK).", lambda m: ["tabii ki"]),
    ("ki_neki", "grammar", r"neki", "‘ne ki’ ayrı yazılır", "Bağlaç olan ‘ki’ burada ayrı yazılmalıdır.", lambda m: ["ne ki"]),
    ("ki_iyiki", "grammar", r"iyiki", "‘iyi ki’ ayrı yazılır", "Bağlaç olan ‘ki’ burada ayrı yazılmalıdır.", lambda m: ["iyi ki"]),

    # --- 4. Pleonasms / Anlatım Bozukluğu (Gereksiz Sözcük) ---
    ("pl_geri_iade", "pleonasm", r"geri\s+iade", "Gereksiz sözcük: ‘geri iade’", "‘İade’ zaten geri vermek anlamını taşır; ‘geri’ sözcüğü gereksizdir.", lambda m: ["iade"]),
    ("pl_gizli_sir", "pleonasm", r"gizli\s+(sır[a-zçğıöşü]*)", "Gereksiz sözcük: ‘gizli sır’", "‘Sır’ zaten gizlidir; ‘gizli’ sıfatı anlatımı ağırlaştırır.", lambda m: [m.group(1)]),
    ("pl_fisilda", "pleonasm", r"alçak\s+sesle\s+(fısılda[a-zçğıöşü]*)", "Gereksiz sözcük: ‘alçak sesle’", "‘Fısıldamak’ zaten alçak sesle söylemek demektir.", lambda m: [m.group(1)]),
    ("pl_bagir", "pleonasm", r"yüksek\s+sesle\s+(bağır[a-zçğıöşü]*)", "Gereksiz sözcük: ‘yüksek sesle’", "‘Bağırmak’ zaten yüksek sesle söylemek demektir.", lambda m: [m.group(1)]),
    ("pl_hala_daha", "pleonasm", r"h[aâ]l[aâ]\s+daha", "Gereksiz sözcük: ‘hâlâ daha’", "‘Hâlâ’ ve ‘daha’ aynı süreklilik anlamını taşır.", lambda m: ["hâlâ"]),
    ("pl_sifir_eksi", "pleonasm", r"sıfırın\s+altında\s+eksi", "Gereksiz sözcük: ‘sıfırın altında eksi’", "Sıfırın altındaki değerler zaten eksidir; yalnızca birini kullanın.", lambda m: ["sıfırın altında", "eksi"]),
    ("pl_birlikte_beraber", "pleonasm", r"(birlikte\s+beraber|beraber\s+birlikte)", "Gereksiz sözcük", "Eş anlamlı ‘birlikte’ ve ‘beraber’ sözcüklerinden yalnızca biri yeterlidir.", lambda m: ["birlikte", "beraber"]),
    ("pl_tekrar_yinele", "pleonasm", r"tekrar\s+(yinele[a-zçğıöşü]*)", "Gereksiz sözcük: ‘tekrar yinelemek’", "‘Yinelemek’ zaten tekrar etmek demektir.", lambda m: [m.group(1)]),
    ("pl_bizzat_kendisi", "pleonasm", r"bizzat\s+(kendisi|kendim|kendin|kendileri)", "Gereksiz sözcük: ‘bizzat kendisi’", "‘Bizzat’ ve ‘kendisi’ aynı anlamı taşır; biri yeterlidir.", lambda m: ["bizzat", m.group(1)]),
    ("pl_mevcut_olan", "pleonasm", r"mevcut\s+olan", "Gereksiz sözcük: ‘mevcut olan’", "‘Mevcut’ tek başına yeterlidir; ‘olan’ ortacı düşürülebilir.", lambda m: ["mevcut"]),
    ("pl_karsilikli_mektup", "pleonasm", r"karşılıklı\s+(mektuplaş[a-zçğıöşü]*)", "Gereksiz sözcük: ‘karşılıklı mektuplaşmak’", "İşteş fiil ‘mektuplaşmak’ zaten karşılıklı anlamını taşır.", lambda m: [m.group(1)]),
    ("pl_ucretsiz_bedava", "pleonasm", r"(ücretsiz\s+bedava|bedava\s+ücretsiz)", "Gereksiz sözcük", "‘Ücretsiz’ ve ‘bedava’ eş anlamlıdır; yalnızca birini kullanın.", lambda m: ["ücretsiz"]),
    ("pl_yaklasik_olarak", "pleonasm", r"yaklaşık\s+olarak", "Daha sade kullanım: ‘yaklaşık’", "‘Olarak’ sözcüğü çıkarıldığında anlatım daha akıcı olur.", lambda m: ["yaklaşık"]),
    ("pl_eski_ani", "pleonasm", r"eski\s+(anı|anılar|anım|anın|anısı|anıları|anılarımız)", "Gereksiz sözcük: ‘eski anı’", "‘Anı’ zaten geçmişe aittir; ‘eski’ sıfatı gereksizdir.", lambda m: [m.group(1)]),
    ("pl_ilk_oncelik", "pleonasm", r"ilk\s+önceli(k|ği|ğim|ğin|ğimiz|ğimizde)", "Gereksiz sözcük: ‘ilk öncelik’", "‘Öncelik’ zaten ilk sırada olma anlamı taşır.", lambda m: [f"önceli{m.group(1)}"]),
    ("pl_yeni_bastan_tekrar", "pleonasm", r"yeni\s+baştan\s+tekrar", "Gereksiz sözcük", "‘Yeni baştan’ zaten tekrar anlamını içerir.", lambda m: ["yeni baştan"]),
    ("pl_en_nihayetinde", "pleonasm", r"en\s+nihayetinde", "Daha sade Türkçe: ‘sonunda’", "‘Nihayetinde’ zaten ‘en sonunda’ anlamı taşır; ‘sonunda’ veya ‘neticede’ daha durudur.", lambda m: ["sonunda", "nihayetinde"]),
    ("pl_su_an_itibariyla", "style", r"şu\s+an\s+itibarıyla", "Daha sade Türkçe: ‘şu an’ / ‘şimdi’", "Kurumsal dolaylama yerine ‘şu an’ veya ‘şimdi’ daha akıcıdır.", lambda m: ["şu an", "şimdi"]),
    ("pl_ne_ne_olumsuz", "grammar", r"ne\s+\S+(?:\s+\S+)?\s+ne\s+(?:de\s+)?\S+\s+[a-zçğıöşü]+(?:m[ae]d[ıi]|m[ae]y[ae]c[ae]k|m[ıiuü]yor|m[ae]z|m[ae]m[ıi]ş)\b",
     "‘ne … ne de’ ile olumlu yüklem", "‘Ne … ne de’ bağlacı zaten olumsuzluk anlamı katar; yüklem genellikle olumlu kurulmalıdır.",
     lambda m: []),

    # --- 5. Translationese / Çeviri Kokan Kalıplar ("Güzel Dil Kullanımı") ---
    ("tr_gunun_sonunda", "style", r"günün\s+sonunda", "Çeviri kokan kalıp: ‘günün sonunda’", "İngilizce ‘at the end of the day’ kalıbının çevirisidir; ‘sonunda’, ‘sonuçta’ veya ‘özetle’ daha doğal Türkçedir.",
     lambda m: ["sonuçta", "özetle", "sonunda"]),
    ("tr_fark_yarat", "style", r"fark\s+(yarat[a-zçğıöşü]*)", "Çeviri kokan kalıp: ‘fark yaratmak’", "İngilizce ‘make a difference’ çevirisidir; bağlama göre ‘fark oluşturmak’, ‘etki bırakmak’ veya ‘değişim sağlamak’ düşünülebilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["fark oluşturmak"], ("yarat",))),
    ("tr_oldugu_gercegi", "style", r"olduğu\s+gerçeği(ni|ne|nde|nden|yle)?", "Çeviri kokan kalıp: ‘olduğu gerçeği’", "İngilizce ‘the fact that…’ çevirisinden kaynaklanan ağır bir yapıdır; tümceyi sadeleştirmeyi düşünebilirsiniz.",
     lambda m: []),
    ("tr_iyi_vakit", "style", r"iyi\s+vakit\s+(geçir[a-zçğıöşü]*)", "Doğal Türkçe önerisi: ‘hoş/güzel vakit’", "İngilizce ‘have a good time’ yerine Türkçede ‘güzel vakit geçirmek’ veya ‘hoş vakit geçirmek’ daha doğaldır.",
     lambda m: [f"güzel vakit {m.group(1)}", f"hoş vakit {m.group(1)}"]),
    ("tr_sans_ver", "style", r"şans\s+(ver[a-zçğıöşü]*)", "Doğal Türkçe önerisi: ‘imkân tanımak / fırsat vermek’", "‘Give a chance’ kalıbı yerine ‘imkân tanımak’ veya ‘fırsat vermek’ daha akıcı Türkçedir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["fırsat vermek", "imkân tanımak"], ("ver",))),
    ("tr_toplanti_gercek", "style", r"toplantı\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘toplantı yapmak’", "‘Gerçekleştirmek’ yerine yalın eylem ‘toplantı yapmak’ daha doğaldır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["toplantı yapmak"], ("gerçekleştir",))),
    ("tr_ziyaret_gercek", "style", r"ziyaret\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘ziyaret etmek’", "Yalın eylem ‘ziyaret etmek’ daha duru bir Türkçedir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["ziyaret etmek"], ("gerçekleştir",))),
    ("tr_basvuru_gercek", "style", r"başvuru\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘başvurmak’", "Yalın eylem ‘başvurmak’ veya ‘başvuru yapmak’ daha akıcıdır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["başvurmak", "başvuru yapmak"], ("gerçekleştir",))),
    ("tr_aciklama_gercek", "style", r"açıklama\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘açıklama yapmak’", "Yalın eylem ‘açıklama yapmak’ veya ‘açıklamak’ daha akıcıdır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["açıklama yapmak", "açıklamak"], ("gerçekleştir",))),
    ("tr_iletisim_gercek", "style", r"iletişim\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘iletişim kurmak’", "Türkçede ‘iletişim kurmak’ daha doğaldır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["iletişim kurmak"], ("gerçekleştir",))),
    ("tr_duyuru_gercek", "style", r"duyuru\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘duyurmak’", "Yalın eylem ‘duyurmak’ veya ‘duyuru yapmak’ daha akıcıdır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["duyurmak", "duyuru yapmak"], ("gerçekleştir",))),
    ("tr_kontrol_gercek", "style", r"kontrol\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘kontrol etmek’", "Yalın eylem ‘kontrol etmek’ daha akıcıdır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["kontrol etmek"], ("gerçekleştir",))),
    ("tr_satis_gercek", "style", r"satış\s+gerçekleştir[a-zçğıöşü]*", "Daha sade Türkçe: ‘satış yapmak’", "Yalın eylem ‘satış yapmak’ veya ‘satmak’ daha akıcıdır.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["satış yapmak", "satmak"], ("gerçekleştir",))),
    ("tr_bir_olarak", "style", r"bir\s+(?:yazar|anne|baba|öğretmen|mühendis|doktor|vatandaş|çalışan|yönetici|öğrenci|uzman|insan|birey|lider|ekip)\s+olarak",
     "Çeviri kokan yapı: ‘bir … olarak’", "İngilizce ‘as a…’ kalıbından gelir; çoğu bağlamda ‘bir’ sözcüğünü düşürmek veya ‘-ken’ kullanmak daha durudur.",
     lambda m: [re.sub(r"^bir\s+", "", m.group(0))]),
    ("tr_sahip_olmak", "style", r"(soruna|fikre|zamana|bilgiye|deneyime|öneme|imkâna|fırsata|hakka|yeteneğe|değere)\s+sahip\s+(olmak|oldu|olan|değil)",
     "Çeviri kokan yapı: ‘sahip olmak’", "İngilizce ‘to have’ çevirisidir; çoğu bağlamda ‘var / yok’ veya ‘-lı/-li’ yapısı daha doğal Türkçedir.",
     lambda m: []),

    # --- 6. Plaza Dili & Yabancı Sözlere Türkçe Karşılıklar ---
    ("tdk_set_etmek", "turkish_word", r"set\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "Plaza dili yerine ‘ayarlamak’, ‘planlamak’ veya ‘belirlemek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["ayarlamak", "planlamak"], ("et",))),
    ("tdk_check_etmek", "turkish_word", r"check\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Check etmek’ yerine ‘kontrol etmek’ veya ‘gözden geçirmek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["kontrol etmek", "gözden geçirmek"], ("et",))),
    ("tdk_forward_etmek", "turkish_word", r"forward\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Forward etmek’ yerine ‘iletmek’ veya ‘yönlendirmek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["iletmek", "yönlendirmek"], ("et",))),
    ("tdk_print_etmek", "turkish_word", r"print\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Print etmek’ yerine ‘yazdırmak’ veya ‘çıktı almak’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["yazdırmak", "çıktı almak"], ("et",))),
    ("tdk_save_etmek", "turkish_word", r"save\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Save etmek’ yerine ‘kaydetmek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["kaydetmek"], ("et",))),
    ("tdk_share_etmek", "turkish_word", r"share\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Share etmek’ yerine ‘paylaşmak’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["paylaşmak"], ("et",))),
    ("tdk_update_etmek", "turkish_word", r"update\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Update etmek’ yerine ‘güncellemek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["güncellemek"], ("et",))),
    ("tdk_download_etmek", "turkish_word", r"download\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Download etmek’ yerine ‘indirmek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["indirmek"], ("et",))),
    ("tdk_upload_etmek", "turkish_word", r"upload\s+e(?:t|d)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Upload etmek’ yerine ‘yüklemek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["yüklemek"], ("et",))),
    ("tdk_revize_etmek", "turkish_word", r"revize\s+(?:et|ed)[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Revize etmek’ yerine ‘gözden geçirmek’, ‘düzeltmek’ veya ‘güncellemek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["gözden geçirmek", "düzeltmek"], ("et",))),
    ("tdk_okeylemek", "turkish_word", r"okeyl(?:e[a-zçğıöşü]*|iyor[a-zçğıöşü]*)", "Türkçe karşılık önerisi", "‘Okeylemek’ yerine ‘onaylamak’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["onaylamak"], ("okeyle",))),
    ("tdk_mail_atmak", "turkish_word", r"mail\s+at[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Mail atmak’ yerine ‘e-posta göndermek’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["e-posta göndermek"], ("at",))),
    ("tdk_meeting_yapmak", "turkish_word", r"meeting\s+yap[a-zçğıöşü]*", "Türkçe karşılık önerisi", "‘Meeting yapmak’ yerine ‘toplantı yapmak’ kullanılabilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["toplantı yapmak"], ("yap",))),
    ("tdk_feedback", "turkish_word", r"feedback", "Türkçe karşılık: ‘geri bildirim’", "TDK karşılığı olarak ‘geri bildirim’ veya ‘geri dönüş’ önerilir.", lambda m: ["geri bildirim", "geri dönüş"]),
    ("tdk_deadline", "turkish_word", r"deadline", "Türkçe karşılık: ‘son tarih’", "‘Deadline’ yerine ‘son tarih’ veya ‘son gün’ kullanılabilir.", lambda m: ["son tarih", "son gün"]),
    ("tdk_online", "turkish_word", r"online", "Türkçe karşılık: ‘çevrim içi’", "TDK tarafından ‘çevrim içi’ karşılığı önerilir.", lambda m: ["çevrim içi"]),
    ("tdk_offline", "turkish_word", r"offline", "Türkçe karşılık: ‘çevrim dışı’", "TDK tarafından ‘çevrim dışı’ karşılığı önerilir.", lambda m: ["çevrim dışı"]),
    ("tdk_link", "turkish_word", r"link", "Türkçe karşılık: ‘bağlantı’", "TDK tarafından ‘bağlantı’ karşılığı önerilir.", lambda m: ["bağlantı"]),
    ("tdk_laptop", "turkish_word", r"laptop", "Türkçe karşılık: ‘dizüstü bilgisayar’", "TDK tarafından ‘dizüstü bilgisayar’ karşılığı önerilir.", lambda m: ["dizüstü bilgisayar"]),
    ("tdk_kriter", "turkish_word", r"kriter(?:ler[a-zçğıöşü]*|i(?:n[aei]?|nde|nden)?|e|de|den|imiz[a-zçğıöşü]*|iniz[a-zçğıöşü]*)?", "Türkçe karşılık: ‘ölçüt’", "TDK tarafından ‘kriter’ yerine ‘ölçüt’ önerilir.",
     lambda m: _transfer_noun_suggestions(m.group(0), "kriter", ["ölçüt"])),
    ("tdk_opsiyon", "turkish_word", r"opsiyon", "Türkçe karşılık: ‘seçenek’", "‘Opsiyon’ yerine ‘seçenek’ daha duru Türkçedir.", lambda m: ["seçenek"]),
    ("tdk_lokasyon", "turkish_word", r"lokasyon(?:u(?:n[aeu]?|nda|ndan)?|a|da|dan|lar[a-zçğıöşü]*|umuz|unuz)?", "Türkçe karşılık: ‘konum’", "‘Lokasyon’ yerine ‘konum’ veya ‘yer’ önerilir.",
     lambda m: _transfer_noun_suggestions(m.group(0), "lokasyon", ["konum", "yer"])),
    ("tdk_efektif", "turkish_word", r"efektif", "Türkçe karşılık: ‘etkili / verimli’", "‘Efektif’ yerine ‘etkili’ veya ‘verimli’ daha doğaldır.", lambda m: ["etkili", "verimli"]),
    ("tdk_spesifik", "turkish_word", r"spesifik", "Türkçe karşılık: ‘belirgin / özel’", "‘Spesifik’ yerine ‘belirgin’, ‘özel’ veya ‘özgül’ önerilir.", lambda m: ["belirgin", "özel"]),
    ("tdk_realite", "turkish_word", r"realite", "Türkçe karşılık: ‘gerçeklik’", "‘Realite’ yerine ‘gerçeklik’ daha duru Türkçedir.", lambda m: ["gerçeklik"]),
    ("tdk_detay", "turkish_word", r"detay(?:[ıiuü]n?|a|da|dan|lar[a-zçğıöşü]*|lı|sız|ımız[a-zçğıöşü]*|iniz[a-zçğıöşü]*)?", "Türkçe karşılık: ‘ayrıntı’", "‘Detay’ yerine ‘ayrıntı’ önerilir.",
     lambda m: _transfer_noun_suggestions(m.group(0), "detay", ["ayrıntı"])),
    ("tdk_trend", "turkish_word", r"trend", "Türkçe karşılık: ‘eğilim’", "‘Trend’ yerine ‘eğilim’ önerilir.", lambda m: ["eğilim"]),
    ("tdk_global", "turkish_word", r"global", "Türkçe karşılık: ‘küresel’", "‘Global’ yerine ‘küresel’ önerilir.", lambda m: ["küresel"]),
    ("tdk_ekstra", "turkish_word", r"ekstra", "Türkçe karşılık: ‘fazladan / ek’", "‘Ekstra’ yerine ‘fazladan’ veya ‘ek’ önerilir.", lambda m: ["fazladan", "ek"]),
    ("tdk_minimum", "turkish_word", r"minimum", "Türkçe karşılık: ‘en az’", "‘Minimum’ yerine ‘en az’ daha doğaldır.", lambda m: ["en az"]),
    ("tdk_maksimum", "turkish_word", r"maksimum", "Türkçe karşılık: ‘en çok’", "‘Maksimum’ yerine ‘en çok’ daha doğaldır.", lambda m: ["en çok"]),
    ("tdk_koordine", "turkish_word", r"koordine\s+(?:et|ed)[a-zçğıöşü]*", "Türkçe karşılık: ‘eş güdümlemek’", "‘Koordine etmek’ yerine ‘eş güdümlemek’ veya ‘düzenlemek’ önerilir.",
     lambda m: _transfer_verb_suggestions(m.group(0), ["eş güdümlemek", "düzenlemek"], ("et",))),
]

COMPILED_WORD_RULES = _compile_word_rules(RAW_RULES)


# ===========================================================================
# 5. Dil Yâresi & Ömer Asım Aksoy Rule Tables
# ===========================================================================

DIL_YARESI_CASE_RULES = (
    ('dy_gr_zul', 'grammar', '(?:zul(?:d[uü]r|sa|m[uü]ş)?|[Zz]uld[uü]r|[Zz]ul\\s+(?:say|gör|ol|değil|addet|kabul)[a-zçğıöşü]*)', "'zul' yerine 'zül' ('züldür') yazın", "'Aşağılık, yüz karası, ayıp' anlamındaki sözcük kalın ünlüyle 'zul / zuldür' değil, ince ünlüyle 'zül / züldür' biçiminde yazılır.", ('zül', 'züldür')),
    ('dy_gr_akli_selim', 'grammar', '[Aa]klı\\s+selim(?:[ie]|de|den|le|in)?', "'aklıselim' bitişik yazılır (sıfat olarak 'sağduyulu')", "'Aklıselim' kelimesi bitişik yazılır ve 'sağduyu' anlamında isimdir; sıfat görevinde kullanılacaksa 'sağduyulu' tercih edilmelidir.", ('aklıselim', 'sağduyulu')),
    ('dy_gr_logar', 'grammar', '(?:logar(?:[aı]|da|dan|lar[a-zçğıöşü]*)?|[Ll]ogar\\s+(?:kapağ|kapak|çukur|deliğ|kuyu)[a-zçğıöşü]*)', "'logar' yerine 'rögar' yazın", "Kanalizasyon kapağı/çukuru anlamındaki sözcüğün doğru yazımı 'logar' değil 'rögar'dır.", ('rögar',)),
    ('dy_gr_zaferle_ayrilmak', 'style', 'zaferle\\s+ayrıl[a-zçğıöşü]+', '"zaferle ayrılmak" yerine "zaferle çıkmak" veya "zafer kazanmak" kullanın.', "Türkçede 'zaferle ayrılmak' yerine 'zafer kazanmak' veya 'zaferle çıkmak' kullanılır.", ('zaferle çıkmak', 'zafer kazanmak')),
    ('dy_gr_ses_dusmeli_cekimeki', 'grammar', '(?:öldür|kes|kır|yap|git|gel|ver|bil|bul|bak|çık|gör|sev|kaç|yat|tut|sat|yaz|iç|çalış|konuş|otur|unut|bırak|götür|getir|bitir|kapat|aç|geç|koş|sür|çek|at)c[ae][mn](?:[ıiuü]?z)?', 'Kestirme ses düşmeli söyleyiş yerine tam gelecek zaman eki (-eceğim/-acaksın) kullanın.', "Ses düşmesiyle yapılan 'öldürcen, kescem, kırcan, yapcam' gibi kestirme söyleyişler yazım ve dil bilgisi kurallarına aykırıdır; ekler tam yazılmalıdır.", ('öldüreceksin', 'keseceğim', 'kıracaksın')),
    ('dy_sp_iddaa', 'grammar', 'iddaa[a-zçğıöşü]*|[İI]ddaa\\s+(?:et(?:mek|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|meli[a-zçğıöşü]*|me[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|ip|ince|erek|en|il[a-zçğıöşü]*))', '"iddaa" yerine "iddia" yazılmalıdır.', "Sözcüğün doğru yazımı 'iddaa' değil 'iddia'dır ('İddaa' yalnızca şans oyunu/marka adıdır).", ('iddia',)),
    ('dy_kisaltma_eki', 'grammar', "(?:[A-ZÇĞIİÖŞÜ]{2,}['’]n(?:d[ae]n?|[ae])|(?!(?:KB|MB|GB|TB|PB|KW|MW|GW|FBI|KFC|TV|[VPQH]R)['’])[BCÇDFGĞHJKLMNPRSŞTVYZ]{2,}['’](?:[ıouü]n?|n[ıouü]n?|d[aı]n?|t[aı]n?|y[aı]|l[aı]|a))", 'Kısaltmaya gelen ek okunuşa göre yazılır', 'Büyük harfli kısaltmalara getirilen ekler son harfin okunuşuna göre yazılır (örn. TDK’nin, PKK’yi, ABD’de, TBMM’ye; ‘ABD’nde’, ‘TDK’nın’ değil).', ('’nin / ’yi / ’de / ’ye',)),
    ('dy_sp_istanbul_buyuk_i', 'grammar', "Istanbul(?:['’][a-zçğıöşü]+)?", "'Istanbul' yerine büyük 'İ' ile 'İstanbul' yazımı", "Türkçede noktalı büyük 'İ' ile yazılan özel ad korunarak 'Istanbul' yerine 'İstanbul' yazılmalıdır.", ('İstanbul',)),
    ('dy_sp_expres', 'grammar', "(?:[Ee]xpres(?![sS])[a-zçğıöşü]*|express(?:['’][a-zçğıöşü]+|\\s+(?:tren|otobüs|kargo|servis|teslimat|gönderi|yol|hat)[a-zçğıöşü]*))", "Türkçe yazımı 'ekspres'tir", "Türkçe yazım kurallarına göre sözcüğün doğru yazımı 'expres' veya 'express' değil 'ekspres'tir.", ('ekspres',)),
    ('dy_sp_turab', 'grammar', 'turab[a-zçğıöşü]*', "Yazım hatası: 'türap / türab' yazılır", "'Toprak' anlamındaki sözcüğün doğru yazımı 'turab' değil, 'türap' (veya 'türab') biçimindedir.", ('türap', 'türab')),
    ('dy_sp_internet_buyuk_i', 'grammar', "Internet(?:'?(?:te|ten|e|i|in|le|imiz[a-zçğıöşü]*|iniz[a-zçğıöşü]*|leri[a-zçğıöşü]*)|\\s+(?:üzerinden|bağlantı[a-zçğıöşü]*|site[a-zçğıöşü]*|ortam[a-zçğıöşü]*|kullanıcı[a-zçğıöşü]*|hizmet[a-zçğıöşü]*|erişim[a-zçğıöşü]*|sayfa[a-zçğıöşü]*|adres[a-zçğıöşü]*|haberciliğ[a-zçğıöşü]*|bankacılığ[a-zçğıöşü]*))", "Türkçede 'Internet' değil 'İnternet' yazılmalıdır.", "Türkçe metinlerde büyük harfle başlatılan 'İnternet' sözcüğü noktasız 'I' ile ('Internet') değil, noktalı 'İ' ile yazılmalıdır.", ('İnternet',)),
    ('dy_typo_levend', 'grammar', 'levend(?:ler[a-zçğıöşü]*)?', 'Doğru yazım: levent', 'Sözcüğün günümüz Türkçesindeki doğru yazımı "levend" değil, "levent"tir (Ahmed/Mehmed özel adları tarihsel/kişisel yazımlarda geçerli olabildiğinden kapsam dışındadır).', ('levent', 'leventler')),
    ('dy_tdk_matrix', 'turkish_word', 'matrix(?:i|in|e|de|den|ler[a-zçğıöşü]*)?', "'matrix' → 'matris'", "Türkçede İngilizce 'matrix' biçimi yerine yerleşmiş 'matris' yazımı kullanılır.", ('matris',)),
    ('dy_tdk_buddy', 'turkish_word', "buddy(?:'[a-zçğıöşü]+|ler(?:i|imiz|iniz|in|e|de|den)?)?", 'Yabancı sözcük yerine Türkçe karşılık kullanın', "Türkçe metinlerde İngilizce 'buddy' sözcüğü yerine 'arkadaş', 'ahbap', 'kafadar' veya 'kafa dengi' gibi Türkçe karşılıklar kullanılmalıdır.", ('arkadaş', 'ahbap', 'kafadar', 'kafa dengi')),
    ('dy_cap_saygi_unvan', 'grammar', "(?!(?:Bir|İki|Üç|Dört|Beş|Altı|Yedi|Sekiz|Dokuz|On|Bu|Şu|O|Her|Hiçbir|Bazı|Kimi|Hangi|Sayın|Genç|Yaşlı|İyi|Kötü|Yeni|Eski|Büyük|Küçük|Koca|Deli|Beyefendi|Hanımefendi)\\b)[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]{2,}\\s+(?:bey(?:efendi)?|hanım(?:efendi)?|paşa|efendi)(?:['’]?(?:[ıiuü]n|[aeıioöuü]|d[ae]n?|t[ae]n?|n[ıiuü]n|y[ae]|l[ae]|l[ıiuü][kğ][a-zçğıöşü]*|s[ıiuü]z))?", 'Saygı ve unvan sözleri büyük harfle başlar', 'Kişi adlarından sonra gelen saygı ve unvan sözleri (Bey, Hanım, Paşa, Efendi) büyük harfle başlar (TDK / Dil Yâresi).', ('Bey', 'Hanım', 'Paşa')),
    ('dy_cap_tarih_ay', 'grammar', "\\b(?:[12]?\\d|3[01])\\s+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)(?=['’]?(?:t?[ae]n?|y?[aeıiuü]|n?[ıiuü]n|l[ae])?\\b)", 'Belirli tarihlerde ay adları büyük harfle başlar', 'TDK Yazım Kılavuzu’na göre belirli bir tarih bildiren ay ve gün adları büyük harfle başlar (örn. 19 Ocak).', ('Ocak', 'Mart', 'Kasım')),
)


DIL_YARESI_RULES = (
    ('dy_sp_moderin', 'grammar', 'moderin', "Yazım yanlışı: 'modern' yazılmalıdır.", "Sözcüğün doğru yazımı 'moderin' değil 'modern'dir.", ('modern',)),
    ('dy_sp_kupur', 'grammar', 'küpür(?:ü|ler)?', "Yazım yanlışı: 'kupür' yazılmalıdır.", "Sözcüğün doğru yazımı 'küpür' değil 'kupür'dür.", ('kupür', 'kupürü', 'kupürler')),
    ('dy_gr_bir_ulema', 'grammar', 'bir\\s+ulema(?!\\s+(?:heyet|meclis|kurul|sınıf|grup|grub|aile|toplul|toplantı|kesim|cemiyet)[a-zçğıöşü]*)', "'Ulema' çoğuldur; tekil kişi için 'bir âlim' kullanın.", "'Ulema' çoğul bir sözcük olduğu için tek bir kişiyi nitelerken 'bir ulema' şeklinde kullanılmaz; bunun yerine 'bir âlim' veya 'bir din bilgini' denmelidir.", ('bir âlim', 'bir din bilgini')),
    ('dy_st_gozalti_yasamak', 'style', 'gözaltı\\s+yaşa(?:mak|m[ae][a-zçğıöşü]*|dı[a-zçğıöşü]*|n[a-zçğıöşü]*|yor[a-zçğıöşü]*|r[a-zçğıöşü]*|yacak[a-zçğıöşü]*)', "'Gözaltı yaşamak' yerine 'gözaltına alınmak' kullanın.", "'Gözaltı yaşamak' yerine yerleşmiş ifade olan 'gözaltına alınmak' kullanılmalıdır.", ('gözaltına alınmak',)),
    ('dy_gr_gozaltilara_basla', 'grammar', 'gözaltılara\\s+başla[a-zçğıöşü]*', "'Gözaltına almalar başlamak' biçiminde kullanın.", "Terim 'gözaltına alma' olduğu için 'gözaltılara başlamak' yerine 'gözaltına almalar başlamak' biçimi kullanılmalıdır.", ('gözaltına almalara başlamak', 'gözaltına almalar başladı')),
    ('dy_st_hukum_kurmak', 'style', 'hüküm\\s+kur(?:mak|m[ae][a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|uyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ar[a-zçğıöşü]*|an|ul[a-zçğıöşü]*)', "'Hüküm kurmak' yerine 'hüküm vermek' kullanın.", "Türkçede 'hüküm kurmak' diye bir deyim yoktur; bağlama göre 'hüküm vermek' veya 'karar vermek' kullanılmalıdır.", ('hüküm vermek', 'karar vermek')),
    ('dy_st_muvekkillik_yetkisi', 'style', 'müvekkillik\\s+yetki(?:si(?:n[dei]?)?)?', "'Müvekkillik yetkisi' yerine 'vekillik yetkisi' kullanın.", "Bir kimseyi temsil etme veya avukatlığını üstlenme yetkisi 'müvekkillik yetkisi' değil 'vekillik yetkisi'dir.", ('vekillik yetkisi', 'vekâlet yetkisi')),
    ('dy_st_toplu_tasit_araclari', 'style', 'toplu\\s+taşıt\\s+ara(?:çlar[ıiaeu][a-zçğıöşü]*|cı[a-zçğıöşü]*)', "'Toplu taşıma araçları' veya 'nakil vasıtaları' kullanın.", "'Toplu taşıt araçları' hatalı bir anlatımdır; bunun yerine 'toplu taşıma araçları' veya 'nakil vasıtaları' kullanılmalıdır.", ('toplu taşıma araçları', 'nakil vasıtaları')),
    ('dy_st_anemi_gecirmek', 'style', 'anemi\\s+geçir[a-zçğıöşü]*', "'Anemi geçirmek' yerine 'anemi belirtisi göstermek' kullanın.", "Anemi (kansızlık) gelip geçici bir hastalık değil bir belirti olduğundan 'anemi geçirmek' yerine 'anemi belirtisi göstermek' veya 'kansızlığı olmak' denmelidir.", ('anemi belirtisi göstermek', 'kansızlığı olmak')),
    ('dy_sp_gunbegun_ozbeoz', 'grammar', 'gün\\s+be\\s*gün|öz\\s+be\\s*öz', "Bitişik yazılmalıdır: 'günbegün' / 'özbeöz'.", "Türkçede yerleşmiş olan 'günbegün' ve 'özbeöz' sözcükleri bitişik yazılır.", ('günbegün', 'özbeöz')),
    ('dy_st_kocaman_kalabalik', 'style', 'kocaman\\s+kocaman\\s+kalabalık(?:lar[a-zçğıöşü]*)?', "'Kocaman kocaman kalabalıklar' yerine 'büyük kalabalıklar' kullanın.", "'Kalabalık' sözcüğü 'kocaman kocaman' ikilemesiyle nitelenmez; bunun yerine 'büyük kalabalıklar' denmelidir.", ('büyük kalabalıklar',)),
    ('dy_haiz_yonelim', 'grammar', '(?:buna|şuna|ona|bunlara|şunlara|onlara|öneme|ehemmiyete|değere|kıymete|güce|kudrete|hakka|hakkına|ehliyete|vasfa|anlama|niteliğe|niteliğine|özelliğe|özelliğine|yeteneğe|yeteneğine|yetkiye|yetkisine|sıfata|karaktere|hükme|kuvvete|mahiyete|statüye|imkâna|imkana|tecrübeye|bilgiye|role|göreve|fiziğine|şeye|[a-zçğıöşüâîû]{3,}(?:[ıiuü]n|s[ıiuü]n|l[ae]r[ıi]n)[ae])\\s+haiz(?:dir|dır|di|ti|se|miş|liği|[a-zçğıöşü]*)?(?:\\s+(?:ol|bulun)[a-zçğıöşü]*)?', '‘haiz’ sıfatı -i hâliyle kullanılır', 'Arapça kökenli ‘haiz’ sıfatı ‘bir şeye sahip olan’ anlamında -i (belirtme) hâliyle kullanılır (örn. ‘önemi haiz’, ‘yeteneği haiz’). -e hâliyle ‘sahip’ kullanılır.', ('önemi haiz', 'sahip')),
    ('dy_gr_iptal_oldu', 'grammar', 'iptal\\s+ol(?:du[a-zçğıöşü]*|muş[a-zçğıöşü]*|uyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|sa[a-zçğıöşü]*|maz[a-zçğıöşü]*|ma[a-zçğıöşü]*|mak|an)', "'İptal oldu' yerine 'iptal edildi' veya 'iptal olundu' kullanın.", "Edilgen anlamda 'iptal oldu' yerine 'iptal edildi' veya 'iptal olundu' kullanılmalıdır.", ('iptal edilmek', 'iptal olunmak')),
    ('dy_disiplin_etmek', 'grammar', 'disiplin\\s+(?:et(?:mek|m[ae][a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|er[a-zçğıöşü]*|il[a-zçğıöşü]*|en|ip|erek|ebil[a-zçğıöşü]*|em[ae][a-zçğıöşü]*))', '‘disipline etmek’ / ‘disiplini sağlamak’', '‘Disiplin etmek’ değil, ‘disipline etmek’ veya ‘disiplini sağlamak’ kullanılır (Hakkı Devrim, Dil Yâresi).', ('disipline etmek', 'disiplini sağlamak')),
    ('dy_tdk_kiosk', 'turkish_word', 'kiosk(?:[uıa]|ta|tan|lar[a-zçğıöşü]*)?', "Yabancı sözcük yerine 'kutu' veya 'kabin' kullanın.", "Yabancı kökenli 'kiosk' sözcüğü yerine Türkçe 'kutu' veya 'kabin' kullanılması önerilir.", ('kutu', 'kabin')),
    ('dy_st_aksesuar_giymek', 'style', '(?:jartiyer|kravat|kemer|yüzük|bilezik|gerdanlık)\\s+giy(?:di[a-zçğıöşü]*|miş[a-zçğıöşü]*|iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|mek|me[a-zçğıöşü]*|en)', "Bu aksesuarlar için 'giymek' yerine 'takmak' kullanılır.", "Jartiyer, kravat, kemer, yüzük, bilezik ve gerdanlık gibi aksesuarlar için 'giymek' değil 'takmak' fiili kullanılır.", ()),
    ('dy_sp_kompleksiz', 'grammar', 'kompleksiz', "Yazım yanlışı: 'komplekssiz' yazılmalıdır.", "'Kompleks' sözcüğüne '-siz' eki getirildiğinde çift 's' korunarak 'komplekssiz' yazılmalıdır.", ('komplekssiz',)),
    ('dy_st_cirosal', 'style', 'cirosal', "'Cirosal' yerine 'ciroya ilişkin' veya 'ciroyla ilgili' kullanın.", "'Cirosal' yerine 'ciroya ilişkin' veya 'ciroyla ilgili' ifadelerinin kullanılması daha uygundur.", ('ciroya ilişkin', 'ciroyla ilgili')),
    ('dy_sp_sayilar_ayri_bin', 'grammar', '(?:(?:iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz)bin(?:ler(?:ce|i|e|de|den|in)?|inci|e|i|de|den|in)?|(?:iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz)\\s+bin\\s+\\d+)', 'Sayıların yazımında hata: ayrı ve tutarlı yazın', 'Birden fazla sözcükten oluşan sayılar ayrı yazılır ("üçbin" değil "üç bin") ve aynı sayı içinde yazıyla rakam karıştırılmaz ("üç bin 750" değil).', ('üç bin',)),
    ('dy_sp_kayip_etmek', 'grammar', 'kayıp\\s+e(?:t(?:mek|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|m[ae][a-zçğıöşü]*)|d(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|il[a-zçğıöşü]*|en|ip|erek|ebil[a-zçğıöşü]*|em[ae][a-zçğıöşü]*))', "Bitişik yazılmalıdır: 'kaybetmek'.", "'Kayıp' ve 'etmek' birleşirken ünlü düşmesi ve ünsüz yumuşaması gerçekleştiği için bitişik olarak 'kaybetmek' yazılır.", ('kaybetmek',)),
    ('dy_sp_muharras', 'grammar', 'muharras', "Yazım yanlışı: 'murahhas' yazılmalıdır.", "Doğru biçim 'muharras' değil 'murahhas'tır ('murahhas üye').", ('murahhas',)),
    ('dy_sp_intibama', 'grammar', 'intiba(?:m(?:[aı]|da|dan)?|s[ıi](?:n[aeı]|nda|ndan)?|mız(?:[aı]|da|dan)?|nız(?:[aı]|da|dan)?)', "'İntibaım / intibaıma / intibaı' veya 'izlenim' kullanın.", "'İntiba' sözcüğü iyelik eki aldığında kaynaştırma ünsüzü olmadan 'intibaım / intibaıma / intibaı' biçiminde yazılır; yerine 'izlenim' sözcüğü de kullanılabilir.", ('intibaıma', 'izlenimime')),
    ('dy_sp_anokranizm', 'grammar', 'anokranizm', "Yazım yanlışı: 'anakronizm' yazılmalıdır.", "Sözcüğün doğru yazımı 'anokranizm' değil 'anakronizm'dir.", ('anakronizm',)),
    ('dy_st_resmi_olmayan_kesin', 'style', 'resm[iî]\\s+olmayan\\s+kesin\\s+sonuç(?:lar[a-zçğıöşü]*)?', "Mantık çelişkisi: 'resmî geçici sonuçlar' veya 'kesin olmayan sonuçlar' kullanın.", "Henüz kesinleşmemiş resmî veriler için 'resmî olmayan kesin sonuçlar' değil 'resmî geçici sonuçlar' veya 'kesin olmayan sonuçlar' denmelidir.", ('resmî geçici sonuçlar', 'kesin olmayan sonuçlar')),
    ('dy_st_yuzu_felc_oldu', 'style', 'yüz(?:ü|üm|ün|ümüz|ünüz|leri)\\s+felç\\s+ol(?:du[a-zçğıöşü]*|muş[a-zçğıöşü]*|uyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|mak|ma[a-zçğıöşü]*)', "'Yüz felci oldu/geçirdi' biçiminde kullanın.", "Yerleşmiş tıp terimi 'yüz felci' olduğu için 'yüzü felç oldu' yerine 'yüz felci oldu' veya 'yüz felci geçirdi' denmelidir.", ('yüz felci oldu', 'yüz felci geçirdi')),
    ('dy_st_devletin_mali_deniz', 'style', 'devlet(?:in)?\\s+malı\\s+domuz(?:\\s*,?\\s*yemeyen\\s+keriz)?', "Atasözünün doğru biçimi: 'Devletin malı deniz, yemeyen domuz'.", "Atasözünün doğru biçimi 'Devletin malı deniz, yemeyen domuz'dur.", ('Devletin malı deniz, yemeyen domuz',)),
    ('dy_nb_benzesmesi', 'grammar', '(?:oğmak|anbar|anber|canbaz|kanbur|perşenbe|zanbak|pantalon|bimbaşı|istambul)[a-zçğıöşüâîû]*', 'Ünsüz benzeşmesi / yazım hatası', 'Türkçede n-b çatışması nedeniyle ‘ambar, amber, cambaz, kambur, perşembe, zambak, binbaşı, İstanbul’ biçiminde yazılır; ayrıca ‘ovmak’ ve ‘pantolon’ doğrularıdır.', ('ambar', 'cambaz', 'pantolon', 'perşembe')),
    ('dy_sp_nevi_sahsina_munhasir', 'grammar', 'nev[-–—]i(?:\\s+şahsına\\s+münhasır)?|bu\\s+nevinin', "Yazım yanlışı: 'nev'i şahsına münhasır' veya 'bu nev'in' yazılmalıdır.", "Farsça tamlama gibi 'nev-i' veya 'bu nevinin' biçiminde değil, kesme işaretiyle 'nev'i şahsına münhasır' / 'bu nev'in' yazılmalıdır.", ("nev'i şahsına münhasır", "nev'i", "bu nev'in")),
    ('dy_gr_nizamnamat', 'grammar', 'nizamnamat', "'Nizamnamat' yerine 'nizamat' veya 'nizamnameler' kullanın.", "'Nizamname' sözcüğüne Arapça çoğul eki getirilerek 'nizamnamat' denmez; doğrusu 'nizamat' veya 'nizamnameler'dir.", ('nizamat', 'nizamnameler')),
    ('dy_sukutuhayal', 'grammar', 'sük[uû]t(?:[-–]?[uü]\\s*|\\s*)hayal[a-zçğıöşü]*', '‘sukutuhayal’ / ‘hayal kırıklığı’', 'TDK’ye göre birleşik ad ‘sukutuhayal’ (ilk hecede kısa u ile ve bitişik) biçiminde yazılır.', ('sukutuhayal', 'hayal kırıklığı')),
    ('dy_st_yav_di_mi', 'style', '(?:yav|yaa+|di\\s+mi)', 'Teklif: Konuşma dili bozulması yerine "yahu" / "değil mi" kullanın.', 'Yazı dilinde "yav" ve "yaa" yerine "yahu", "di mi" yerine "değil mi" kullanılmalıdır.', ('yahu', 'değil mi')),
    ('dy_gr_belgisiz_cogul', 'grammar', 'birçok\\s+(?!dolar\\b|kiler\\b|yular\\b)[a-zçğıöşü]{2,}(?:lar|ler)(?:[ıiuüae]|n[ıiuüae]|d[ae]n?)?|(?:çok|pek\\s+çok)\\s+(?:şey|kere|defa|kez|kişi|insan|kız|erkek|çocuk|kadın|adam|ülke|şehir|sorun|neden|sebep|örnek|yıl|gün|olay)(?:lar|ler)(?:[ıiuüae]|n[ıiuüae]|d[ae]n?)?', "Çokluk sıfatından sonra '-lar/-ler' çoğul eki kullanmayın.", "'Çok', 'birçok', 'pek çok' gibi çokluk bildiren belgisiz sıfatlardan sonra gelen isimlere ayrıca '-lar/-ler' çoğul eki getirilmez.", ()),
    ('dy_st_muessesesel', 'style', 'müessesesel', "'Müessesesel' yerine 'kurumsal' kullanın.", "Ses uyumsuzluğuna yol açan 'müessesesel' türetmesi yerine 'kurumsal' sözcüğü kullanılmalıdır.", ('kurumsal',)),
    ('dy_sp_isteri', 'grammar', 'isteri(?:k)?', "Doğru yazım: 'histeri' / 'histerik'.", "Kökeni 'histeri' olan sözcük 'isteri / isterik' değil 'histeri / histerik' biçiminde yazılmalıdır.", ('histeri', 'histerik')),
    ('dy_st_leziz_gece', 'style', '(?:nefis\\s+ve\\s+)?leziz\\s+(?:bir\\s+)?(?:gece|konser|film|oyun|maç|gezi|seyahat|manzara)(?!\\s+(?:yemeğ|menü|sofra|ikram|atıştırma)[a-zçğıöşü]*)', "'Leziz' yalnızca yiyecekler için kullanılır.", "'Leziz' yiyecekler için kullanılan bir sıfattır; gece, konser veya film gibi yiyecek dışı kavramlar için 'nefis' veya 'harika' kullanılmalıdır.", ('nefis', 'harika')),
    ('dy_st_uhde_ukde', 'style', 'iç(?:im|in|i|imiz|iniz|lerin?)de(?:ki)?\\s+(?:[a-zçğıöşü]+\\s+){0,2}uhde|uhde\\s+kal(?:dı[a-zçğıöşü]*|mış[a-zçğıöşü]*|acak|an|masın)', "İçe dert olan şey için 'uhde' değil 'ukde' kullanın.", "İnsanın içine dert olan durumlar için 'sorumluluk' anlamındaki 'uhde' değil 'ukde' sözcüğü kullanılmalıdır.", ('ukde',)),
    ('dy_st_titeber', 'style', 'titeber', "Doğru deyim: 'tiği teber şahı merdan'.", "Deyimin doğrusu 'titeber' değil 'tiği teber şahı merdan'dır.", ('tiği teber şahı merdan',)),
    ('dy_gectigimiz_yil', 'style', 'geçtiğimiz\\s+(?:gün(?:ler(?:de)?)?|hafta|ay|yıl|sene|yaz|kış|bahar|sonbahar|ilkbahar|dönem|sezon|asır|yüzyıl|pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar)', 'Daha sade kullanım: ‘geçen …’', 'Zaman bildirmede ‘geçtiğimiz yıl/hafta’ yerine ‘geçen yıl/hafta’ daha duru ve yerleşik bir kullanımdır (Dil Yâresi).', ('geçen',)),
    ('dy_gr_gerek_gerekse', 'grammar', "gerek\\s+(?!(?:duy|gör|kal|yok|var|ol|et|mi|mı|değil)\\b)(?:[a-zçğıöşüâîû'’-]+,?\\s+){1,6}gerekse", "'gerek... gerekse' yerine 'gerek... gerek' kullanın", "Eşitlik ve birliktelik kuran 'gerek... gerek...' tekrarlı bağlacında ikinci ögeye 'ise' (-se) getirilerek 'gerek... gerekse' yazılması anlatım bozukluğuna yol açar; 'gerek... gerek...' kullanın.", ('gerek... gerek',)),
    ('dy_sp_ayriyeten', 'grammar', 'ayr[ıi]yett?en', "'ayrıyeten/ayrıyetten' yerine 'ayrıca' kullanın", "Türkçede 'ayrıyeten' veya 'ayrıyetten' biçiminde bir sözcük yoktur; doğrusu 'ayrıca'dır.", ('ayrıca',)),
    ('dy_tdk_errekte', 'turkish_word', 'errekte', "'errekte' yerine 'ereksiyon' kullanın", "Çift 'r' ile 'errekte' biçiminde bir sözcük yoktur; durum için 'ereksiyon' veya uygun Türkçe karşılıkları kullanın.", ('ereksiyon',)),
    ('dy_ww_mahsur_mahzur', 'grammar', '(?:(?:bir|hiçbir)\\s+mahsur(?:u|\\s+(?:yok|var|ol[a-zçğıöşüâîû]*|gör[a-zçğıöşüâîû]*|bul[a-zçğıöşüâîû]*))|mahsuru\\s+(?:yok|var|ol[a-zçğıöşüâîû]*|ne\\b|nedir)|mahsur\\s+(?:yok(?:tur)?|gör(?:üyor|müyor|dü|medi|mek)[a-zçğıöşüâîû]*)|[a-zçğıöşüâîû]+m[ae]kt[ae]\\s+mahsur|mahzur\\s+kal(?:dım|dın|dık|dınız)|(?:evde|yolda|karda|asansörde|dağda|araçta|binada|odada|köyde|adada|gemide|trende|otobüste|içeride|mahallede|bölgede)\\s+mahzur\\s+kal[a-zçğıöşüâîû]*)', "Sözcük karışıklığı: 'mahzur' (sakınca) / 'mahsur' (kalmak)", "'Mahzur' (sakınca, engel) ve 'mahsur' (sıkışıp kalmış, kuşatılmış) sözcükleri karıştırılmamalıdır.", ('mahzur', 'mahsur')),
    ('dy_gr_keellem_yekun', 'grammar', 'keellem\\s*yek[uû]n', "'keellem yekûn' yerine 'keenlemyekûn' veya 'batıl' yazın", "'Sanki hiç olmamış, yok ve geçersiz' anlamındaki hukuk teriminin doğru yazımı 'keellem yekûn' değil, bitişik ve 'n' ile 'keenlemyekûn'dür (yerine 'batıl' da kullanılabilir).", ('keenlemyekûn', 'batıl')),
    ('dy_gr_allameisema', 'grammar', 'all[aâ]me(?:-?i\\s*|i)sema[a-zçğıöşü]*', "'allameisema' yerine 'alaimisema' veya 'gökkuşağı' yazın", "'Gökkuşağı' anlamındaki sözcüğün doğru biçimi 'allameisema' değil 'alaimisema'dır (ya da Türkçe 'gökkuşağı').", ('alaimisema', 'gökkuşağı')),
    ('dy_st_yorgani_basindan_asagi', 'style', 'yorgan[ıi](?:n[ıi])?\\s+başından\\s+aşağı(?:ya)?\\s+çek[a-zçğıöşü]*', "'yorganı başına çekmek' deyimini kullanın", "Deyimin yerleşik biçimi 'yorganı başından aşağıya çekmek' değil, 'yorganı başına çekmek'tir.", ('yorganı başına çekmek',)),
    ('dy_gr_dumur_olmak', 'grammar', 'dumur\\s+(?:olmak|olma[a-zçğıöşü]*|oldu[a-zçğıöşü]*|oluyor[a-zçğıöşü]*|olacak[a-zçğıöşü]*|olacağ[a-zçğıöşü]*|olmuş[a-zçğıöşü]*|olsa[a-zçğıöşü]*|olsun[a-zçğıöşü]*|olan|olup|olunca|olur[a-zçğıöşü]*|olmaz[a-zçğıöşü]*|olam[aı][a-zçğıöşü]*)', "'dumur olmak' yerine 'dumura uğramak' kullanın", "'Dumur' isim görevli bir sözcüktür ve 'olmak' yardımcı fiiliyle değil 'dumura uğramak' deyimiyle kullanılır.", ('dumura uğramak',)),
    ('dy_tdk_moronik', 'turkish_word', 'moronik', "'moronik' yerine Türkçe karşılık kullanın", "İngilizce 'moronic' sözcüğünden aktarılan 'moronik' yerine 'aptalca, alıkça, saçma' gibi Türkçe karşılıkları kullanın.", ('aptalca', 'alıkça', 'saçma')),
    ('dy_gr_her_cogul_erbab', 'grammar', 'her\\s+(?:kalem\\s+erbab[ıi]|etibba|ulema)(?:n[ıi]n|y[ıi]|ya|da|dan)?', "Çoğul anlamlı isimle 'her' kullanmayın", "'Kalem erbabı', 'etibba' ve 'ulema' sözcükleri zaten çoğul anlamlı olduğu için başlarına 'her' belgisiz sıfatı getirilmez ('kalem erbabının her biri', 'her yazar/tabip/bilgin').", ('kalem erbabının her biri', 'her yazar')),
    ('dy_tdk_mail_ekli', 'turkish_word', '(?:e-?)?mail(?:im(?:i|e|de|den)|in(?:i|e|de|den)|imiz[a-zçğıöşü]*|iniz[a-zçğıöşü]*|ler[a-zçğıöşü]*)', "'mail...' yerine 'e-posta' kullanın", "İngilizce 'mail/e-mail' sözcüğüne kesmesiz Türkçe ek getirmek ('mailinden', 'mailler') yerine yerleşik Türkçe karşılığı 'e-posta'yı ('e-postasından', 'e-postalar') kullanın.", ('e-posta',)),
    ('dy_gr_harfiyat', 'grammar', 'harfiyat[a-zçğıöşü]*', "'harfiyat' yerine 'hafriyat' yazın", "Arapça 'hafr' (kazma) kökünden gelen sözcüğün doğru yazımı 'harfiyat' değil 'hafriyat'tır.", ('hafriyat',)),
    ('dy_tdk_fonksiyon_etmek', 'turkish_word', 'fonksiyon\\s+(?:et(?:mek|m[aei][a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*)?|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|eceğ[a-zçğıöşü]*|er[a-zçğıöşü]*|en|ip|ince|il[a-zçğıöşü]*|em[ae][a-zçğıöşü]*))', "'fonksiyon etmek' yerine 'işlev görmek / yerine getirmek' kullanın", "Fransızca kökenli 'fonksiyon' sözcüğü 'etmek' yardımcı fiiliyle birleştirilerek 'fonksiyon etmek' biçiminde kullanılmaz; 'işlev görmek', 'işlevini yerine getirmek' veya 'çalışmak' kullanın.", ('işlevini yerine getirmek', 'işlev görmek')),
    ('dy_gr_ademi_merkezi', 'grammar', 'adem-?i\\s*merkez[iî](?!yet)', "'adem-i merkezî' yerine 'ademimerkeziyetçi' kullanın", "Yönetim sistemi anlamında 'adem-i merkezî' biçimi yanlıştır; doğrusu bitişik yazılan 'ademimerkeziyetçi' (veya 'yerinden yönetimci' / 'mahallî') olmalıdır.", ('ademimerkeziyetçi', 'mahallî')),
    ('dy_st_bilim_adami', 'style', '(?:bilim\\s+adam|işadam)(?:[ıi](?:n[ıi]n|n[ıi]|na|nda|ndan|yla)?|lar[ıi][a-zçğıöşü]*)', "'bilim insanı / iş insanı' kullanmayı tercih edin", "Cinsiyet eşitliği açısından meslek adlarında 'bilim adamı' ve 'işadamı' yerine 'bilim insanı' ve 'iş insanı' ifadelerini tercih edin.", ('bilim insanı', 'iş insanı')),
    ('dy_pl_acemi_falso', 'pleonasm', 'acemi\\s+(?:bir\\s+)?falso[a-zçğıöşü]*', "'acemi falso' gereksiz yineleme; 'falso' kullanın", "'Falso' sözcüğü zaten acemilik ve hata anlamı içerdiği için 'acemi (bir) falso' anlatımı gereksiz yineleme oluşturur; yalnızca 'falso' veya 'acemice bir hata' deyin.", ('falso', 'acemice bir hata')),
    ('dy_gr_hasa_unlem', 'grammar', 'haşa(?=\\s*[!,]|\\s+(?:sümme|huzur(?:dan|unuzdan)?|öyle|ben|biz|asla))', "Ünlem anlamında 'haşa' yerine 'hâşâ' yazın", "'Asla, katiyen, sakın' anlamındaki ünlem düzeltme işaretleriyle 'hâşâ' biçiminde yazılır ('haşa' at eyerinin altındaki örtü demektir).", ('hâşâ',)),
    ('dy_st_dobra_durmak', 'style', 'dobra\\s+dur(?:mak|ma[a-zçğıöşü]*|du[a-zçğıöşü]*|uyor[a-zçğıöşü]*|ur[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|muş[a-zçğıöşü]*|sun[a-zçğıöşü]*|sa[a-zçğıöşü]*|an|up|unca)', "'dobra durmak' yerine 'dobra dobra konuşmak/söylemek' kullanın", "'Dobra durmak' biçiminde bir deyim yoktur; açıkça konuşmak anlamında 'dobra dobra konuşmak' veya 'dobra dobra söylemek' deyimini kullanın.", ('dobra dobra konuşmak', 'dobra dobra söylemek')),
    ('dy_st_sutun_istigal', 'style', '(?:sütun(?:u|unu|ları|larını)|sayfa(?:yı|sını|ları|larını)|koltuğ(?:u|unu)|makam(?:ı|ını)|mevki(?:yi|sini)|vakt(?:ini|inizi)|zaman(?:ını|ınızı))\\s+(?:abesle\\s+)?iştigal\\s+(?:et|ed)[a-zçğıöşü]*', "'iştigal etmek' yerine 'işgal etmek / meşgul etmek' kullanın", "'İştigal etmek' meşgul olmak demektir ve belirtme durumlu nesne almaz; bir yeri veya sütunları doldurmak/tutmak anlamında 'işgal etmek' (ya da vakit için 'meşgul etmek') kullanın.", ('işgal etmek', 'meşgul etmek')),
    ('dy_st_karnini_catlatmak', 'style', 'karn[ıi](?:m[ıi]|n[ıi]|n[ıi]z[ıi]|m[ıi]z[ıi]|lar[ıi]n[ıi])?\\s+çatlat[a-zçğıöşü]*', "'karnını çatlatmak' yerleşik bir deyim değildir", "Türkçede 'karnını çatlatmak' diye bir deyim yoktur; anlamınıza göre 'çatlasanız da' veya 'kendinizi paralasanız da' gibi yerleşik ifadeler kullanın.", ('çatlasanız da',)),
    ('dy_gr_insani_hissettir', 'grammar', '(?:beni|seni|bizi|sizi|insan[ıi]|kişiyi|kendimi|kendini|kendimizi|kendinizi)\\s+(?:yalnız|kötü|iyi|mutlu|mutsuz|değersiz|çaresiz|güçsüz|suçlu|yetersiz|huzursuz)\\s+hissettir[a-zçğıöşü]*', "'-i ... hissettirmek' yerine '-e ... hissi vermek' kullanın", "'Hissettirmek' fiili yönelme durumu (-e) ve nesne ister; 'insanı yalnız hissettirmek' gibi yabancı dil öykünmesi yerine 'insana yalnızlığını hissettirmek' veya 'insana yalnızlık hissi vermek' kullanın.", ('insana yalnızlığını hissettirmek', 'yalnızlık hissi vermek')),
    ('dy_gr_hastahane', 'grammar', '(?:hastahane|eczahane|pastahane|postahane)[a-zçğıöşü]*', "'hastane, eczane, pastane, postane' yazımını kullanın", "TDK Yazım Kılavuzu'na göre 'hastane, eczane, pastane, postane' sözcükleri 'ha' hecesi düşürülerek yazılır; 'hastahane, eczahane, pastahane, postahane' yazımı yanlıştır.", ('hastane', 'eczane', 'pastane', 'postane')),
    ('dy_st_borc_otelemek', 'style', '(?:bor[cç][a-zçğıöşü]*|ödeme[a-zçğıöşü]*|taksit[a-zçğıöşü]*|vergi[a-zçğıöşü]*|kredi[a-zçğıöşü]*|toplant[ıi][a-zçğıöşü]*|seçim[a-zçğıöşü]*|karar[a-zçğıöşü]*|tarih[a-zçğıöşü]*|açılış[a-zçğıöşü]*|duruşma[a-zçğıöşü]*|sınav[a-zçğıöşü]*)\\s+ötele(?:n|y|me|di|r|ecek|eceğ|iyor|miş)[a-zçğıöşü]*', "'ötelemek' yerine 'ertelemek' kullanın", "'Ötelemek' matematik, fizik ve yerbilim terimidir; borç, ödeme, toplantı veya tarih gibi konularda 'ertelemek' (tehir/tecil etmek) anlamında kullanılmamalıdır.", ('ertelemek', 'tehir etmek')),
    ('dy_gr_tabiri_caizse', 'grammar', 'tabir-?[ii]\\s+ca[iîi]zse', "Doğru biçim 'tabir caizse'dir.", "'İfade yerindeyse' anlamındaki kalıplaşmış sözün doğru biçimi 'tabiri caizse' veya 'tabir-i caizse' değil, 'tabir caizse'dir.", ('tabir caizse',)),
    ('dy_gr_tevellutu', 'grammar', 'tevellüt(?:ü(?:n[a-zçğıöşü]*|m[a-zçğıöşü]*)?|e)', "'tevellüt' ünlüyle ek alınca 'd'ye yumuşar ('tevellüdü')", "'Tevellüt' sözcüğü ünlüyle başlayan ek aldığında ünsüz yumuşamasına uğrar; 'tevellütü' yerine 'tevellüdü' biçiminde yazılmalıdır.", ('tevellüdü', 'tevellüde')),
    ('dy_gr_dahi_cekimli', 'grammar', 'dahi(?:ler[a-zçğıöşü]*|si(?:n[a-zçğıöşü]*)?|yi|nin|dir|ydi|ymiş|yse|yim|sin|yiz)', "'üstün zekâlı' anlamında 'dâhi' (şapkalı â ile) yazın", "'Deha sahibi, üstün zekâlı' anlamındaki isim çekim veya çoğul eki aldığında 'dâhi' biçiminde düzeltme işaretiyle yazılır ('dâhiler, dâhinin, dâhisidir, dâhiydi'). Bağlaç olan 'dahi' ek almaz.", ('dâhi',)),
    ('dy_st_elektrikle_carpil', 'style', '(?:şehir\\s+)?elektri(?:kle|ği\\s+ile|ğiyle)\\s+çarpıl[a-zçğıöşü]*', "'elektrik çarpmak' deyimini kullanın", "Yerleşik deyim 'elektrikle çarpılmış olmak' değil, 'elektrik çarpmak' (veya 'cereyan çarpmak') biçimindedir.", ('elektrik çarpmak',)),
    ('dy_gr_berheva', 'grammar', 'berheva', "'berheva' yerine 'berhava' yazın", "'Havaya uçurmak, boşa harcamak' anlamındaki deyimde sözcüğün doğru yazımı 'berheva' değil 'berhava'dır.", ('berhava',)),
    ('dy_gr_keskul_i_fukara', 'grammar', '(?:keşk[uü]l(?:-?i\\s+|\\s*ü\\s+)fukara[a-zçğıöşü]*|keşkul[uü]fukara[a-zçğıöşü]*)', "'keşkülüfukara' bitişik yazılır", "Dilenci çanağı anlamındaki birleşik sözcüğün doğru yazımı 'keşkul-i fukara' değil, bitişik olarak 'keşkülüfukara'dır.", ('keşkülüfukara',)),
    ('dy_st_yil_cogul_larsiz', 'style', "(?:1[89][0-9][1-9]|20[0-2][1-9])['’]l[ae]r(?:i|e|de|den|in)?", "Tekil yıla '-ler/-lar' çoğul eki getirmeyin", "On yıl belirtmek için sonu '0' ile biten yıllara çoğul eki getirilebilir ('1980'lerde'); tek bir yılı gösteren sayıya çoğul eki getirilmez ('1985'te' veya '1980'lerde').", ("on yıl için ...0'larda/lerde, tek yıl için ...'da/de/ta/te kullanın",)),
    ('dy_gr_sahibiler', 'grammar', 'sahibiler(?:di|miş|se)?', "'sahibiler' yerine 'sahibidirler' yazın", "Ekeylem geniş zaman 3. çoğul kişi eki '-dirler' olduğundan 'bilgi sahibiler' gibi kullanımlar yanlıştır; 'sahibidirler' (veya 'sahipleridir') yazılmalıdır.", ('sahibidirler', 'sahipleridir')),
    ('dy_st_kabussal', 'style', 'k[aâ]bussal[a-zçğıöşü]*', "'kâbussal' yerine 'kâbus gibi / kâbusla ilgili' kullanın", "Yapay sıfat türetimi olan 'kâbussal' yerine 'kâbus gibi' veya 'kâbusla ilgili' ifadelerini kullanın.", ('kâbus gibi', 'kâbusla ilgili')),
    ('dy_ww_tek_kelime_ibare', 'style', '["\'“‘«][a-zçğıöşüâîû0-9]+["\'”’»]\\s+ibare(?:si(?:n(?:de[n]?|i[n]?|e)|yle)?|leri(?:n(?:de[n]?|i[n]?|e)|yle)?)?', 'Tek kelime veya sayı için "ibare" yerine "kelime" veya "sözcük" kullanın.', "'İbare' birden fazla kelimeden oluşan söz öbeğidir; tek bir kelime veya sayı için 'ibare' yerine 'kelime' ya da 'sözcük' kullanılmalıdır.", ('kelimesi', 'sözcüğü')),
    ('dy_gr_monteli', 'grammar', 'monteli(?:dir|ydi|ymiş|yse|ler[a-zçğıöşü]*)?', '"monteli" yerine "monte edilen" veya "monte edilmiş" kullanın.', "'Monteli' sözlüklerde yer almayan uydurma bir biçimdir; bunun yerine 'monte edilen' veya 'monte edilmiş' kullanılmalıdır.", ('monte edilen', 'monte edilmiş')),
    ('dy_ww_rehin_durumuna_dusmek', 'grammar', 'rehin\\s+durumuna\\s+düş[a-zçğıöşü]*', 'Kişiler için "rehin durumuna düşmek" yerine "rehine durumuna düşmek" veya "esir düşmek" kullanın.', "'Rehin' eşya/borç güvencesi, 'rehine' ise baskı aracı olarak alıkonulan kişi için kullanılır; insanlar için 'rehin durumuna düşmek' yerine 'rehine durumuna düşmek' veya 'esir düşmek' denmelidir.", ('rehine durumuna düşmek', 'esir düşmek')),
    ('dy_tdk_normalize_olmak', 'turkish_word', 'normalize\\s+ol(?:mak|ma[sykldn]?[a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|uyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|sa[a-zçğıöşü]*|up|unca|alı|an|malı[a-zçğıöşü]*|abil[a-zçğıöşü]*|ama[a-zçğıöşü]*)?', '"normalize olmak" yerine "normale dönmek" veya "normalleşmek" kullanın.', "Yabancı kökenli 'normalize' sözcüğüne 'olmak' getirilerek yapılan 'normalize olmak' kullanımı yerine 'normale dönmek', 'olağanlaşmak' veya 'normalleşmek' kullanılmalıdır.", ('normale dönmek', 'normalleşmek', 'olağanlaşmak')),
    ('dy_sp_kuafor_atolye_sofor', 'grammar', '(?:kuvaför|atelye|şöför)[a-zçğıöşü]*', "Yazım hatası: 'kuaför / atölye / şoför' yazılır", "Doğru yazımları 'kuaför', 'atölye' ve 'şoför'dür.", ('kuaför', 'atölye', 'şoför')),
    ('dy_sp_masaellah', 'grammar', 'maşa(?:\\s+llah|ellah)', '"Maşallah" kelimesini doğru yazın.', "'Maşallah' kelimesi 'MAŞAELLAH' biçiminde veya 'MAŞA LLAH' şeklinde bölünerek yazılmaz; doğrusu 'Maşallah'tır.", ('Maşallah',)),
    ('dy_sp_mercii', 'grammar', 'mercii[a-zçğıöşü]*', '"merci" kelimesini tek "i" ile yazın (merciler, mercisi).', "'Merci' kelimesi tek 'i' ile yazılır ve Türkçe ekleri buna göre alır ('merciler', 'mercilerimiz', 'mercisi', 'merciye'); çift 'i' ile 'merciilerimiz' veya 'mercii' biçiminde yazılması yanlıştır.", ('merciler', 'mercilerimiz', 'merci')),
    ('dy_pl_bir_o_kadar_sayisiz', 'pleonasm', 'bir\\s+o\\s+kadar\\s+sayısız', '"bir o kadar sayısız" anlatım bozukluğudur; yalnızca "sayısız" kullanın.', "'Sayısız' sözcüğü sayılamayacak çokluk bildirdiğinden 'bir o kadar sayısız' biçiminde ölçüyle nitelenmesi anlatım bozukluğudur. (Ayrıca cins isim olan 'vukuat'a kesme işareti getirilmez.)", ('sayısız',)),
    ('dy_typo_rekabet_netameli_alemi', 'grammar', '(?:rekâbet[a-zçğıöşü]*|netâmeli[a-zçğıöşü]*|(?:hiç|bunun|onun|[a-zçğıöşü]+m[ae]n[ıi]n)\\s+alemi\\s+yok)', '"rekabet" ve "netameli" şapkasız, "âlemi yok" ise şapkalı yazılır.', "'Rekabet' ve 'netameli' sözcüklerinde düzeltme imi (şapka) kullanılmaz; buna karşılık 'âlemi yok' deyiminde uzun okunuşu ve anlam ayrımını belirtmek için 'âlem' düzeltme imiyle yazılır.", ('rekabet', 'netameli', 'âlemi yok')),
    ('dy_sp_venezuella', 'grammar', 'venezüella[a-zçğıöşü]*', '"Venezüella" yerine "Venezuela" yazılmalıdır.', "Ülkenin doğru adı ve yazımı 'Venezüella' değil 'Venezuela'dır.", ('Venezuela',)),
    ('dy_typo_kabus', 'grammar', 'kabûs[a-zçğıöşü]*', '"kabûs" yerine "kâbus" yazılmalıdır.', "Düzeltme imi k ve g harflerinden sonra gelen a ve u'yu inceltmek için kullanılır; 'kâbus' sözcüğünde işaret u'nun değil a'nın üzerinde olmalıdır.", ('kâbus',)),
    ('dy_idiom_haremlik_selamlik', 'grammar', 'harem[\\s-]+selaml[ıi]k', 'Deyimin doğrusu: haremlik selamlık', 'Kadın ve erkeklerin ayrı oturmasını ifade eden deyimin doğru biçimi "harem selamlık" değil "haremlik selamlık"tır.', ('haremlik selamlık',)),
    ('dy_col_rehin_almak', 'style', 'rehin\\s+al(?:m[ae][a-zçğıöşü]*|d[ıi][a-zçğıöşü]*|ın[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ır[a-zçğıöşü]*|an|ıp|arak|abil[a-zçğıöşü]*)', "'rehin almak' yerine 'rehine almak' veya 'rehin olarak almak' kullanın.", "Güvence olarak alıkonulan kişi için 'rehin almak' yerine 'rehine almak' kullanılır; mal veya para güvencesi içinse 'rehin etmek / rehin bırakmak / rehin olarak almak' ifadeleri tercih edilir.", ('rehine almak', 'rehin olarak almak')),
    ('dy_ww_kadin_aktor', 'style', '(?:kadın|bayan)\\s+aktör(?:ler[a-zçğıöşü]*)?', '"kadın aktör" yerine "kadın oyuncu" veya "aktris" kullanın.', "'Aktör' erkek tiyatro/sinema oyuncusu demek olduğundan kadın oyuncular için 'kadın aktör' yerine 'aktris' veya 'kadın oyuncu' kullanılmalıdır.", ('kadın oyuncu', 'aktris')),
    ('dy_cift_y_iyye_muassir', 'grammar', '(?:tak[ıi]yye|umumiyye|harbiyye|mülkiyye|tıbbiyye|adliyye|akliyye|askeriyye|dahiliyye|hariciyye|maliyye|sıhhıyye|siyasiyye|muassır)[a-zçğıöşüâîû]*', 'Tek ünsüzle yazılır (‘takiye’, ‘muasır’)', 'Günümüz Türkçesinde bu sözcükler tek ‘y’ ve tek ‘s’ ile ‘takiye, umumiye, Harbiye, muasır’ biçiminde yazılır (TDK / Dil Yâresi).', ('takiye', 'muasır', 'umumiye')),
    ('dy_tw_cafe_kafe', 'turkish_word', "cafe(?:'[a-zçğıöşüâîû]+|(?:d[ae]n?|y[ae]|l[ae]r[a-zçğıöşüâîû]*|n[ıi]n|si|m[ıi]z?))", 'Yabancı yazım yerine "kafe" kullanılmalıdır.', 'Türkçeye "kafe" olarak yerleşmiş sözcük, Türkçe eklerle "cafede", "Cafe\'si" gibi yabancı yazımla sürdürülmemelidir.', ('kafe', 'kafede', 'kafesi')),
    ('dy_gr_kerli_ferli', 'grammar', 'kerli\\s*ferli', '"kerli ferli" yerine "kelli felli" kullanın.', "'Kerli ferli' ses benzeşmesinden doğan yanlış bir kullanımdır; deyimin/sıfatın doğru biçimi 'kelli felli' (veya 'kellifelli') şeklindedir.", ('kelli felli', 'kellifelli')),
    ('dy_eski_yeni_tamlama', 'grammar', '(?:devlet|adalet|sağlık|maliye|içişleri|dışişleri|mill[iî]\\s+eğitim|mill[iî]\\s+savunma|kültür|turizm|tarım|orman|çevre|ulaştırma|bayındırlık|enerji|sanayi|ticaret|çalışma|ekonomi|hazine|gümrük|belediye|genelkurmay|meclis|tbmm|anayasa\\s+mahkemesi|yargıtay|danıştay|sayıştay|merkez\\s+bankası|emniyet|il|ilçe|istanbul|ankara|izmir|kastamonu|cumhuriyet|okul|üniversite|fakülte|hastane|banka|dernek|sendika|kulüp|parti|yol|iş|takım|çocukluk|askerlik)\\s+(?:eski|yeni)\\s+(?:genel\\s+)?(?:bakan|vali|başkan|müdür|rektör|dekan|(?:baş)?savcı|komutan|yardımcı|arkadaş)[a-zçğıöşüâîû]*', 'Belirtisiz ad tamlaması arasına sıfat girmez', 'Belirtisiz ad tamlamaları bölünmez; sıfat tamlamanın başına gelir (örn. ‘Adalet eski Bakanı’ değil ‘eski Adalet Bakanı’, ‘eski Belediye Başkanı’).', ('eski … Bakanı', 'eski … Başkanı', 'eski … Valisi')),
    ('dy_saat_bucuk_gibi', 'style', '(?:saat\\s+(?:on\\s*iki|12)\\s+buçu[kğ][a-zçğıöşü]*|saat\\s+(?:[0-2]?\\d(?:[.:][0-5]\\d)?|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on(?:\\s+(?:bir|iki))?|yirmi(?:\\s+(?:bir|iki|üç))?)(?:\\s+buçuk)?\\s+gibi)', 'Saat kullanımında daha doğal ifade', '‘Saat 12 buçuk’ yerine ‘saat yarım / on iki otuz’, ‘saat 5 gibi’ yerine ise ‘saat beş sularında / beş dolaylarında / beşe doğru’ kullanımı önerilir (Dil Yâresi).', ('saat yarım', 'saat … sularında', 'saat … dolaylarında')),
    ('dy_ww_bir_tanesi_biri', 'style', '(?:insan|kişi|karakter|kadın|erkek|çocuk|genç|öğrenci|yazar|sanatçı|oyuncu|yönetmen|müzisyen|futbolcu|sporcu|siyasetçi|lider|hoca|öğretmen|doktor|arkadaş|dost|üye|çalışan|şey|varlık|özellik|sorun|konu|neden|sebep|etken|unsur|örnek)l[ae]r(?:[ıiuü]?[mn]?[ıiuü]?z?)?[dt][ae]n\\s+bir\\s+tanesi(?:dir|ydi|ni|ne|nde|nden)?', '"...lardan bir tanesi" yerine "...lardan biri" kullanın.', "İnsanlar ve soyut/genel kavramlar için 'tane' kullanılmaz; '...lardan bir tanesi' yerine '...lardan biri' denmelidir.", ('biri',)),
    ('dy_sp_onuncun', 'grammar', "(?:onun|bunun|şunun)['’]çün", '"Onun\'çün" yerine "onun için" yazın.', "'Onun için' ifadesinin hece düşmesi ve kesme işaretiyle 'Onun'çün' biçiminde yazılması yanlıştır; 'onun için' yazılmalıdır.", ('onun için',)),
    ('dy_ww_beraat_kandili', 'grammar', 'beraat\\s+kandil[a-zçğıöşü]*', '"Beraat Kandili" değil "Berat Kandili" yazılmalıdır.', "'Beraat' aklanma, 'berat' ise imtiyaz belgesi ve Şaban ayının 14'ünü 15'ine bağlayan gecenin adıdır; bu nedenle 'Beraat Kandili' değil 'Berat Kandili' yazılmalıdır.", ('Berat Kandili',)),
    ('dy_gr_nato_kefali', 'style', 'nato\\s+kefali(?:\\s+nato\\s+mermer[ıi]?)?', '"nato kefali" yerine "nato kafa nato mermer" kullanın.', "Deyimin doğru biçimi 'nato kefali' değil 'nato kafa nato mermer' (veya 'nato kafa, nato mermeri') şeklindedir.", ('nato kafa nato mermer',)),
    ('dy_pl_zaman_itibariyle', 'pleonasm', '(?:dün|bugün|yarın|günümüz|türkçe)\\s+itibar[ıi]yl[ae]', 'Gereksiz "itibariyle" kullanımından kaçının.', "'Dün, bugün, yarın, günümüz, Türkçe' gibi zaman ve durum ifadelerinin sonuna gereksiz yere 'itibariyle/itibarıyla' getirilmesi anlatım bozukluğudur; doğrudan 'dün/bugün/yarın', 'günümüzde' veya 'Türkçe bakımından' kullanılmalıdır.", ('bugünden itibaren', 'günümüzde', 'bakımından')),
    ('dy_sp_ozel_ad_yumusama', 'grammar', '(?:pendiğ(?:e|i|in)|zonguldağ(?:a|ı|ın)|karabüğ(?:e|ü|ün)|şırnağ(?:a|ı|ın)|sinob(?:a|u|un)|(?:gazi)?anteb(?:e|i|in))', "Özel adlarda yazıda ünsüz yumuşaması yapmayın ve kesme işareti kullanın (ör. Pendik'e).", "Sert ünsüzle biten özel adlara ünlüyle başlayan bir ek geldiğinde yazıda ünsüz yumuşatılmaz ve ek kesme işaretiyle ayrılır ('Pendiğe' değil 'Pendik'e', 'Sinobu' değil 'Sinop'u').", ("Pendik'e", "Sinop'u", "Zonguldak'a")),
    ('dy_gr_terapi_operasyon_etmek', 'grammar', '(?:terapi|operasyon)\\s+(?:et(?:mek|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|meli[a-zçğıöşü]*|me[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|ip|ince|erek|en|il[a-zçğıöşü]*|ebil[a-zçğıöşü]*|eme[a-zçğıöşü]*))', '"terapi/operasyon etmek" yerine "tedavi/ameliyat etmek" veya "yapmak" kullanın.', "'Tedavi etmek' ve 'ameliyat etmek' denmesine karşın 'terapi etmek' ve 'operasyon etmek' kullanımları yanlıştır; yerine 'tedavi etmek / terapi uygulamak' veya 'ameliyat etmek / operasyon yapmak' denmelidir.", ('tedavi etmek', 'ameliyat etmek', 'operasyon yapmak')),
    ('dy_ww_bayanlar_beyefendiler', 'style', '(?:bayanlar\\s*(?:,|ve)\\s*beyefendiler|beyefendiler\\s*(?:,|ve)\\s*bayanlar)', '"Beyefendiler" karşılığında "Bayanlar" yerine "Hanımefendiler" kullanın.', "Erkeklere 'Beyefendiler' diye hitap edilirken kadınlara 'Bayanlar' denmesi tutarsızdır; uygun karşılığı 'Hanımefendiler'dir.", ('Hanımefendiler ve Beyefendiler',)),
    ('dy_sp_sarimsaki', 'grammar', "sar(?:mı|ım)sak['’]?(?:ı|a|ın)", '"sarımsak/sarmısak" ünlü ek alınca yumuşar: "sarımsağı / sarmısağı".', "'Sarımsak / sarmısak' sözcüklerine ünlüyle başlayan bir ek geldiğinde 'k' ünsüzü yumuşayarak 'ğ' olur ve kesme işareti konmaz ('sarımsağı / sarmısağı').", ('sarımsağı', 'sarmısağı')),
    ('dy_ogunmek', 'grammar', 'türk,?\\s+öğün|öğün(?:mek|m[ae][a-zçğıöşü]*|dü[a-zçğıöşü]*|müş[a-zçğıöşü]*|üyor[a-zçğıöşü]*|ür[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|en[a-zçğıöşü]*|üp|erek|meli[a-zçğıöşü]*|se[a-zçğıöşü]*|ebil[a-zçğıöşü]*)', '‘övünmek’ (‘öğün’ yemek vaktidir)', '‘Öğün’ yemek vakti anlamındadır; kıvanç duymak anlamındaki eylem ‘övünmek’ biçiminde ‘v’ ile yazılır (TDK / Dil Yâresi).', ('övünmek',)),
    ('dy_ww_abarmak', 'grammar', 'abar(?:mak|ma[a-zçğıöşü]*|d[ıi][a-zçğıöşü]*|m[ıi]ş[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ır[a-zçğıöşü]*|sa[a-zçğıöşü]*|ıp|ınca|arak|an|malı[a-zçğıöşü]*|abil[a-zçğıöşü]*)', '"abarmak" yerine "abartmak" kullanılmalıdır.', "'Mübalağa etmek, olduğundan büyük göstermek' anlamındaki fiil 'abarmak' değil 'abartmak'tır.", ('abartmak',)),
    ('dy_ww_minare_alemi', 'grammar', '(?:minare|kubbe)(?:nin|lerin|sinin)?\\s+âlemi(?:n[dei]?)?', 'Minare/kubbe tepeliği anlamında "âlemi" değil "alemi" yazılmalıdır.', "Kubbe ve minare tepesindeki madenî tepelik anlamındaki sözcük 'âlem' (evren) değil, düzeltme imi olmadan 'alem'dir.", ('alemi',)),
    ('dy_vicdan_yapmak', 'style', 'vicdan\\s+yap(?:mak|m[ae][a-zçğıöşü]*|t[ıi][a-zçğıöşü]*|ıyor[a-zçğıöşü]*|ar(?:ım|sın|ız|sınız|lar)?|aca[kğ][a-zçğıöşü]*|mış[a-zçğıöşü]*|ıp|ınca|sın[a-zçğıöşü]*|alım|sa[a-zçğıöşü]*)', '‘vicdan azabı çekmek’ / ‘vicdanı sızlamak’', 'Argo/günlük kullanımdaki ‘vicdan yapmak’ yerine ‘vicdan azabı çekmek’ veya ‘vicdanı sızlamak’ tercih edilmelidir.', ('vicdan azabı çekmek', 'vicdanı sızlamak')),
    ('dy_sp_cukulata', 'grammar', 'çukulata[a-zçğıöşü]*', "Yazım yanlışı: 'çukulata' yerine 'çikolata' yazınız", "Sözcüğün güncel doğru yazımı 'çikolata'dır; 'çukulata' yazım yanlışıdır.", ('çikolata',)),
    ('dy_tdk_know_how', 'turkish_word', 'know-how(?:["”\'’]?[a-zçğıöşü]*)', 'Yabancı sözcük yerine Türkçe karşılık kullanınız', "Yabancı yazılışlı 'know-how' yerine Türkçe karşılıklarını ('bilgi birikimi', 'yöntem bilgisi') veya Türkçe okunuşuyla 'novhav' yazımını tercih ediniz.", ('bilgi birikimi', 'yöntem bilgisi', 'novhav')),
    ('dy_id_ya_herru_merru', 'grammar', 'ya\\s+herro,?\\s+ya\\s+merro', "Deyim yazımı: 'Ya herrü, ya merrü!'", "Deyimin doğru biçimi 'Ya herrü, ya merrü!' şeklindedir.", ('Ya herrü, ya merrü!', 'Ya devlet başa, ya kuzgun leşe!')),
    ('dy_malumu_ilam', 'grammar', 'mal[uû]m(?:un\\s+il[aâ]nı[a-zçğıöşüâîû]*|(?:-?u)?\\s+il[aâ]n[a-zçğıöşüâîû]*)', '‘malumu ilam’ (bilineni bildirme)', '‘Malum’ (bilinen) ile ‘ilam’ (bildirme) sözcüklerinden oluşan deyimin doğrusu ‘malumu ilam’dır (‘ilan’ değil).', ('malumu ilam',)),
    ('dy_tr_sok_olmak', 'turkish_word', 'şok\\s+(?:ol(?:mak|ma[a-zçğıöşü]*|du[a-zçğıöşü]*|uyor[a-zçğıöşü]*|ur[a-zçğıöşü]*|acak[a-zçğıöşü]*|muş[a-zçğıöşü]*|up|unca|sa[a-zçğıöşü]*|sun[a-zçğıöşü]*|alım|un|an|ın)|et(?:mek|me[a-zçğıöşü]*|ti[a-zçğıöşü]*|tir[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*|tiğ[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|ip|ince|en|il[a-zçğıöşü]*|ici[a-zçğıöşü]*|elim|in))', "'şok olmak/etmek' yerine 'şaşırmak/şaşırtmak' kullanınız", "Yabancı dilden çeviri (calque) olan 'şok olmak / şok etmek' yerine 'şaşırmak, sarsılmak, şaşırtmak, sarsmak' gibi Türkçe fiilleri kullanınız.", ('şaşırmak', 'sarsılmak', 'şaşırtmak', 'sarsmak')),
    ('dy_tdk_edukasyon_obsesif', 'turkish_word', '(?:edükasyon[a-zçğıöşü]*|obsesif(?![a-zçğıöşü]*-?\\s*(?:kompulsif|kişilik))[a-zçğıöşü]*)', "Yabancı sözcük yerine 'eğitim' veya 'takıntılı' kullanınız", "Yabancı kökenli 'edükasyon' yerine 'eğitim', 'obsesif' yerine 'takıntılı' sözcüklerini kullanınız.", ('eğitim', 'takıntılı')),
    ('dy_banyo_dus_almak', 'style', '(?:banyo|duş)\\s+al(?:mak|m[ae][a-zçğıöşü]*|d[ıi][a-zçğıöşü]*|ıyor[a-zçğıöşü]*|aca[kğ][a-zçğıöşü]*|ır[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıp|ınca|sın[a-zçğıöşü]*|alım)', 'Çeviri kalıp: ‘banyo/duş yapmak’', 'İngilizce ‘take a shower/bath’ çevirisi yerine Türkçede ‘banyo yapmak’ veya ‘duş yapmak’ daha doğaldır.', ('banyo yapmak', 'duş yapmak')),
    ('dy_tw_vakia_vaka', 'turkish_word', '(?:tıbb[iî]|günlük|yeni|aktif|toplam|kayıtlı|pozitif|ölüm|kaza|cinayet|intihar|zehirlenme|taciz|hırsızlık|şiddet|hastalık|enfeksiyon|virüs|salgın|kanser|kızamık|grip|kolera|veba)\\s+vakıa[a-zçğıöşü]*|vakıa\\s+(?:sayı|artış|tespit|patlama|oran|kayıt|kayd)[a-zçğıöşü]*', "Olay/tıbbi anlamda 'vakıa' yerine 'vaka' kullanınız", "'Olay' ve tıbbi terim olarak 'hastalık olgusu' anlamındaki sözcük 'vakıa' değil 'vaka'dır.", ('vaka',)),
    ('dy_id_iki_cami_beynamaz', 'grammar', 'iki\\s+cami\\s+arasında\\s+b[iî]namaz', "Deyim yazımı: 'iki cami arasında beynamaz'", "Deyimin kalıplaşmış doğru biçimi 'İki cami arasında beynamaz'dır; 'bînamaz' yazılmaz.", ('iki cami arasında beynamaz',)),
    ('dy_sp_gapsetmek', 'grammar', 'gaps\\s*(?:et|ed)[a-zçğıöşü]*', "'gapsetmek' yerine 'gasbetmek' / 'gasp etmek' yazınız", "Sözcüğün doğru yazımı 'gapsetmek' değil, 'gasbetmek' veya 'gasp etmek'tir.", ('gasbetmek', 'gasp etmek')),
    ('dy_sp_beniadem', 'grammar', 'ben-i\\s+[aâ]dem[a-zçğıöşü]*', "'ben-i adem' yerine 'beniâdem' yazınız", "'İnsanoğlu' anlamındaki birleşik sözcüğün doğru yazımı 'ben-i adem' değil, bitişik olarak 'beniâdem'dir.", ('beniâdem',)),
    ('dy_gr_sanayii_iyelik', 'grammar', '(?:ilaç|otomotiv|tekstil|savunma|gıda|kimya|makine|inşaat|cam|seramik|mobilya|deri|k[aâ]ğıt|ambalaj|havacılık|uzay|film|sinema|müzik|petrol)\\s+sanayi(?:n(?:d[ae]n?|[aei]|in))?(?!\\s*(?:ve|oda|site|bölge|sektör|tesis|kuruluş|ürün|üretim|şirket|fuar|bakan|müsteşar|başkan|devrim|kent|şehir|merkez|alan|kol|dal|iş|yatırım|ihracat|ithalat)[a-zçğıöşü]*)', "Belirtisiz tamlamada 'sanayii' / 'sanayisi' yazınız", "Belirtisiz ad tamlamalarında 'sanayi' sözcüğü iyelik ekiyle 'sanayii' veya 'sanayisi' şeklinde yazılır (örn. 'ilaç sanayii').", ('sanayii', 'sanayisi')),
    ('dy_sp_ogledir_oyledir', 'grammar', '(?:bence|sence|bizce|sizce|durum|mesele|doğrusu|aslında|evet|de)\\s+öğledir', "'öğledir' yerine 'öyledir' yazınız", "'Öyle' sözcüğü 'öğle' ile karıştırılmamalı, 'öyledir' şeklinde yazılmalıdır.", ('öyledir',)),
    ('dy_gr_yonelmeli_gore', 'grammar', "(?!göre\\b)(?!(?:m[iıuü]|ki)\\b)[a-zçğıöşü]+(?:'[a-zçğıöşü]+)?(?<![aeâ])\\s+göre(?!\\s+göre\\b)", "'göre' öncesinde yönelme eki (-e/-a) eksik", "'Göre' edatından önce gelen sözcük yönelme durumu eki (-e/-a) almalıdır (örn. 'Ahmet'e göre').", ('-e göre', '-a göre')),
    ('dy_avro', 'turkish_word', "(?:(?:e-?u-?ro|öro|yuro|üro|avru)(?:['’]?(?:y[aeu]|yu|nun|da|dan|su|sun[aeu]?|lar[a-zçğıöşü]*))?)(?!\\s*(?:19|20)\\d{2}\\b)(?!\\s+(?:cup|league|ncap|stoxx|basket|vision)\\b)", 'TDK karşılığı: ‘avro’', 'TDK tarafından Avrupa para birimi için belirlenen Türkçe yazım ve karşılık ‘avro’dur.', ('avro',)),
    ('dy_tdk_mortgage', 'turkish_word', "(?:mortgage(?:'?[a-zçğıöşü]+)?|morgıç[a-zçğıöşü]*)", "'mortgage / morgıç' yerine Türkçe karşılık kullanınız", "Yabancı kökenli 'mortgage / morgıç' yerine 'konut kredisi', 'tutulu satış' veya 'ipotekli konut kredisi' ifadelerini kullanınız.", ('konut kredisi', 'tutulu satış', 'ipotekli konut kredisi')),
    ('dy_gr_emrivaki_sifat', 'grammar', 'emrivaki\\s+(?:konuşma[a-zçğıöşü]*|sözler[a-zçğıöşü]*|tav[ıi]r[a-zçğıöşü]*|tavr[a-zçğıöşü]*|davranış[a-zçğıöşü]*)', "'emrivaki' sözcüğünü sıfat gibi kullanmayınız", "'Emrivaki' isim türünde bir sözcüktür; 'emrivaki konuşmalar/sözler' gibi sıfat görevinde kullanılmamalıdır.", ('emrivaki niteliğindeki konuşma', 'oldubittiye getiren sözler')),
    ('dy_tw_mak_adina', 'turkish_word', '(?!(?:[ıi]rmak|oymak|yemek|ekmek|çakmak|kaymak|tokmak|parmak|damak|tırnak|yamak|yumak|basamak|kaçamak|tutamak)\\b)[a-zçğıöşü]{2,}m[ae]k\\s+adına', "'-mak/-mek adına' yerine '-mak/-mek için' kullanınız", "'Adına' sözcüğü 'yerine, hesabına, temsil ederek' anlamındadır; amaç bildirmek için mastarla ('-mak/-mek adına') değil '-mak/-mek için' kullanınız.", ('için', 'amacıyla', 'uğruna')),
    ('dy_tr_rakkam_rakam', 'grammar', 'rakkam[a-zçğıöşüâîû]*', "'rakkam' yerine tek 'k' ile 'rakam' yazılmalıdır.", "'Rakam' ve bu kökten türeyen sözcükler çift 'k' ile ('rakkam') değil tek 'k' ile yazılır.", ('rakam',)),
    ('dy_gr_yuvarlak_rakamli', 'grammar', 'yuvarlak\\s+rakam\\s+(?:yıl\\s*dönüm|yaş|tarih)[a-zçğıöşü]*', "'yuvarlak rakam' yerine 'yuvarlak rakamlı' kullanınız", "Sıfat tamlaması kurarken sıfat yapım eki eksiltilmemeli; 'yuvarlak rakamlı yıldönümleri' şeklinde kullanılmalıdır.", ('yuvarlak rakamlı',)),
    ('dy_tw_senei_devriye', 'turkish_word', 'sen[ei]-?i\\s+devriye[a-zçğıöşü]*', "'sene-i devriye' yerine 'yıl dönümü' kullanınız", "Eskimiş 'sene-i devriye' tamlaması yerine Türkçe 'yıl dönümü' (veya 'yıldönümü') sözcüğünü kullanınız.", ('yıl dönümü', 'yıldönümü')),
    ('dy_sp_kollektif', 'grammar', 'kollektif[a-zçğıöşü]*', "Yazım yanlışı: 'kollektif' yerine 'kolektif' yazınız", "Sözcüğün doğru yazımı çift 'l' ile 'kollektif' değil, tek 'l' ile 'kolektif'tir.", ('kolektif',)),
    ('dy_gr_kurmay_haritasi', 'grammar', 'kurmay\\s+harita', "'kurmay harita' yerine 'kurmay haritası' kullanınız", "Belirtisiz isim tamlaması olan bu terim tamlanan ekiyle 'kurmay haritası' şeklinde yazılır.", ('kurmay haritası',)),
    ('dy_sp_vistul', 'grammar', "vistüla(?:'?[a-zçğıöşü]+)?", "'Vistüla' yerine 'Vistül' yazınız", "Nehrin Türkçedeki yerleşik adı 'Vistüla' değil, 'Vistül'dür.", ('Vistül',)),
    ('dy_sp_reichstag', 'grammar', "reischtag(?:'?[a-zçğıöşü]+)?", "Yazım yanlışı: 'Reischtag' yerine 'Reichstag' yazınız", "Alman parlamento binasının adı 'Reischtag' değil, 'Reichstag' şeklinde yazılır.", ('Reichstag',)),
    ('dy_id_gider_eteri', 'style', 'gider\\s+eteri,?\\s+gelir\\s+beteri', 'Böyle bir atasözü yoktur; deyişi düzeltiniz', "Türkçede 'Gider eteri gelir beteri' biçiminde bir atasözü yoktur; uydurulmuş/bozulmuş bir deyiştir.", ('Gelen gideni aratır', 'Beterin beteri var')),
    ('dy_sp_maluldur', 'grammar', 'mal[uû]l(?:[uü]?dur|lar[a-zçğıöşü]*|luk[a-zçğıöşü]*|luğ[a-zçğıöşü]*)', "'malûlüdur' yerine 'maluldür' yazınız", "'Malul' sözcüğü ince ünlülü ek alır; 'malûlüdur' yerine 'maluldür' (veya 'malulüdür') yazılmalıdır.", ('maluldür', 'malulüdür')),
    ('dy_sp_pespese', 'grammar', 'peşpeşe', "İkilemeyi ayrı yazınız: 'peş peşe'", "İkilemeler ayrı yazılır; doğrusu 'peşpeşe' değil 'peş peşe'dir.", ('peş peşe', 'peşi peşine')),
    ('dy_idiom_mim_olarak_koymak', 'grammar', 'mim\\s+olarak\\s+koy[a-zçğıöşü]*', "Deyim hatası: 'mim koymak' yerine 'mim olarak koymak'", "Deyimin doğru biçimi 'mim koymak'tır; araya 'olarak' sözcüğü eklenmez.", ('mim koymak', 'mim koydu')),
    ('dy_typo_miyat', 'grammar', 'miya(?:t|d[aıe][a-zçğıöşü]*)', "'Miyat/miyadı' yerine 'miat/miadı' yazılmalıdır.", "Türkçede iki ünlü yan yana gelebildiğinden 'miat' sözcüğünde araya 'y' sesi getirilmez ('miat', 'miadını').", ('miat', 'miadını')),
    ('dy_teyel', 'grammar', 'teğel(?!ti)[a-zçğıöşü]*', '‘teyel’', 'Doğrusu ‘y’ ile ‘teyel / teyellemek’tir (‘teğel’ değil; ‘teğelti’ ayrı sözcüktür).', ('teyel', 'teyellemek')),
    ('dy_st_evlilik_feshi', 'style', 'evliliğ(?:in\\s+fesh(?:i(?:n[ei])?|edil[a-zçğıöşü]*)|i\\s+feshe[td][a-zçğıöşü]*)', "Terim uyumu: 'evliliğin feshedilmesi' yerine 'evlilik birliğine son verilmesi'", "Sözleşmeler için kullanılan 'fesih/feshetmek' yerine evlilik için 'evliliğin mahkeme kararıyla bozulması' veya 'evlilik birliğine son verilmesi' ifadeleri kullanılır.", ('evliliğin mahkeme kararıyla bozulması', 'evlilik birliğine son verilmesi')),
    ('dy_sp_pirim', 'grammar', '(?:(?:teşvik|sigorta|emeklilik|sağlık|işsizlik|performans|satış|maç|galibiyet|başarı|ihracat|üretim|ek)\\s+pirim[a-zçğıöşü]*|pirim(?:ler[a-zçğıöşü]*|li|siz|\\s+(?:öde|yatır|kes|al|ver|topla)[a-zçğıöşü]*))', "Yazım yanlışı: 'pirim' yerine 'prim'", "Ek ödeme anlamındaki sözcük araya 'i' konarak 'pirim' biçiminde değil, 'prim' biçiminde yazılır.", ('prim', 'primi', 'primleri')),
    ('dy_sp_tabi_tabii', 'grammar', 'tabi\\s+(?:ki|canım|efendim|ya)', "Yazım yanlışı: 'tabi' yerine 'tabii'", "'Elbette, doğal olarak' anlamında kullanılan sözcük tek 'i' ile 'tabi' değil, çift 'i' ile 'tabii' yazılır ('tabi' 'bağımlı' demektir).", ('tabii ki', 'tabii canım', 'tabii efendim')),
    ('dy_st_damak_tadi', 'style', 'damak\\s+tad[ıa][a-zçğıöşü]*', "Anlatım uyumu: 'damak tadı' yerine 'damak zevki' veya 'ağız tadı'", "'Ağız tadı' ile 'damak zevki' deyimlerinin karıştırılmasından doğan 'damak tadı' yerine 'damak zevki' veya 'ağız tadı' kullanılmalıdır.", ('damak zevki', 'ağız tadı')),
    ('dy_gr_kavga_yapmak', 'grammar', 'kavga\\s+yap(?:mak|m[aı][a-zçğıöşü]*|tı[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|ar[a-zçğıöşü]*|acak[a-zçğıöşü]*|ıp|arak|an)', "Yardımcı fiil uyumu: 'kavga yapmak' yerine 'kavga etmek'", "'Kavga' adı 'yapmak' ile değil, 'etmek' yardımcı fiiliyle birleşir: 'kavga etmek'.", ('kavga etmek',)),
    ('dy_gr_dezenfekte_olmak', 'grammar', 'dezenfekte\\s+ol(?:mak|ma[a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|uyor[a-zçğıöşü]*|ur[a-zçğıöşü]*|acak[a-zçğıöşü]*|up|arak|an)', "Yardımcı fiil uyumu: 'dezenfekte olmak' yerine 'dezenfekte edilmek'", "Edilgenlik bildirmek için 'dezenfekte olmak' yerine 'dezenfekte edilmek' kullanılmalıdır.", ('dezenfekte edilmek',)),
    ('dy_st_acaib_ul_vukuat', 'style', "ac[aâ]ib(?:[-\\s]*[üu]l|[üu]'l)[-\\s]*vukuat[a-zçğıöşü]*", "Yanlış tamlama: 'acâib-ül-vukuat' yerine 'vukuât-ı garîbe'", "Osmanlıca kurallara aykırı olan 'acâib-ül-vukuat' yerine çoğulda 'vukuât-ı garîbe', tekilde 'vak'a-i garîbe' kullanılmalıdır.", ('vukuât-ı garîbe', "vak'a-i garîbe")),
    ('dy_reklam_sss', 'grammar', '[a-zçğıöşü]{4,}[ıiuü]sss+', 'Reklam dili bozumu (‘-z’ yerine ‘-sss’)', 'Ölçünlü Türkçede sözcük sonundaki ‘-z’ sesi ‘-sss’ biçiminde yazılmaz (Dil Yâresi).', ('-z ile yazın',)),
    ('dy_tdk_yabanci_dukkan', 'turkish_word', "(?:sport\\s+center|beauty\\s+shop|cep\\s+shop|key\\s+shop|pet\\s+shop|tobacco\\s+shop|hobby\\s+market|fast\\s+foot)[a-zçğıöşü']*", 'Yabancı dükkân/sektör adı yerine Türkçe karşılık önerisi', "Yabancı veya melez dükkân ve sektör adları yerine Türkçe 'dükkân', 'spor merkezi' gibi karşılıklar kullanılmalıdır.", ('spor merkezi', 'dükkân')),
    ('dy_tdk_direkt', 'turkish_word', 'direkt(?:\\s+olarak)?', "Türkçe karşılık: 'direkt' yerine 'doğrudan'", "Yabancı kökenli 'direkt' sözcüğü yerine Türkçe 'doğrudan' sözcüğü tercih edilmelidir.", ('doğrudan', 'doğrudan doğruya')),
    ('dy_st_saglak', 'style', 'sağla[kğ][a-zçğıöşü]*', "Sözcük seçimi: 'sağlak' yerine 'sağak' veya 'sağ elini kullanan'", "'Solak' sözcüğünün karşıtı olarak 'sağlak' yerine tarihî Türkçe biçim 'sağak' (veya 'sağ elini kullanan') tercih edilmelidir.", ('sağak', 'sağ elini kullanan')),
    ('dy_tesrif_tefris', 'grammar', '(?:(?:mobilya|eşya|halı|perde|koltuk)(?:[a-zçğıöşü]*(?:la|le|yla|yle)|[a-zçğıöşü]*\\s+ile)\\s+teşrif\\s+(?:et|ed)[a-zçğıöşü]*|teşrif\\s+edil[a-zçğıöşü]*)', '‘tefriş etmek’ (döşemek) / ‘teşrif etmek’ (onurlandırmak)', '‘Teşrif’ şereflendirmek, ‘tefriş’ ise döşemek demektir; eşyayla döşemek anlamında ‘tefriş etmek’ kullanılır.', ('tefriş etmek', 'tefriş edildi')),
    ('dy_tdk_mustemilat', 'turkish_word', 'müştemilat[a-zçğıöşü]*', "Türkçe karşılık: 'müştemilat' yerine 'eklenti'", "Yabancı kökenli 'müştemilat' yerine Türkçe karşılığı olan 'eklenti' sözcüğü tercih edilmelidir.", ('eklenti',)),
    ('dy_gr_obez_siniri', 'grammar', 'obez\\s+sınır[ıa][a-zçğıöşü]*', "Sözcük türü hatası: 'obez sınırında' yerine 'obezite sınırında'", "'Obez' sıfattır; 'sınırında' tamlamasında isim olan 'obezite' veya 'aşırı şişmanlık' kullanılmalıdır.", ('obezite sınırında', 'aşırı şişmanlık sınırında')),
    ('dy_st_metreslik_yapmak', 'style', 'metreslik\\s+yap(?:mak|m[aı][a-zçğıöşü]*|tı[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|ar[a-zçğıöşü]*|acak[a-zçğıöşü]*|ıp|arak|an)', "Deyim uyumu: 'metreslik yapmak' yerine 'metreslik etmek'", "Bir meslek icra edilirmiş gibi 'metreslik yapmak' yerine 'metres hayatı sürmek' veya 'metreslik etmek' kullanılmalıdır.", ('metreslik etmek', 'metres hayatı sürmek')),
    ('dy_sp_mustehcen', 'grammar', 'müstehçen[a-zçğıöşü]*', "Yazım yanlışı: 'müstehçen' yerine 'müstehcen'", "Sözcüğün doğru yazımı 'ç' ile 'müstehçen' değil, 'c' ile 'müstehcen'dir.", ('müstehcen',)),
    ('dy_sp_real_reel', 'grammar', 'real\\s+(?:olarak|anlamda|sektör[a-zçğıöşü]*|ekonomi[a-zçğıöşü]*|faiz[a-zçğıöşü]*|ücret[a-zçğıöşü]*|gelir[a-zçğıöşü]*|büyüme[a-zçğıöşü]*|piyasa[a-zçğıöşü]*)', "Yazım yanlışı: 'real' yerine 'reel'", "Türkçede 'gerçek' anlamındaki sözcük 'real' (İspanyolca 'kraliyet') değil, 'reel' biçiminde yazılır.", ('reel',)),
    ('dy_sp_mahkum', 'grammar', 'mahk[uü]m[a-zçğıöşü]*', "Düzeltme işareti: 'mahkûm' yazılmalı", "TDK Yazım Kılavuzu'na göre sözcük düzeltme işaretiyle 'mahkûm' ('mahkûmiyet') biçiminde yazılır.", ('mahkûm', 'mahkûmiyet')),
    ('dy_gr_muteakip_yonelmeli', 'grammar', '(?:namazına|toplantıya|törene|seçimlere|seçime|kazaya|saldırıya|açıklamaya|karara|buna|ona|şuna|duruşmaya|ameliyata|doğuma|ölümüne|vefatına|nik[aâ]ha|düğüne|maça|olaya)\\s+müteakip(?!\\s+(?:gün|hafta|ay|yıl|sene|saat|defa|kere|sefer))', "'-e müteakip' yerine '-i müteakip' kullanın", "'Müteakip' (ardından gelen) sözcüğü yönelme (-e/-a) değil belirtme (-i/-ı) durumuyla kullanılır ('öğle namazını müteakip', 'toplantıyı müteakip', 'bunu müteakip').", ('namazını müteakip', 'toplantıyı müteakip', 'bunu müteakip')),
    ('dy_gr_kazim_isleri', 'grammar', 'kazım\\s+(?:[ii]şleri[a-zçğıöşü]*|[ii]şi|çalışma[a-zçğıöşü]*|[ii]şlem[a-zçğıöşü]*)', "Sözcük hatası: 'kazım işleri' yerine 'kazı işleri'", "Toprağı kazma işi için 'kazım işleri / kazım çalışması' değil, 'kazı' ('kazı işleri / kazı çalışmaları') kullanılır.", ('kazı', 'kazı işleri', 'kazı çalışmaları')),
    ('dy_st_mahseri_vicdan', 'style', 'mahşer[iî]\\s+vicdan[a-zçğıöşü]*', "Karıştırılan sözcük: 'mahşerî vicdan' yerine 'maşerî vicdan'", "'Toplum vicdanı' anlamındaki tamlama 'mahşerî vicdan' değil, 'maşerî vicdan'dır.", ('maşerî vicdan', 'maşeri vicdan', 'toplum vicdanı')),
    ('dy_sp_taktirde', 'grammar', 'taktirde', "Yazım yanlışı: 'taktirde' yerine 'takdirde'", "'Halde, durumda' anlamındaki sözcük 'taktirde' değil, 'd' ile 'takdirde' yazılır.", ('takdirde', 'durumda', 'hâlde')),
    ('dy_sp_kaht_i_rical', 'grammar', 'kâht[-\\s]*[ıii]\\s*rical[a-zçğıöşü]*', "Yazım yanlışı: 'kâht-ı rical' yerine 'kaht-ı rical'", "'Kaht-ı rical' tamlamasındaki 'kaht' sözcüğü kalın 'a' ile ve düzeltme işareti olmadan yazılır.", ('kaht-ı rical',)),
    ('dy_gr_icten_bile_degil', 'grammar', '[a-zçğıöşü]{2,}m[ae](?:k|s[ıi])\\s+[ii]çten\\s+bile\\s+değil[a-zçğıöşü]*', "Deyim hatası: 'içten bile değil' yerine 'işten bile değil'", "'Çok kolay' anlamındaki deyimin doğrusu 'içten bile değil' değil, 'işten bile değil'dir.", ('işten bile değil',)),
    ('dy_sp_mentalite', 'grammar', 'mentalite[a-zçğıöşü]*', "Yazım/sözcük hatası: 'mentalite' yerine 'anlayış' veya 'mantalite'", "Yabancı sözcük yerine Türkçe 'anlayış' veya 'düşünüş' kullanılmalıdır; yabancı biçimi de 'mentalite' değil 'mantalite'dir.", ('anlayış', 'düşünüş', 'mantalite')),
    ('dy_sp_melanet', 'grammar', 'melânet[a-zçğıöşü]*', "Yazım yanlışı: 'melânet' yerine 'melanet' / 'mel'anet'", "'Büyük kötülük' anlamındaki sözcük şapkalı 'melânet' değil, 'melanet' (veya geleneksel imlayla 'mel'anet') biçiminde yazılır.", ('melanet', "mel'anet")),
    ('dy_sp_restorant', 'grammar', 'restorant[a-zçğıöşü]*', "Yazım yanlışı: 'restorant' yerine 'restoran' / 'lokanta'", "Sözcüğün doğru yazımı sonunda 't' olmadan 'restoran'dır; Türkçe karşılık olarak 'lokanta' tercih edilebilir.", ('restoran', 'lokanta')),
    ('dy_sp_gelicem', 'grammar', '(?:(?:gel|gid|yap|ed|ol|al|ver|kal|bak|gör|bil|bul|yaz|koy|duy|at|tut|sor|sev|çık|gir|geç|kaç|yat|kalk|otur|konuş|çalış|getir|götür|unut|okuy)[ıiuü]c[ae](?:m|z)|(?:gel|git|yap|et|ol|al|ver|kal|bak|gör|bil|bul|yaz|koy|duy|at|tut|sor|sev|çık|gir|geç|kaç|yat|kalk|otur|konuş|çalış|başla|bırak|getir|götür|unut|hatırla|bekle|dinle|izle|anla|anlat|oku|söyle|de|[ii]ste|oyna)m[ıiuü]yc[ae](?:m|z)|(?:söyl|bekl|[ii]zl|dinl|[ii]st)[iü]yc[ae](?:m|z)|(?:anlıy|başlıy|oynıy|hatırlıy)c[ae](?:m|z)|d(?:i|iy)c[ae](?:m|z))', "Konuşma dili yazımı: 'gelicem' yerine 'geleceğim'", "Konuşma dilindeki daralma/büzülmeleri yansıtan 'gelicem, gelmiycem' yerine standart yazım olan 'geleceğim, gelmeyeceğim' kullanılmalıdır.", ('geleceğim', 'gelmeyeceğim', 'gideceğiz')),
    ('dy_tdk_oncelmen', 'turkish_word', 'öncelmen[a-zçğıöşü]*', "Melez türetme: 'öncelmen' yerine 'ana haber sunucusu'", "İngilizce '-man' ekiyle türetilen melez 'öncelmen' yerine Türkçe 'ana haber sunucusu' veya 'başsunucu' kullanılmalıdır.", ('ana haber sunucusu', 'başsunucu')),
    ('dy_pl_lezzet_tatmak', 'pleonasm', '(?:lezzet(?:i(?:ni)?|ler(?:i(?:ni)?)?)?\\s+(?:tat(?:mak|ma[a-zçğıöşü]*|tı[a-zçğıöşü]*|mış[a-zçğıöşü]*|sa[a-zçğıöşü]*)|tad(?:ıyor[a-zçğıöşü]*|ar[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[ıi][a-zçğıöşü]*|an|ıp|arak|alım))|tat(?:tığ[ıi][a-zçğıöşü]*|mış\\s+olduğ[a-zçğıöşü]*)\\s+lezzet[a-zçğıöşü]*)', "Anlatım/gereksiz tekrar: 'lezzet tatmak' yerine 'tadına bakmak'", "Lezzet tadılmaz; yenen şeyin tadına bakılır, ondan tat alınır veya tadına varılır. 'Lezzet tatmak' gereksiz eşanlamlı tekrarıdır.", ('tadına bakmak', 'tat almak', 'tadına varmak')),
    ('dy_st_hizmet_edinmek', 'style', '(?:hizmet(?:i(?:ni)?|ler(?:i(?:ni)?)?)?\\s+edin(?:mek|me[a-zçğıöşü]*|di[a-zçğıöşü]*|miş[a-zçğıöşü]*|iyor[a-zçğıöşü]*|ir[a-zçğıöşü]*|ecek[a-zçğıöşü]*|ip|erek|en)|edin(?:diğ[a-zçğıöşü]*|ilen|eceğ[a-zçğıöşü]*)\\s+hizmet[a-zçğıöşü]*)', "Sözcük uyumu: 'hizmet edinmek' yerine 'hizmet almak'", "Hizmet 'edinilmez'; 'hizmet almak', 'hizmet görmek' veya 'hizmet edilmek' kullanılır.", ('hizmet almak', 'hizmet görmek', 'hizmet edilmek')),
    ('dy_tdk_irite_olmak', 'turkish_word', '[ii]r{1,2}ite\\s+(?:ol[a-zçğıöşü]*|et[a-zçğıöşü]*|ed[a-zçğıöşü]*)', "Yabancı sözcük: 'irite olmak' yerine 'kızmak' / 'rahatsız olmak'", "Fransızcadan gelen 'irite olmak / irite etmek' yerine Türkçe 'kızmak', 'sinirlenmek' veya 'rahatsız olmak' kullanılmalıdır.", ('kızmak', 'sinirlenmek', 'rahatsız olmak')),
    ('dy_tdk_frambuaz', 'turkish_word', 'frambuaz(?:lı)?', "'frambuaz' yerine Türkçe karşılık önerisi", "Fransızca kökenli 'frambuaz' yerine Türkçe 'ahududu' veya 'ağaççileği' sözcükleri kullanılabilir.", ('ahududu', 'ağaççileği')),
    ('dy_st_dinbilimci', 'style', '(?:din|tanrı)bilimci[a-zçğıöşü]*', "'ilahiyatçı' yerine yerleşik olmayan terim kullanımı", "Genel sözlüklerde ve yerleşik kullanımda 'dinbilimci' veya 'Tanrıbilimci' yerine 'ilahiyatçı' sözcüğü tercih edilir.", ('ilahiyatçı',)),
    ('dy_ww_maruz_gor', 'style', 'maruz\\s+gör[a-zçğıöşü]*', "'mazur görün' yerine 'maruz görün' hatası", "'Hoş görmek, bağışlamak' anlamında 'maruz' değil 'mazur' kullanılır ('mazur görün'). 'Maruz' sözcüğü yalnızca 'maruz kalmak/bırakmak' gibi yapılarda geçer.", ('mazur görün', 'mazur görmek')),
    ('dy_sp_pinpon', 'grammar', 'pinpon(?=\\s+(?:top[a-zçğıöşü]*|raket[a-zçğıöşü]*|masa[a-zçğıöşü]*|maç[a-zçğıöşü]*|turnuva[a-zçğıöşü]*|oyn[a-zçğıöşü]*))', "Spor adı olarak 'pinpon' yerine 'pingpong' yazımı", "Spor adı olarak kılavuzdaki yazımı 'pingpong' (veya 'masa tenisi') şeklindedir; 'pinpon' argoda başka bir anlam taşır.", ('pingpong', 'masa tenisi')),
    ('dy_sp_beysbol_rugby', 'grammar', "(?:beysbol[a-zçğıöşü]*|rugby(?:['’][a-zçğıöşü]+)?)", "'beysbol/rugby' yerine 'beyzbol/ragbi' yazımı", "Spor adları Türkçedeki söylenişine uygun biçimde 'beyzbol' ve 'ragbi' olarak yazılmalıdır.", ('beyzbol', 'ragbi')),
    ('dy_tdk_fokuslanmak', 'turkish_word', 'fokusla(?:n[a-zçğıöşü]*|[a-zçğıöşü]*)', "'fokuslanmak' yerine 'odaklanmak' önerisi", "Yabancı kökenli 'fokus'tan türetilen 'fokuslanmak' yerine Türkçe 'odaklanmak' fiili kullanılmalıdır.", ('odaklanmak', 'odaklamak')),
    ('dy_sp_alaka_sapka', 'grammar', 'alâka[a-zçğıöşü]*', "'alâka' yerine şapkasız 'alaka' yazımı", "'Alaka' sözcüğünde düzeltme işareti (şapka) kullanılmaz; doğrusu 'alaka' biçimindedir.", ('alaka',)),
    ('dy_gr_kuvvet_esmek', 'grammar', '(?:\\d+|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on(?:\\s+(?:bir|iki))?)\\s+kuvvet\\s+es[a-zçğıöşü]*', "'üç kuvvet esmek' yerine 'üç kuvvetinde esmek'", "Rüzgârın şiddeti belirtilirken tamlanan ve bulunma hâli eki atlanarak 'üç kuvvet esmek' denmez; doğrusu 'üç kuvvetinde esmek'tir.", ('kuvvetinde esecek', 'kuvvetinde esmek')),
    ('dy_gozukmek_gorunmek', 'style', 'gözük(?:üyor|tü[kğ]?|m[aeü][a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|ür[a-zçğıöşü]*|en|se[a-zçğıöşü]*)[a-zçğıöşü]*', 'Daha duru kullanım: ‘görünmek’', 'Hakkı Devrim’e göre ‘gözükmek’ yerine ‘görünmek’ daha duru ve ölçünlü bir Türkçedir.', ('görünmek',)),
    ('dy_sp_hayalifener', 'grammar', 'hayal[iî]\\s+fener[a-zçğıöşü]*', "'hayalî fener' yerine bitişik 'hayalifener' yazımı", "'Hayalifener' sözcüğü 'emrivaki' ve 'emrihak' gibi bitişik ve şapkasız yazılır.", ('hayalifener',)),
    ('dy_sp_bordur_trotuvar', 'grammar', '(?:yol[-\\s]?bodur[a-zçğıöşü]*|teletuar[a-zçğıöşü]*)', "'yol-bodur/teletuar' yerine 'bordür/kaldırım'", "'yol-bodur' ve 'teletuar' bozuk yazımlardır; yerlerine 'bordür' ('taş') ve 'trotuvar' ('kaldırım') yazılmalıdır.", ('bordür', 'kaldırım', 'trotuvar')),
    ('dy_ww_haremlik_harem', 'style', 'haremlik[a-zçğıöşü]*(?!\\s*(?:[-–]|ve|ile)?\\s*sel[aâ]mlık)', "Tek başına 'haremlik' yerine 'harem' kullanımı", "'Haremlik' biçimi yalnızca 'haremlik selamlık' deyiminde kullanılır; tek başına 'harem' denmelidir.", ('harem',)),
    ('dy_sp_istanbulun_sesi', 'grammar', 'istanbulun\\s*sesi', "'İstanbul'un Sesi' yazım ve kesme hatası", "'İstanbul'un Sesi' tamlaması ayrı ve kesme işaretiyle yazılmalıdır ('İstanbulunsesi' ve 'İstanbulun Sesi' yanlıştır).", ("İstanbul'un Sesi",)),
    ('dy_ww_enfeksiyon_kapmak', 'style', 'enfeksiyon\\s+kap(?:mak|ma[a-zçğıöşü]*|t[ıu][a-zçğıöşü]*|m[ıu]ş[a-zçğıöşü]*|[aı]r[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|aca[kğ][a-zçğıöşü]*|an|ıp|ınca|sa[a-zçğıöşü]*|abil[a-zçğıöşü]*)', "'enfeksiyon kapmak' yerine 'mikrop kapmak'", "Enfeksiyon kapılan şey değil, mikropların yol açtığı durumdur; bu nedenle 'enfeksiyon kapmak' yerine 'mikrop kapmak' denmelidir.", ('mikrop kapmak',)),
    ('dy_tdk_celebrity', 'turkish_word', "celebrity(?:['’]?ler[a-zçğıöşü]*|['’][a-zçğıöşü]+)?(?:\\s*\\(şöhret\\))?", "'celebrity' yerine 'şöhret' önerisi", "Türkçede yerleşik 'şöhret' veya 'ünlü' sözcükleri varken İngilizce 'celebrity' kullanılmamalıdır.", ('şöhret', 'ünlü')),
    ('dy_sp_el_kaide', 'grammar', "el\\s+kayda(?:['’][a-zçğıöşü]+)?", "'El Kayda' yerine 'El Kaide' yazımı", "Örgüt adının Türkçedeki yerleşik yazımı 'El Kayda' değil 'El Kaide'dir.", ('El Kaide',)),
    ('dy_ww_tehlike_gecirmek', 'style', 'tehlike(?:si)?\\s+geçir[a-zçğıöşü]*', "'tehlike geçirmek' yerine 'tehlike atlatmak'", "'Tehlike geçirmek' veya 'ölüm tehlikesi geçirmek' denmez; 'tehlike atlatmak' veya 'tehlikeye atmak/düşmek' ifadeleri kullanılır.", ('tehlike atlatmak', 'tehlikesi atlatmak')),
    ('dy_ww_gecirdigi_kazada_oldu', 'style', 'geçirdi(?:ği|kleri)\\s+(?:trafik\\s+)?kaza(?:da|sında)\\s+(?:[^.,;!?]{0,40}\\s+)?(?:hayatını\\s+kaybet|yaşamını\\s+yitir|can\\s+ver|vefat\\s+et|öldü)[a-zçğıöşü]*', "Ölümle sonuçlanan kazada 'geçirdiği' mantık hatası", "Ölümle sonuçlanan kaza için 'geçirdiği kazada hayatını kaybetti' denmez; kişi kazayı geçirememiş, ölmüştür ('trafik kazasında hayatını kaybetti' denmelidir).", ('trafik kazasında hayatını kaybetti', 'kazada yaşamını yitirdi')),
    ('dy_sp_sekil_semail', 'grammar', '(?:şek(?:il|l[a-zçğıöşü]+)\\s+şemal[a-zçğıöşü]*|şemal(?:i[a-zçğıöşü]*)?)', "'şemal' yerine 'şemail' yazımı", "'Dış görünüş' anlamındaki deyimin doğru yazımı 'şemal' değil 'şekil şemail'dir.", ('şekil şemail', 'şemail')),
    ('dy_tr_bakimsiz_akumulator', 'turkish_word', 'bakımsız\\s+akümülatör[a-zçğıöşü]*', "'bakımsız akümülatör' yerine 'bakım gerektirmeyen akümülatör'", "'Bakımsız' insanlar için kullanılır; teknik anlamda 'bakım gerektirmeyen akümülatör' denmelidir.", ('bakım gerektirmeyen akümülatör',)),
    ('dy_sp_atilsi_atolyesi', 'grammar', 'atılsi[a-zçğıöşü]*', "'atılsi' yerine 'atölyesi' yazımı", "'Atılsi' bozuk bir yazımdır; doğrusu 'atölyesi' biçimindedir.", ('atölyesi',)),
    ('dy_sp_egzoz', 'grammar', '(?:egzos|eksoz|ekzos|egzost|ekzost|egzozt|eksozt)[a-zçğıöşü]*', "'egzoz' sözcüğünün yanlış yazımı", "Sözcüğün imla kılavuzuna uygun doğru yazımı 'egzoz'dur.", ('egzoz',)),
    ('dy_sp_oparasyon', 'grammar', 'oparasyon[a-zçğıöşü]*', "'oparasyon' yerine 'operasyon' yazımı", "'Oparasyon' biçimi yanlıştır; sözcüğün doğru yazımı ve söylenişi 'operasyon'dur.", ('operasyon',)),
    ('dy_gr_basta_cilt_olmak_uzere', 'grammar', 'başta\\s+cilt\\s+olmak\\s+üzere(?=,?\\s+[^.!?]*?hastalı[kğ])', "'başta cilt olmak üzere' tamlama eksikliği", "'Cilt' bir hastalık adı olmadığından hastalık bağlamında 'başta cilt olmak üzere' yerine 'başta cilt hastalıkları olmak üzere' denmelidir.", ('başta cilt hastalıkları olmak üzere',)),
    ('dy_st_asi_vurmak', 'style', 'aşı\\s+vur(?:mak|ma[a-zçğıöşü]*|ul[a-zçğıöşü]*|uyor[a-zçğıöşü]*|du[a-zçğıöşü]*|dur[a-zçğıöşü]*|an|acak|acağ[a-zçğıöşü]*)', "'aşı vurmak' yerine 'aşı yapmak/uygulamak' tercihi", "Özenli dilde 'aşı vurmak/vurulmak' yerine 'aşı yapmak', 'aşı olmak' veya 'aşı uygulamak' fiilleri tercih edilmelidir.", ('aşı yapmak', 'aşı olmak', 'aşı uygulamak')),
    ('dy_intelligentsia', 'turkish_word', "[iı]ntelligentsia(?:['’][a-zçğıöşü]+)?", 'Türkçe karşılık: ‘aydınlar’', 'Yabancı ‘intelligentsia’ sözcüğü yerine Türkçede ‘aydınlar’ veya ‘aydın kesim’ kullanılır.', ('aydınlar',)),
    ('dy_sp_erbab_erbap', 'grammar', 'erbab(?:d[ae]n?|t[ae]n?|lar[a-zçğıöşü]*)?', "'erbab' yerine 'erbap' yazımı", "Sözcüğün yalın hâlde ve ünsüzle başlayan eklerden önceki doğru imlası 'erbab' değil 'erbap'tır.", ('erbap',)),
    ('dy_gr_ebleh_iddia', 'grammar', 'ebleh(?=\\s+(?:iddia|söz|açıklama|yorum|davranış|tavır|yaklaşım)[a-zçğıöşü]*)', "'ebleh iddialar' yerine 'eblehçe iddialar'", "'Ebleh' sıfatı insan için kullanılır; iddia, söz, yaklaşım gibi kavramları nitelerken '-çe' ekiyle 'eblehçe' denmelidir.", ('eblehçe',)),
    ('dy_gr_her_turlu_cogul', 'grammar', 'her\\s+türlü\\s+(?:[a-zçğıöşü]+\\s+)?(?:insanlar|sorunlar|imk[aâ]nlar|koşullar|şartlar|durumlar|olaylar|haklar|ürünler|hizmetler|konular|şeyler)[a-zçğıöşü]*', "'her türlü' sonrasında gereksiz çoğul eki", "'Her' ve 'her türlü' sıfatlarıyla belirlenen ad veya tamlamalar çoğul eki (-lar/-ler) almaz; tekil kullanılmalıdır.", ('her türlü (tekil ad)',)),
    ('dy_sp_fesuphanallah', 'grammar', 'fesü[pb]hanallah', "'fesüphanallah' yerine 'fesuphanallah' yazımı", "Sözcüğün doğru yazımı 'ü' ile değil 'u' ile 'fesuphanallah' biçimindedir.", ('fesuphanallah',)),
    ('dy_sp_kalemsor', 'grammar', 'kalemşör[a-zçğıöşü]*', "'kalemşör' yerine 'kalemşor' yazımı", "Sözcüğün doğru imlası 'ö' ile değil 'o' ile 'kalemşor'dur.", ('kalemşor',)),
    ('dy_gr_merak_i_mucibim', 'grammar', 'merak-ı\\s+mucip|merak-?[ıi]\\s+mucibim', "Yanlış tamlama; 'mucib-i merak' veya 'merakı mucip' kullanın.", "'Mucip' (gerektiren) sözcüğüyle Farsça tamlama 'mucib-i merak' veya Türkçeleşmiş kalıpla 'merakı mucip' kurulur; 'merak-ı mucibim' veya 'merak-ı mucip' biçiminde ters tamlama kurulmaz.", ('mucib-i merak', 'merakı mucip')),
    ('dy_st_canina_ot_tikamak', 'style', 'can(?:ıma|ına|ımıza|ınıza|larına)\\s+ot\\s+tıka[a-zçğıöşü]*', "Deyimin doğrusu 'çanına ot tıkamak'tır.", "'Sesini çıkaramayacak duruma düşürmek' anlamındaki deyimin doğrusu 'canına ot tıkamak' değil, 'çanına ot tıkamak'tır.", ('çanına ot tıkamak',)),
    ('dy_gr_guzeller_guzelleri', 'grammar', 'güzeller\\s+güzelleri[a-zçğıöşü]*', "Kalıp ifadeye çoğul eki getirmeyin; 'güzeller güzeli' kullanın.", "'Güzeller güzeli' gibi üstünlük bildiren kalıp ifadeye doğrudan çoğul eki getirilmez; çoğul anlam için sayı sıfatıyla birlikte tekil bırakılır ('Güzeller güzeli iki kedi').", ('güzeller güzeli',)),
    ('dy_st_insan_tane', 'style', '(?:\\d+|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|kaç)\\s+tane\\s+(?:kişi(?:y[ei]|d[ae]n?|ler[a-zçğıöşü]*)?|(?:insan|adam|kadın|kız|oğlan|çocuk|bebek|öğrenci|öğretmen|doktor|hemşire|asker|polis|memur|işçi|rektör|profesör|bakan|milletvekili|oyuncu|yazar|şair|arkadaş|genç|yaşlı)(?:(?:l[ae]r[a-zçğıöşü]*|l[ae]|y?[aeıiuü]|d[ae]n?|t[ae]n?|n[ıiuü]n?)|(?=\\s+(?:var|yok|için|ile|gel|git|gid|ol|bulun|katıl|toplan|çalış|otur|bekle|bekli|kal|yaşa|yaşı)|[.,;!?]|$)))', "İnsanlar için sayıdan sonra 'tane' sözcüğünü kullanmayın.", "İnsanlardan söz ederken sayıdan sonra 'tane' sözcüğü kullanılmaz; 'on tane öğrenci' yerine doğrudan 'on öğrenci' veya 'on kişi' denmelidir.", ()),
    ('dy_tdk_sat_viski', 'turkish_word', '(?:(?:bir|iki|üç|dört|beş|\\d+)\\s+şat\\s+(?:viski|tekila|votka|cin|rom|likör|konyak|espresso|kahve|içki|at[a-zçğıöşü]*|iç[a-zçğıöşü]*)|şat\\s+(?:viski|tekila|votka|cin|rom|likör|konyak|espresso|bardak|bardağı))', "'Şat' yerine 'tek' veya 'bir ölçü' kullanın.", "İngilizce 'shot' sözcüğünü okunduğu gibi 'şat' biçiminde yazmak yanlıştır; Türkçe karşılığı olan 'tek' veya 'bir ölçü' kullanılmalıdır.", ()),
    ('dy_st_muhtac_i_himmet_dede', 'style', 'kendisi\\s+himmete\\s+muhta[cç]\\s+bir\\s+dede', "Kalıplaşmış sözün doğrusu 'kendisi muhtac-ı himmet bir dede'dir.", "Kalıplaşmış özdeyiş alıntılanırken söz dizimi bozulmamalıdır; dizenin doğrusu 'Kendisi muhtac-ı himmet bir dede, nerde kaldı gayriye himmet ede'dir.", ('kendisi muhtac-ı himmet bir dede',)),
    ('dy_gr_sayilar_bitisik', 'grammar', '(?:on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan)(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)(?:[ıiuü]?nc[ıiuü]|l[ae]r)?(?:[ıiuü]nd[ae]n?|d[ae]n?|t[ae]n?|y[ae]|[ae]|[yıiuü]|[ns][ıiuü]n?)?', 'Birden fazla kelimeden oluşan sayılar ayrı yazılır.', "Ticari belgelerdeki para tutarları dışında birden fazla kelimeden oluşan sayılar ayrı yazılır (ör. 'on üç', 'yirmi beş').", ()),
    ('dy_tdk_iskelet_anahtar', 'turkish_word', '[ii]skelet\\s+anahtar[a-zçğıöşü]*', "'İskelet anahtar' yerine 'maymuncuk' kullanın.", "İngilizce 'skeleton key' ifadesinin birebir çevirisi olan 'iskelet anahtar' yerine Türkçedeki gerçek karşılığı 'maymuncuk' kullanılmalıdır.", ('maymuncuk',)),
    ('dy_tw_farzimuhal', 'turkish_word', 'farz-?[ıi]\\s*mahal[a-zçğıöşüâîû]*', '"farzı mahal" yerine "farzımuhal" yazılmalıdır.', '"Mahal" yer anlamına gelir; "olamaz, imkânsız" anlamındaki "muhal" sözcüğüyle kurulan deyiş bitişik olarak "farzımuhal" biçiminde yazılır.', ('farzımuhal',)),
    ('dy_st_yakilan_kulleri', 'style', 'yakılan\\s+küller(?:i(?:n[ei]|nd[ae]n?|nin)?)?', "Sıfatı doğru ögeye bağlayın ('yakılan [kişinin] külleri').", "Kül yakılmaz, ceset yakılır; sıfatın yanlış yere konmasıyla 'yakılan külleri' demek mantık ve anlatım hatasıdır ('yakılan merhumun külleri' denmelidir).", ()),
    ('dy_gr_acul_yazim', 'grammar', '[ââ]cul[a-zçğıöşü]*', "'Âcul' yanlıştır; anlamına göre 'âcil' veya 'acûl' kullanın.", "'Acele, çabuk' anlamındaki sözcük 'âcil', 'aceleci, tez canlı' anlamındaki sözcük ise 'acûl'dur; ikisinin karıştırılmasıyla oluşan 'âcul' biçimi yanlıştır.", ('âcil', 'acûl')),
    ('dy_pl_degerleme_ekspertiz', 'pleonasm', 'değerleme\\s+ekspertiz[a-zçğıöşü]*', "'Değerleme' ve 'ekspertiz' aynı anlamdadır; yalnızca birini kullanın.", "'Değerleme' ve 'ekspertiz' aynı anlama gelen sözcüklerdir; 'Değerleme Ekspertiz' biçiminde yan yana kullanılmaları gereksiz tekrardır.", ('değerleme', 'ekspertiz')),
    ('dy_tdk_trans_dilim', 'turkish_word', 'tranş(?=\\s+(?:limon|portakal|ekmek|et|balık|somon|peynir|domates|pasta|kek|kavun|karpuz)\\b)', "'Tranş' yerine 'dilim' kullanın.", "Yiyecek ve içecek dilimlerinden söz ederken Fransızca 'tranş' yerine Türkçe 'dilim' sözcüğü kullanılmalıdır.", ('dilim',)),
    ('dy_tdk_leau_sans_gaz', 'turkish_word', "l['’]eau\\s+sans\\s+gaz", "'Gazsız maden suyu' (veya 'L'eau minérale sans gaz') kullanın.", "Türkçe metinde gereksiz yabancı ifade kullanılmamalı, Fransızcada da eksik olan 'L'eau sans gaz' yerine 'gazsız maden suyu' (veya Fransızcası 'L'eau minérale sans gaz') kullanılmalıdır.", ('gazsız maden suyu', "L'eau minérale sans gaz")),
    ('dy_gr_haakim_yazim', 'grammar', 'haakim[a-zçğıöşü]*', "'Haakim' yazımı yanlıştır; 'hâkim' veya 'hakim' yazın.", "Uzun ünlüyü göstermek için iki 'a' ile 'haakim' biçiminde yazmak yanlıştır; yargıç anlamında 'hâkim', bilge anlamında 'hakim' yazılır.", ('hâkim', 'hakim')),
    ('dy_gr_hirsiz_zanlisi', 'grammar', '(?:hırsız|cani)\\s+(?:zanlısı|zanlıları|sanığı|sanıkları)[a-zçğıöşü]*', "'Hırsızlık zanlısı/sanığı' veya 'cinayet zanlısı/sanığı' kullanın.", "Suçla ilgili belirtisiz isim tamlamalarında ilk sözcük faili ('hırsız', 'cani') değil, suçu belirten isim ('hırsızlık', 'cinayet') olmalıdır.", ()),
    ('dy_tr_laboratuar_laboratuvar', 'grammar', '(?:laboratuar|konservatuar|trotuar|repertuar|pisuar)[a-zçğıöşüâîû]*', "Ünlü arasına 'v' getirilmelidir ('laboratuvar', 'konservatuvar', 'trotuvar', 'repertuvar', 'pisuvar').", "Fransızcadaki 'oi' ikilemesinin geçtiği bu sözcüklerde iki ünlü arasına 'v' ünsüzü getirilerek 'laboratuvar', 'konservatuvar', 'trotuvar', 'repertuvar', 'pisuvar' şeklinde yazılır.", ('laboratuvar', 'konservatuvar', 'trotuvar', 'repertuvar', 'pisuvar')),
    ('dy_st_onunde_sonunda', 'style', 'önünde\\s+sonunda', "'Eninde sonunda' kullanın.", "Günümüz Türkçesinde yaygın ve doğru kabul edilen deyim biçimi 'önünde sonunda' değil, 'eninde sonunda'dır.", ('eninde sonunda',)),
    ('dy_st_bes_asagi_bes_yukari', 'style', 'beş\\s+aşağı\\s+beş\\s+yukarı', "Doğru deyim 'üç aşağı beş yukarı'dır.", "Yerleşmiş doğru deyim biçimi 'beş aşağı beş yukarı' değil, 'üç aşağı beş yukarı'dır.", ('üç aşağı beş yukarı',)),
    ('dy_st_sebilhane_surahisi', 'style', 'sebilhane\\s+sürahisi\\s+gibi', "Doğru deyim 'sebilhane bardakları gibi'dir.", "Sebilhanelerde su ikramı yan yana dizili bardaklarla yapıldığından deyimin doğrusu 'sebilhane sürahisi gibi' değil, 'sebilhane bardakları gibi'dir.", ('sebilhane bardakları gibi',)),
    ('dy_st_kor_gozum_parmagima', 'style', 'kör\\s+gözüm\\s+parmağıma', "Doğru deyim 'kör kör parmağım gözüne'dir.", "Bir şeyin göze batacak kadar ortada olduğunu anlatan deyimin doğrusu 'kör gözüm parmağıma' değil, 'kör kör parmağım gözüne'dir.", ('kör kör parmağım gözüne',)),
    ('dy_gr_ticarisi', 'grammar', 'ticarisi(?:n[ei]|nin|nd[ae]n?)?', "'Ticarisi' yerine 'ticari aracı' kullanın.", "'Ticari araç' tamlamasındaki ad düşürülüp sıfat adlaştırılarak 'ticarisi' biçiminde kullanılmamalı, 'ticari aracı' denmelidir.", ('ticari aracı',)),
    ('dy_gr_talibanlar', 'grammar', 'talibanlar[a-zçğıöşü]*', "'Taliban' zaten çoğuldur; 'Talibanlar' demeyin.", "'Taliban' zaten çoğul bir ad ('talebeler') olduğu için sonuna yeniden '-lar' çoğul eki getirilerek 'Talibanlar' denmemelidir.", ('Taliban',)),
    ('dy_gr_harekat_sapka', 'grammar', 'harekat(?:[ıi](?:n[aeıi]|nd[ae]n?)?|l[ae]r[a-zçğıöşü]*)?', "Düzeltme işaretiyle 'harekât' yazın.", "'Askerî faaliyet' anlamındaki sözcük düzeltme işaretiyle 'harekât' biçiminde yazılmalıdır ('harekat' yazımı yanlıştır).", ('harekât',)),
    ('dy_gr_gozardi_bitisik', 'grammar', 'gözardı', "'Göz ardı' ayrı yazılır.", "'Göz ardı' deyimi her zaman ayrı yazılır ('gözardı' yazımı yanlıştır).", ('göz ardı',)),
    ('dy_st_yuzde_yuzden_fazla_indirim', 'style', 'yüzde\\s+(?:10[1-9]|1[1-9]\\d|[2-9]\\d{2,})\\s+(?:oranında\\s+)?indirim[a-zçğıöşü]*', "Yüzde 100'den fazla indirim mantıksal olarak mümkün değildir.", "Bir fiyatta yüzde 100'den fazla indirim yapılması matematiksel ve mantıksal olarak imkânsızdır.", ()),
    ('dy_gr_sac_ayagi', 'grammar', 'saç\\s*ayağ[ıi][a-zçğıöşü]*', "Doğru yazımı 'sacayağı'dır.", "Sözcüğün doğru yazımı ayrı ve 'ç' ile 'saç ayağı' değil, bitişik ve 'c' ile 'sacayağı'dır.", ('sacayağı',)),
    ('dy_pl_talipli', 'pleonasm', 'talipli(?:si(?:n[ei]|nin)?|ler[a-zçğıöşü]*)?', "'Talipli' yerine 'talip' kullanın.", "'Talip' zaten 'istekli, arayan' anlamına geldiği için sonuna '-li' eki getirilerek 'talipli' biçiminde kullanılması hatalı ve gereksizdir.", ('talip',)),
    ('dy_gr_attila_ilhan', 'grammar', 'at(?:illa|tila|illâ)\\s+[ii]lhan', "Doğru yazım 'Attilâ İlhan'dır.", "Şair ve yazarın adı iki 't', tek 'l' ve düzeltme işaretiyle 'Attilâ İlhan' biçiminde yazılmalıdır.", ('Attilâ İlhan',)),
    ('dy_tevazu_kaynastirma', 'grammar', 'tevazusu(?:n(?:[au]|d[ae]n?|un)|yla)?|tevazuy[au]', '‘tevazuu’ (ünlüyle biten ‘tevazu’)', '‘Tevazu’ ünlüyle biter; ancak Arapça kökenli bu sözcüğün iyelik çekimi ‘tevazusu’ değil ‘tevazuu’, belirtme/yönelme hâli ‘tevazuu / tevazua’dır.', ('tevazuu', 'tevazuuna')),
    ('dy_gr_mevzusu', 'grammar', 'mevzusu(?:n[aeu]|nda|ndan|nun|yla)?', "'Mevzusu' yerine 'mevzuu' veya 'konusu' kullanın", "'Mevzu' sözcüğüne 3. tekil kişi iyelik eki 'mevzusu' şeklinde değil 'mevzuu' biçiminde getirilir; ayrıca çoğu bağlamda Türkçe 'konusu' sözcüğü daha uygundur.", ('mevzuu', 'konusu')),
    ('dy_gr_emir_kipi_icin', 'grammar', '(?!elmasın\\b|temasın\\b|kümesin\\b)[a-zçğıöşü]{2,}m[ae]s[ıi]n\\s+için|(?:ol|kal|gel|git|yap|et|bil|gör|duy|al|ver|bak|bul)s[ıiuü]n\\s+için', "Emir kipinden sonra 'için' değil 'diye' (veya '-ması için') kullanın.", "Emir veya istek kipindeki fiilden sonra doğrudan 'için' edatı getirilmez; '...üzülmesin diye' veya '...üzülmemesi için' yapısı kullanılmalıdır.", ()),
    ('dy_gr_asermek_yonelmeli', 'grammar', '(?:bir\\s+şey(?:ler)?|dondurma|çilek|erik|turşu|karpuz|kavun|vişne|kiraz|limon|elma|portakal|çikolata|tatlı|ekşi|kebap|baklava)\\s+aşer[a-zçğıöşü]*', "'Aşermek' fiili yönelme durumu (-a/-e) ile kullanılır.", "'Aşermek' fiili belirtisiz nesne ('bir şey aşermek', 'dondurma aşermek') değil, yönelme durumu ekiyle dolaylı tümleç ('bir şeye aşermek', 'dondurmaya aşermek') alır.", ()),
    ('dy_gr_ayni_vs_aynii', 'grammar', 'ayni(?=\\s+(?:şekilde|biçimde|zamanda|anda|yerde|gün|tarihte|yaşta|kişi|durum|konu|fikir|düşünce|görüş|doğrultu|oran|derece|kapsam|amaç|sebep|neden|sonuç|anlam|şey))', "'Farksız, özdeş' anlamında 'aynı' yazın.", "'Farksız, özdeş' anlamındaki sözcük 'aynı'dır; 'ayni' ('aynî') ise 'para olarak değil madde olarak verilen' anlamına gelir ve bu bağlamlarda kullanılmaz.", ('aynı',)),
    ('dy_idiom_boyle_basa_boyle_tiras', 'grammar', 'böyle\\s+başa\\s+böyle\\s+tarak', 'Deyimin doğrusu: Böyle başa böyle tıraş', 'Deyimin aslı ve doğru biçimi "Böyle başa böyle tarak" değil, "Böyle başa böyle tıraş"tır.', ('böyle başa böyle tıraş',)),
    ('dy_sp_herkil', 'grammar', 'helkir[a-zçğıöşü]*', 'Yazım yanlışı: herkil', '"Erzak ambarı" anlamındaki sözcüğün doğru yazımı "helkir" değil "herkil"dir.', ('herkil',)),
    ('dy_tdk_workshop', 'turkish_word', "workshop(?:'?(?:lar[ıa]?|u|a|ta|tan|un))?", 'Yabancı sözcük yerine "çalıştay" önerilir', 'Yabancı kökenli "workshop" sözcüğü yerine Türkçede türetilmiş "çalıştay" sözcüğü tercih edilmelidir.', ('çalıştay',)),
    ('dy_col_kemik_erimesi_yapmak', 'style', 'kemik\\s+erimesi\\s+yap(?:ıyor|ar|tı|mış|mıyor|maz|madı|mamış|abilir|makta)[a-zçğıöşü]*', '"yapmak" yerine "sebep olmak / yol açmak" kullanın', 'Hastalık veya olumsuz bir durumun ortaya çıkması anlatılırken "yapmak" fiili yerine "sebep olmak" veya "yol açmak" ifadeleri tercih edilmelidir.', ('kemik erimesine yol açıyor', 'kemik erimesine sebep oluyor')),
    ('dy_tr_defakto', 'turkish_word', "defakto(?:'?[a-zçğıöşü]+)?", '"defakto" yerine "fiilen / fiilî / de facto" kullanın', '"Defakto" yazımı yanlıştır; Türkçede "fiilen / fiilî / edimsel" karşılıkları veya Latince özgün "de facto" biçimi kullanılmalıdır.', ('fiilen', 'fiilî', 'de facto')),
    ('dy_gr_duhul_olmak', 'grammar', 'duhul\\s+ol(?:du[a-zçğıöşü]*|uyor[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|mak?|ma[a-zçğıöşü]*|up|an|sa[a-zçğıöşü]*)', '"duhul olmak" yerine "dahil olmak / girmek" kullanın', '"Duhul" sözcüğü "olmak" yardımcı fiiliyle birleştirilerek "duhul olmak" biçiminde kullanılmaz; "dahil olmak" veya "girmek" kullanılmalıdır.', ('dahil ol', 'gir')),
    ('dy_tr_etkinlik_gercek', 'style', '(?:imza\\s+günü(?:nü|müzü)?|tören(?:i|ler[ia]?)?|konser(?:i|ler[ia]?)?|festival(?:i|ler[ia]?)?)\\s+gerçekleştir[a-zçğıöşü]*', '"gerçekleştirmek" yerine "düzenlemek / yapmak" kullanın', '"Gerçekleştirmek" fiili hayal veya tasarıyı gerçeğe dönüştürmek anlamındadır; etkinlik, tören, konser veya imza günü için "yapmak" ya da "düzenlemek" kullanılmalıdır.', ('düzenlemek', 'yapmak')),
    ('dy_nufus_nufuz', 'grammar', 'nüfus\\s+(?:et(?:mek?|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|me[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|er[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|ebil[a-zçğıöşü]*|em[aei][a-zçğıöşü]*|ip|erek|en|il[a-zçğıöşü]*))', '‘nüfuz etmek’ (‘nüfus’ sayım/halktır)', '‘Nüfus’ bir yerde yaşayanların sayısı, ‘nüfuz’ ise içine işleme/etki anlamındadır; doğrusu ‘nüfuz etmek’tir.', ('nüfuz etmek',)),
    ('dy_sp_mustarip_istirap', 'grammar', '(?:muzdari[pb][a-zçğıöşü]*|ızdıra[pb][a-zçğıöşü]*)', 'Doğru yazım: mustarip / ıstırap', 'Güncel yazım kılavuzlarına göre bu sözcüklerin doğru yazımı "muzdarip" ve "ızdırap" değil, "mustarip" ve "ıstırap"tır.', ('mustarip', 'ıstırap')),
    ('dy_sp_kaale_almak', 'grammar', 'kaale(?:\\s+(?:bile|dahi))?\\s+al(?:mak|m[ıi]yor[a-zçğıöşü]*|m[aı]d[ıi][a-zçğıöşü]*|maz[a-zçğıöşü]*|m[ıi]ş[a-zçğıöşü]*|mam[a-zçğıöşü]*|ma(?:y[a-zçğıöşü]*)?|d[ıi][a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ır[a-zçğıöşü]*|s[ıi]n[a-zçğıöşü]*|alım|ın[a-zçğıöşü]*|ıp|arak)', "'Kaale almak' değil 'kale almak' yazılır", "Deyim çift 'a' ile 'kaale almak' değil, tek 'a' ile 'kale almak' biçiminde yazılır.", ('kale almak', 'kale almayalım')),
    ('dy_gr_her_ne_kadar_olursa_olsun', 'grammar', 'her\\s+ne\\s+kadar\\s+(?:(?!\\b(?:da|de|ne|olsa|olursa)\\b)[a-zçğıöşü0-9]+\\s+){1,5}olursa\\s+olsun', '"Her ne kadar ... olsa da" yapısını kullanın', '"Her ne kadar" bağlacı "... olursa olsun" ile değil "... olsa da" veya "... idiyse de" yapısıyla bağlanmalıdır ("... olursa olsun" kalıbı "ne kadar ... olursa olsun" yapısıyla kullanılır).', ('her ne kadar ... olsa da',)),
    ('dy_cok_varos_yer', 'style', 'çok\\s+varoş\\s+(?:bir\\s+)?(?:yer(?:ler)?|mahalle(?:ler)?|semt(?:ler)?|bölge(?:ler)?)[a-zçğıöşü]*', '‘varoş’ sıfat olarak derecelendirilmez', '‘Varoş’ kent dışı kenar mahalle anlamına gelen bir addır; ‘çok varoş bir semt’ gibi derecelendirmeli sıfat kullanımı yerindedir sayılmaz.', ('varoşlar', 'kenar mahalle')),
    ('dy_idiom_almadan_vermek', 'grammar', "vermeden\\s+almak\\s+allah['’]?a\\s+mahsustur", "Atasözünün doğrusu: Almadan vermek Allah'a mahsustur", 'Atasözünün doğru biçimi "Vermeden almak Allah\'a mahsustur" değil, "Almadan vermek Allah\'a mahsustur"dur.', ("Almadan vermek Allah'a mahsustur",)),
    ('dy_ikametgah_sapka', 'grammar', '(?:ikâmet[a-zçğıöşüâîû]*|ikametgah[a-zçğıöşüâîû]*|işâret[a-zçğıöşü]*|gâile[a-zçğıöşü]*|ikâme[a-zçğıöşü]*)', 'Düzeltme işareti (^) hatası', '‘İkamet, işaret, gaile, ikame’ sözcüklerinde ‘a’ üzerinde düzeltme işareti bulunmaz; ‘ikametgâh’ ise yalnızca ‘gâh’ hecesinde şapka alır (TDK).', ('ikametgâh', 'ikamet', 'işaret', 'gaile')),
    ('dy_conf_mahsurlu', 'grammar', 'mahsurlu[a-zçğıöşü]*', 'Sözcük yanlışı: mahzurlu', '"Sakıncalı" anlamında kullanılmak istendiğinde "kuşatılmış" anlamına gelen "mahsur"dan "mahsurlu" değil, "sakınca" anlamına gelen "mahzur"dan "mahzurlu" yazılmalıdır.', ('mahzurlu',)),
    ('dy_idiom_insaf_cekmek', 'grammar', 'insaf\\s+çek[a-zçğıöşü]*', 'Yanlış deyim: "insaf etmek / insafa gelmek" kullanın', 'Türkçede "insaf çekmek" diye bir deyim yoktur; yerine "insaf etmek" veya "insafa gelmek" deyimleri kullanılmalıdır.', ('insaf etmek', 'insafa gelmek')),
    ('dy_idiom_ismiyle_musemma', 'grammar', 'isminle\\s+müsemma', 'Doğru kalıp: ismiyle müsemma', 'Yerleşik deyişler değiştirilmemelidir; "adına yakışan" anlamındaki kalıbın doğru biçimi "isminle müsemma" değil "ismiyle müsemma"dır.', ('ismiyle müsemma',)),
    ('dy_sp_vakaa', 'grammar', 'vakaa[a-zçğıöşü]*', 'Yazım yanlışı: vaka / vakıa', '"Olay" anlamındaki sözcük "vakaa" değil "vaka" (veya "vak\'a"), "olgu" anlamındaki sözcük ise "vakıa" biçiminde yazılır.', ('vaka', 'vakıa')),
    ('dy_sp_ogulun_unlu_dusmesi', 'grammar', '(?:(?:üvey|tek|ilk|küçük|büyük)\\s+oğul(?:un|unu|una)|oğul(?:un|unu|una)\\s+(?:babası|annesi|ailesi|evliliği|eğitimi|adı|yaşı|yolculuğu))', 'Ünlü düşmesi yanlışı: oğlun / oğlunu / oğluna', '"Evlat/erkek çocuk" anlamındaki "oğul" sözcüğü ünlüyle başlayan ek aldığında orta hecedeki dar ünlü düşer ve "oğlun/oğlunu/oğluna" biçiminde yazılır.', ('oğlun', 'oğlunu', 'oğluna')),
    ('dy_st_giris_yapmak', 'style', '(?:soğuk\\s+hava|sıcak\\s+hava|yağış(?:lı\\s+hava)?|kar|fırtına)(?:\\s+ve\\s+[a-zçğıöşü]+)?\\s+(?:yurda|ülkeye|bölgeye)?\\s*giriş\\s+yap[a-zçğıöşü]*', '"giriş yapmak" yerine "girmek" kullanın', 'Hava olayları anlatılırken "... yurda giriş yapıyor" gibi gereksiz yardımcı fiil yapısı yerine doğrudan "giriyor" denmelidir.', ('giriyor', 'girecek')),
    ('dy_col_ansiklopedi_maddesi', 'style', 'ansiklopedi\\s+makale(?:si[a-zçğıöşü]*|leri[a-zçğıöşü]*)', 'Doğru adlandırma: ansiklopedi maddesi', '"Makale" gazete ve dergilerdeki bağımsız yazılar için kullanılır; ansiklopedilerdeki başlık ve açıklamaların adı "ansiklopedi makalesi" değil "ansiklopedi maddesi"dir.', ('ansiklopedi maddesi',)),
    ('dy_sp_lakerda', 'grammar', 'lekarda[a-zçğıöşü]*', 'Yazım yanlışı: lakerda', 'Yunancadan geçen bu sözcüğün doğru yazımı "lekarda" değil "lakerda"dır.', ('lakerda',)),
    ('dy_sp_psikopatik', 'grammar', 'psikopatik[a-zçğıöşü]*', '"psikopatik" yerine "psikopat / psikopatolojik" kullanın', 'Türkçe sözlüklerde "psikopatik" diye bir sıfat yoktur; bağlama göre "psikopat" veya "psikopatolojik" sözcükleri kullanılmalıdır.', ('psikopatolojik', 'psikopat')),
    ('dy_idiom_hik_demis_burnundan_dusmus', 'grammar', 'mıh\\s+demiş\\s+burnundan\\s+düş[a-zçğıöşü]*', 'Deyimin doğrusu: hık demiş burnundan düşmüş', 'Aşırı benzerliği anlatan deyimin doğru biçimi "Mıh demiş burnundan düşmüş" değil, "Hık (veya hıh) demiş burnundan düşmüş"tür.', ('hık demiş burnundan düşmüş', 'hıh demiş burnundan düşmüş')),
    ('dy_pl_dunyayi_devrialem', 'pleonasm', 'dünyayı\\s+devr-?i\\s*[aâ]lem(?:\\s+e(?:t[a-zçğıöşü]*|d[a-zçğıöşü]*))?', 'Anlatım bozukluğu: "devriâlem yapmak" kullanın', '"Devriâlem" zaten "dünya turu, dünyayı dolaşma" anlamına geldiğinden "dünyayı devriâlem" ifadesi gereksiz sözcük tekrarlıdır; "devriâlem yapmak" kullanılmalıdır.', ('devriâlem yapmak',)),
    ('dy_sp_cubbe', 'grammar', 'cüppe[a-zçğıöşü]*', 'Yazım yanlışı: cübbe / cübbeli', 'TDK Yazım Kılavuzu\'nda sözcüğün esas ve doğru yazımı "cüppe/cüppeli" değil, "cübbe/cübbeli"dir.', ('cübbe', 'cübbeli')),
    ('dy_idiom_rahle_i_tedris', 'grammar', 'rahle-?i\\s+(?:tedrisat[a-zçğıöşü]*|tedris\\s+ver[a-zçğıöşü]*)', 'Deyimin doğrusu: rahle-i tedrisinden geçmek', 'Deyimin doğru biçimi "rahle-i tedrisatından geçmek" veya "rahle-i tedris vermek" değil, "rahle-i tedrisinden geçmek" ya da "rahle-i tedrisinde yetişmek"tir.', ('rahle-i tedrisinden geçmek', 'rahle-i tedrisinde yetişmek')),
    ('dy_idiom_igne_atsan_yere_dusmez', 'grammar', 'iğne\\s+düşse\\s+yer\\s+yok', 'Deyimin doğrusu: iğne atsan yere düşmez', 'Kalabalığı anlatan deyimin doğru biçimi "iğne düşse yer yok" değil, "iğne atsan yere düşmez"dir.', ('iğne atsan yere düşmez',)),
    ('dy_tdk_reformator', 'turkish_word', 'reformatör[a-zçğıöşü]*', '"reformatör" yerine "reformcu" kullanın', 'Türkçede yerleşik "reformcu" sözcüğü varken yabancı ekle "reformatör" türetilmesi veya kullanılması gereksizdir.', ('reformcu',)),
    ('dy_pl_hasta_nakil_ambulansi', 'pleonasm', 'hasta\\s+nakil\\s+ambulans[a-zçğıöşü]*', 'Gereksiz sözcük: ‘hasta nakil ambulansı’', 'Ambulans zaten hasta nakil aracıdır; yalnızca "cankurtaran" veya "hasta nakil aracı" denmesi önerilir.', ('cankurtaran', 'hasta nakil aracı')),
    ('dy_sp_ambulans', 'grammar', 'ambülans(?:lar[ıa]?|[ıa]|ta|tan|[ıi]n)?', 'Yazım yanlışı: ‘ambülans’', 'TDK yazımı ‘ambulans’tır; Türkçe karşılık olarak ‘cankurtaran’ veya ‘hasta nakil aracı’ da tercih edilebilir.', ('ambulans', 'cankurtaran', 'hasta nakil aracı')),
    ('dy_tdk_ambulans', 'turkish_word', 'ambulans(?:lar[ıa]?|[ıa]|ta|tan|[ıi]n)?', '"ambulans" yerine "cankurtaran" veya "hasta nakil aracı" önerilir', 'Yabancı kökenli "ambulans" sözcüğü yerine Türkçe "cankurtaran" veya "hasta nakil aracı" kullanılması önerilir.', ('cankurtaran', 'hasta nakil aracı')),
    ('dy_tdk_chat', 'turkish_word', "chat(?:'(?:te(?:ki)?|ten|e|i|le|ler[a-zçğıöşü]*)|\\s+yap[a-zçğıöşü]*)", '"chat" yerine "sohbet" kullanın', 'Yabancı sözcüğe özgün İngilizce yazımıyla Türkçe ek getirilmesi ("Chat\'teki", "chat yapmak") yanlıştır; Türkçe "sohbet" sözcüğü kullanılmalıdır.', ('sohbet',)),
    ('dy_st_tahrikkar', 'style', 'tahrikk[aâ]r[a-zçğıöşü]*', '"tahrikkâr" yerine "kışkırtıcı / tahrik edici" kullanın', 'Arapça kökenli "tahrik" sözcüğüne Farsça "-kâr" eki getirilerek türetilen "tahrikkâr" yerine Türkçe "kışkırtıcı" veya "tahrik edici" kullanılmalıdır.', ('kışkırtıcı', 'tahrik edici')),
    ('dy_col_ses_kirliligi', 'style', 'gürültü\\s+kirliliğ[a-zçğıöşü]*', '"gürültü kirliliği" yerine "ses kirliliği" önerilir', 'Kirlenen şey "gürültü" değil "ses" olduğundan "gürültü kirliliği" yerine "ses kirliliği" denmesi daha doğrudur.', ('ses kirliliği',)),
    ('dy_sp_bire_bir', 'grammar', 'birebir\\s+(?:aynı|örtüş[a-zçğıöşü]*|eşleş[a-zçğıöşü]*|görüş[a-zçğıöşü]*|konuş[a-zçğıöşü]*|gözlemle[a-zçğıöşü]*|tanık|tercüme|çeviri|kopya|benze[a-zçğıöşü]*|yaşa[a-zçğıöşü]*|eğitim|ders|mücadele)', 'Bu anlamda ayrı yazılır: bire bir', '"Etkisi kesin, çok iyi gelen" anlamında bitişik ("birebir"), "aynı, tıpkı, yüz yüze, doğrudan" anlamında ise ayrı ("bire bir") yazılır.', ('bire bir',)),
    ('dy_col_doktor_ithali', 'style', '(?:(?:doktor|hekim)\\s+ithal(?:i(?:n[ei]|yle)?)?|ithal\\s+(?:doktor|hekim)(?:l[ae]r[ıie]?|[ıiaeu])?)', '"doktor ithali" yerine "yabancı hekim çalıştırma" kullanın', '"İthal etmek" ticari mallar için kullanılır; hekimler ve insanlar için "doktor ithali / ithal doktor" yerine "yabancı hekim getirme/çalıştırma" denmelidir.', ('yabancı hekim çalıştırma', 'yabancı hekim getirme')),
    ('dy_wr_vaz_vaaz_etmek', 'turkish_word', '(?:vaz\\s+(?:et|ed)[a-zçğıöşü]*|vaz[ıa]\\s+dinle[a-zçğıöşü]*)', "'Vaz' değil, 'vaaz etmek' veya bitişik 'vazetmek' yazılmalıdır.", "'Vazetmek' (koymak) bitişik yazılır; 'dinî öğüt vermek' anlamındaki ifade ise iki 'a' ile 'vaaz etmek' biçiminde yazılır. 'Vaz' biçiminde ayrı veya tek 'a' ile yazılması yanlıştır.", ('vaaz etmek', 'vazetmek')),
    ('dy_sty_nazara_vermek', 'style', 'nazara\\s+ver[a-zçğıöşü]*', "'Nazara vermek' yerleşik bir deyim değildir.", "'Nazara vermek' Türkçede ve sözlüklerde yer almayan bozuk/uydurma bir deyimdir; bağlama göre 'göz önüne almak', 'dikkate sunmak' veya 'nazarıdikkate almak' kullanılabilir.", ('dikkate sunmak', 'göz önüne almak')),
    ('dy_gr_kisir_haline_getirmek', 'grammar', 'kısır\\s+h[aâ]line\\s+getir[a-zçğıöşü]*', "'Kısır haline getirmek' yerine 'kısırlaştırmak' kullanılmalıdır.", "'Kısır' bir hâl adı değil sıfattır; 'kısır haline getirmek' gibi bozuk bir yapı yerine doğrudan 'kısırlaştırmak' fiili kullanılmalıdır.", ('kısırlaştırmak', 'kısırlaştırmalı')),
    ('dy_typo_vekalet', 'grammar', 'veka{1,2}let', "'Vekalet' değil, düzeltme işaretiyle 'vekâlet' yazılmalıdır.", "'Vekâlet' sözcüğünde ince 'l' sesinden önce gelen 'a' ünlüsü düzeltme işaretiyle 'vekâlet' biçiminde yazılmalıdır.", ('vekâlet',)),
    ('dy_sp_uluslararasi', 'grammar', 'uluslar\\s+arası', "'Uluslar arası' değil, bitişik 'uluslararası' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre 'uluslararası' sözcüğü bitişik yazılır. (Yalnızca 'uluslar arasında' gibi tamlama/bulunma durumlarında ayrı yazılır.)", ('uluslararası',)),
    ('dy_tdk_ombudsman', 'turkish_word', 'ombudsman', "Yabancı 'ombudsman' yerine 'kamu denetçisi' önerilir.", "Yabancı 'ombudsman' sözcüğü yerine TDK'nin önerdiği 'kamu denetçisi' veya basında yaygınlaşan 'okur temsilcisi' karşılıkları kullanılmalıdır.", ('kamu denetçisi', 'okur temsilcisi')),
    ('dy_sp_hukukun_yumusama', 'grammar', 'hukuğ[a-zçğıöşü]*', "'Hukuk' sözcüğünde yumuşama olmaz ('hukukun, hukuku').", "'Hukuk' sözcüğü ünlüyle başlayan bir ek aldığında sonundaki 'k' ünsüzü yumuşamaz; 'hukuğun, hukuğu' değil 'hukukun, hukuku' biçiminde yazılmalıdır.", ('hukukun', 'hukuku', 'hukuka')),
    ('dy_gr_kat_kucuk', 'grammar', '(?:[2-9]|\\d{2,}|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|milyon|milyar)\\s+kat\\s+(?:daha\\s+)?(?:küçük[a-zçğıöşü]*|az)', "'X kat küçük/az' yerine 'X'de biri büyüklüğünde/kadar' kullanılmalıdır.", "Bir büyüklüğün kesrini anlatırken 'X kat küçük/az' ifadesi mantık ve anlatım hatasıdır; 'X'de biri büyüklüğünde / X'de biri kadar' biçiminde ifade edilmelidir.", ('büyüklüğünde', 'kadar')),
    ('dy_sp_pestu', 'grammar', '(?:paştun|peştun)', "'Paştun/Peştun' yerine TDK biçimi olan 'Peştu' önerilir.", "TDK Sözlüğü'nde ve imla kılavuzlarında doğru yazım 'Paştun' veya 'Peştun' değil 'Peştu', dilin adı ise 'Peştuca'dır.", ('Peştu', 'Peştuca')),
    ('dy_sty_korktugumuz_basimiza_yagmak', 'style', 'korktuğ(?:um|un|umuz|unuz|u|ları)\\s+baş(?:ıma|ına|ımıza|ınıza|larına)\\s+yağ[a-zçğıöşü]*', "Deyimin doğrusu 'korktuğumuz başımıza gelmek'tir.", "Deyimin yerleşik biçimi 'korktuğumuz başımıza gelmek'tir; 'korktuğumuz başımıza yağmak' şeklinde bozulması hatalıdır.", ('korktuğumuz başımıza geliyorsa', 'korktuğumuz başımıza geldi')),
    ('dy_sty_hafriyat_dokmek', 'style', "hafriyat(?:'?[ıi])?\\s+dök[a-zçğıöşü]*", "'Hafriyat dökmek' değil, 'hafriyat toprağı dökmek' denmelidir.", "'Hafriyat' toprak değil 'toprağı kazma işi, kazı' anlamına gelir; dökülen şey kazıdan çıkan toprak olduğundan 'hafriyat toprağı dökmek' denmelidir.", ('hafriyat toprağı dökmek',)),
    ('dy_sp_merci_i_taklit', 'grammar', '(?:merc-i\\s+takli[dt]|merci-i\\s+taklid)', "Doğru yazım 'merci-i taklit'tir.", "'Örnek alınacak veya başvurulacak kimse/makam' anlamındaki tamlamanın doğru yazımı 'merc-i taklid' değil, 'merci' sözcüğüyle kurulan 'merci-i taklit'tir.", ('merci-i taklit',)),
    ('dy_tdk_atraktif', 'turkish_word', 'atraktif', "Yabancı 'atraktif' yerine 'çekici' veya 'cazip' kullanılmalıdır.", "Türkçe sözlüklerde yer almayan yabancı 'atraktif' sıfatı yerine 'çekici', 'ilgi çekici' veya 'cazip' sözcükleri kullanılmalıdır.", ('çekici', 'ilgi çekici', 'cazip')),
    ('dy_tdk_onore_etmek', 'turkish_word', "(?:onorasyon[a-zçğıöşü']*|\\bonore\\s+(?:et|ed|ol)[a-zçğıöşü']*)", "'Onore etmek/onorasyon' yerine 'onurlandırmak' kullanılmalıdır.", "Türkçe sözlüklerde yer almayan 'onorasyon' ve 'onore etmek' ifadeleri yerine yerleşik 'onurlandırmak' veya 'onurlandırılmak' fiilleri kullanılmalıdır.", ('onurlandırmak', 'onurlandırılmak')),
    ('dy_sty_birinci_geleneksel', 'style', "(?:1\\.|birinci)\\s+geleneksel(?=\\s+(?:[a-zçğıöşüâîû']+\\s+){0,3}(?:şenli|festival|turnuva|zirve|buluşma|yarışma|fuar|kongre|kermes|etkinli))", "İlk kez düzenlenen etkinlik için '1. Geleneksel' denmesi çelişkilidir.", "İlk kez düzenlenen bir etkinlik henüz gelenekleşmemiş olduğu için '1.' (birinci) ile 'geleneksel' sözcüklerinin yan yana kullanılması anlam çelişkisi yaratır.", ('1.',)),
    ('dy_sp_mureccah', 'grammar', 'mürecceh[a-zçğıöşü]*', "'Mürecceh' değil, 'müreccah' yazılmalıdır.", "'Tercih edilen, yeğlenen' anlamındaki sözcüğün doğru yazımı 'mürecceh' değil, 'müreccah'tır.", ('müreccah',)),
    ('dy_tdk_konsensus', 'turkish_word', 'konsensüs[a-zçğıöşü]*', "Yabancı sözcük: 'konsensüs' yerine 'uzlaşma/mutabakat' kullanın", "Yabancı kökenli 'konsensüs' sözcüğü yerine Türkçe 'uzlaşma', 'mutabakat' veya 'fikir birliği' sözcüklerini kullanın.", ('uzlaşma', 'mutabakat', 'fikir birliği')),
    ('dy_sp_musebbip', 'grammar', "müessi[bp][a-zçğıöşü']*", "'Müessib/müessip' değil, 'müsebbip' yazılmalıdır.", "'Bir şeyin olmasına sebep olan, sorumlu' anlamındaki sözcüğün doğru yazımı 'müessib/müessip' değil, 'müsebbip'tir.", ('müsebbip',)),
    ('dy_sp_fax_faks', 'grammar', 'fax', "'Fax' değil, Türkçe imlaya uygun olarak 'faks' yazılmalıdır.", "Sözcük Türkçede okunduğu biçimiyle 'faks' olarak yazılır; yabancı 'fax' yazımı kullanılmamalıdır.", ('faks',)),
    ('dy_sp_artirmak', 'grammar', 'arttır[a-zçğıöşü]*', "'Arttırmak' değil, tek 't' ile 'artırmak' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre sözcüğün doğru yazımı çift 't' ile 'arttırmak' değil, tek 't' ile 'artırmak'tır.", ('artırmak',)),
    ('dy_tdk_oportunist', 'turkish_word', 'oportünist', "Yabancı 'oportünist' yerine 'fırsatçı' önerilir.", "Yabancı 'oportünist' sözcüğü yerine Türkçede yerleşik 'fırsatçı' veya 'eyyamcı' karşılıkları kullanılmalıdır.", ('fırsatçı', 'eyyamcı')),
    ('dy_gr_umut_etmek', 'grammar', 'um[uû]t\\s+(?:et(?:mek|ti[kğmn]?|miş|se[kn]?|sin|meli|m(?:ey[ae]|i[oy])[a-zçğıöşüâîû]*|me[sz]?)|ed(?:iyor|er|ecek|eceğ|ebil|em[ei]|en|ip|elim|il[a-zçğıöşüâîû]*))[a-zçğıöşüâîû]*', "'Umut etmek' yerine 'ummak' veya 'ümit etmek' kullanın", "Türkçe 'umut' sözcüğü yardımcı fiille 'umut etmek' biçiminde kullanılmaz; yerine 'ummak' veya 'ümit etmek' denmelidir.", ('ummak', 'ümit etmek')),
    ('dy_gr_dilek_ederim', 'grammar', 'dilek\\s+(?:ederim|ederiz|ediyorum|ediyoruz|etmek|ettim|ettik)', "'Dilek ederim' yerine 'dilerim' veya 'rica ederim' kullanılmalıdır.", "Türkçe 'dilek' isim kökü 'etmek' yardımcı fiiliyle 'dilek ederim' biçiminde kullanılmaz; doğrudan 'dilerim' (veya 'rica ederim') denir.", ('dilerim', 'rica ederim')),
    ('dy_gr_tcmb_adi', 'grammar', 'türkiye\\s+cumhuriyeti(?=\\s+merkez\\s+bankas)', "Doğru ad 'Türkiye Cumhuriyet Merkez Bankası'dır.", "Bankanın resmî ve doğru adı 'Türkiye Cumhuriyeti Merkez Bankası' değil, 'Türkiye Cumhuriyet Merkez Bankası'dır.", ('Türkiye Cumhuriyet',)),
    ('dy_zat_i_devletleri', 'grammar', '(?:zatı\\s+devlet[a-zçğıöşü]*|zat-ı\\s+devletl[üi][a-zçğıöşü]*)', '‘zat-ı devletleri’', 'Deyimin doğru biçimi ‘zat-ı devletleri’ veya ‘devletlû’dur (‘zat-ı devletlileri’ değil).', ('zat-ı devletleri',)),
    ('dy_tr_dunya_sigarasiz_gunu', 'turkish_word', 'dünya\\s+sigarasız\\s+günü', "'Dünya Sigarasız Günü' yerine 'Sigarasız Bir Dünya Günü' denmelidir.", "İngilizceden sözcüğü sözcüğüne çeviriyle kurulan 'Dünya Sigarasız Günü' tamlaması Türkçe söz dizimine aykırıdır; doğrusu 'Sigarasız Bir Dünya Günü' olmalıdır.", ('Sigarasız Bir Dünya Günü',)),
    ('dy_wr_zarar_tanzim_tazmin', 'turkish_word', '(?:zarar|hasar|ziyan)(?:lar)?(?:[ıa]|ın|ını|ının)?\\s+tanzim(?:\\s+(?:et|ed)[a-zçğıöşü]*|i)', "Zararın karşılanması anlamında 'tanzim' değil 'tazmin' kullanılır.", "'Tanzim' düzenleme, 'tazmin' ise zararı ödeme anlamına gelir; zarar, hasar veya ziyanın karşılanması söz konusu olduğunda 'tanzim etmek' değil 'tazmin etmek' kullanılmalıdır.", ('tazmin etmek', 'tazmin edilecek', 'tazmini')),
    ('dy_sp_muzir_muzur', 'grammar', 'muz[ui]r(?:l[uü][a-zçğıöşü]*)?', "'Muzur/muzir' değil, 'muzır' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre 'zararlı, yaramaz' anlamındaki sözcüğün doğru yazımı 'muzur' veya 'muzir' değil, 'muzır'dır.", ('muzır', 'muzırlık')),
    ('dy_tdk_email_eposta', 'turkish_word', '(?<!@)e-?mail(?![@.])', "'Email / e-mail' yerine 'e-posta' kullanılmalıdır.", "İngilizce 'email / e-mail' yerine Türkçeye yerleşen 'e-posta' veya 'elektronik posta' karşılıkları kullanılmalıdır.", ('e-posta', 'elektronik posta')),
    ('dy_sty_tuylerim_kalkti', 'style', 'tüyleri(?:m|n|miz|niz)\\s+kalk[a-zçğıöşü]*', "'Tüylerim kalktı' değil, 'tüylerim diken diken oldu' denmelidir.", "Korku, ürperme veya heyecan durumunu ifade eden yerleşik deyim 'tüylerim kalktı' değil, 'tüylerim diken diken oldu'dur.", ('tüylerim diken diken oldu',)),
    ('dy_sty_kil_siklet_diken_diken', 'style', '(?:kıl\\s+sıklet[a-zçğıöşü]*|kıllar(?:ım|ın|ı|ımız|ınız)?\\s+diken\\s+diken\\s+ol[a-zçğıöşü]*)', "Deyimlerde 'kıl' değil yerleşik 'tüy' biçimi kullanılır ('tüy sıklet', 'tüyleri diken diken olmak').", "Deyimler kalıplaşmış biçimleriyle korunur; biyolojik gerekçeyle 'tüy' yerine 'kıl' konulamaz ('tüy sıklet', 'tüyleri diken diken olmak').", ('tüy sıklet', 'tüyleri diken diken olmak')),
    ('dy_gr_cebri_icra', 'grammar', 'cebr-i\\s+icra', "'Cebr-i icra' değil, 'cebrî icra' yazılmalıdır.", "Mahkeme hükmünün zor kullanılarak yerine getirilmesi usulünü ifade eden terim 'cebr-i icra' değil, 'cebrî icra' biçiminde kurulur.", ('cebrî icra',)),
    ('dy_tr_cografik_cografi', 'grammar', 'coğrafik', "'coğrafik' yerine 'coğrafi' kullanılmalıdır.", "Yabancı dillerdeki '-ik' ekinin etkisiyle türetilen 'coğrafik' yazımı yanlıştır; Türkçedeki doğru sıfat biçimi 'coğrafi'dir.", ('coğrafi',)),
    ('dy_tr_buz_devri_buzul_cagi', 'style', "buz\\s+devr[ii](?:'?(?:n[aei]|nde|nden|nin))?", "Bilim/tarih terimi olarak 'Buz Devri' yerine 'Buzul Çağı' kullanılmalıdır.", "İngilizce 'Ice Age' teriminin Türkçedeki yerleşik bilim ve tarih karşılığı 'Buz Devri' değil 'Buzul Çağı'dır (film adı hariç).", ('Buzul Çağı',)),
    ('dy_tr_uzak_ara_acik_ara', 'grammar', 'uzak\\s+ara(?:yla|\\s+ile)?(?!\\s+(?:sokak|cadde))', "'uzak ara' yerine 'açık ara' kullanılmalıdır.", "Büyük farkla önde olmayı anlatan deyimin doğrusu 'uzak ara' değil 'açık ara'dır.", ('açık ara',)),
    ('dy_tr_curum_corum', 'grammar', 'curum(?:u|a|da|dan|la)?', "'curum' yerine 'corum' yazılmalıdır.", "'Balık akını, balıkların topluca göç etmesi' anlamındaki sözcüğün doğru yazımı 'curum' değil 'corum'dur.", ('corum',)),
    ('dy_tr_bardaktan_bosal_bosan', 'grammar', 'bardaktan\\s+boşalırcasına|boşal\\s+da\\s+semerini\\s+ye', "Deyimde 'boşalmak' yerine 'boşanmak' fiili kullanılmalıdır.", "'Bardaktan boşanmak' ve 'boşan da semerini ye' deyimlerinde 'boşalmak' değil 'boşanmak' fiili kullanılır.", ('bardaktan boşanırcasına', 'boşan da semerini ye')),
    ('dy_tr_zenofobi_ksenofobi', 'grammar', 'zenofobi[a-zçğıöşüâîû]*', "'zenofobi' yerine 'ksenofobi' yazılmalıdır.", "TDK sözlüğünde yerleşik olan doğru yazım 'zenofobi' değil 'ksenofobi'dir.", ('ksenofobi',)),
    ('dy_sp_sathi_mahalli', 'grammar', 'sath-?[ıi]\\s+mahall[ıi](?:n[aei]|nde|nden)?', "'sathı mahalli' yerine 'sath-ı maili' veya 'seçim ortamı' yazın", "'Sath-ı maili' tamlamasının 'sathı mahalli' biçiminde yazılması imla hatasıdır; yerine 'sath-ı maili' veya Türkçe 'seçim ortamı' kullanılabilir.", ('sath-ı maili', 'seçim ortamı')),
    ('dy_tr_armutu_armudu', 'grammar', 'armut(?:[au](?:yla)?|un(?:[au]|da|dan|la)?|um(?:[au]|da|dan|la|uz[a-zçğıöşüâîû]*)?)', "Ünsüz yumuşaması gereği 'armut-' yerine 'armud-' yazılmalıdır.", "'Armut' sözcüğü ünlüyle başlayan bir ek aldığında sonundaki 't' ünsüzü yumuşayarak 'd' olur ('armudu', 'armuda').", ('armudu', 'armuda', 'armudun')),
    ('dy_tr_kulak_arkasi_ardi', 'grammar', 'kulak\\s+arkası\\s+(?:et(?:m[aei]|t[iı]|s[aei])?[a-zçğıöşüâîû]*|ed[ie][a-zçğıöşüâîû]*)', "'kulak arkası etmek' yerine 'kulak ardı etmek' kullanılmalıdır.", "'Dikkate almamak, önemsememek' anlamındaki deyimin doğrusu 'kulak arkası etmek' değil 'kulak ardı etmek'tir.", ('kulak ardı etmek',)),
    ('dy_tr_zidane_ek', 'grammar', "zidane'(?:n[ıi]n|n[ıi]|na|nin|ni|ne|y[aei]|yi)", "Okunuş gereği 'Zidane'ın / Zidane'ı / Zidane'a' biçiminde ek getirilmelidir.", "Yabancı özel adlara getirilen ekler sözcüğün okunuşuna göre belirlenir; 'Zidane' okunuşu ünsüzle bittiğinden 'Zidane'nın' değil 'Zidane'ın' yazılmalıdır.", ("Zidane'ın", "Zidane'ı", "Zidane'a")),
    ('dy_tr_reno_renault', 'grammar', 'reno\\s+(?:clio|megane|mégane|symbol|taliant|fluence|kangoo|austral|captur|kadjar|scenic|laguna|broadway|toros|flash|twingo|espace|marka)', "Marka adı 'Reno' yerine 'Renault' yazılmalıdır.", "Otomobil marka adı Türkçe okunuşuyla 'Reno' değil, özgün yazımıyla 'Renault' biçiminde yazılmalıdır.", ('Renault',)),
    ('dy_tr_sayi_unsuz_benzesmesi', 'grammar', "\\d*(?:[345]|[467]0)['’]d[ae]n?", "Sert ünsüzle biten sayıdan sonra ünsüz benzeşmesiyle '-te/-ta/-ten/-tan' eki gelmelidir.", "3, 4, 5, 40, 60 ve 70 gibi sert ünsüzle (ç, t, ş, k) biten sayılardan sonra ünsüz benzeşmesi gereği '-da/-de/-dan/-den' değil '-ta/-te/-tan/-ten' eki getirilir.", ("'te", "'ten", "'ta", "'tan")),
    ('dy_tr_paraya_imza_atmak', 'style', '(?:büyük\\s+|yüksek\\s+)?para(?:ya|lara)\\s+imza(?:lar)?\\s+at[a-zçğıöşüâîû]*', "'paralara imza atmak' yerine 'sözleşmelere imza atmak' denmelidir.", "İmza paraya değil sözleşmeye atıldığı için 'büyük paralara imza atmak' yerine 'yüksek rakamlı sözleşmelere imza atmak' ifadesi tercih edilmelidir.", ('yüksek rakamlı sözleşmelere imza atmak',)),
    ('dy_tr_dagdasi_dagdagasi', 'grammar', 'dağdası(?:n[aeı]|nda|ndan|yla)?', "'dağdası' yerine 'dağdağası' yazılmalıdır.", "Gürültü, patırtı, telaş anlamına gelen sözcüğün doğru yazımı 'dağda' değil 'dağdağa'dır.", ('dağdağası',)),
    ('dy_gr_yuksek_muhendis', 'grammar', '(?:inşaat|makine|elektrik|elektronik|kimya|maden|jeoloji|çevre|endüstri|bilgisayar|yazılım|harita|orman|ziraat|gıda|tekstil|metalurji)\\s+yüksek\\s+mühendis(?:i|liği|leri|lerine|lerinden|lerini|inin)?', "Sıfat tamlamanın başına getirilmeli: 'Yüksek ... Mühendisi'", "'İnşaat Mühendisi' gibi belirtisiz ad tamlaması biçimindeki unvanları niteleyen 'Yüksek' sıfatı tamlamanın içine değil başına getirilir ('Yüksek İnşaat Mühendisi').", ('Yüksek İnşaat Mühendisi', 'Yüksek Makine Mühendisi')),
    ('dy_tr_tahtirevalli_tahterevalli', 'grammar', 'tahtırevalli[a-zçğıöşüâîû]*', "'tahtırevalli' yerine 'tahterevalli' yazılmalıdır.", "Sözcüğün doğru yazımı 'tahtırevalli' değil 'tahterevalli'dir.", ('tahterevalli',)),
    ('dy_tr_refuze_etmek', 'turkish_word', 'refüze\\s+(?:et(?:m[aei]|t[iı]|s[aei])?[a-zçğıöşüâîû]*|ed[ie][a-zçğıöşüâîû]*)', "'refüze etmek' yerine 'geri çevirmek' kullanılmalıdır.", "Yabancı kökenli melez bir birleşik fiil olan 'refüze etmek' yerine Türkçe 'geri çevirmek' veya 'reddetmek' kullanılmalıdır.", ('geri çevirmek', 'reddetmek')),
    ('dy_tr_zum_yapmak', 'turkish_word', '(?:zum|zoom)\\s+yap(?:(?:m[aeiı]|t[ıi]|ıyor|acak|ar|ıp|arak|an|ıl|s[aei]|alım|ın)[a-zçğıöşüâîû]*)?', "'zum yapmak' yerine 'yaklaştırmak / zumlamak / optik kaydırma' kullanılmalıdır.", "İngilizce kökenli 'zum yapmak' yerine bağlama göre 'yaklaştırmak', 'zumlamak', 'optik kaydırma' veya 'yakından bakmak' ifadeleri tercih edilmelidir.", ('yaklaştırmak', 'zumlamak', 'optik kaydırma yapmak')),
    ('dy_tr_kulliyatli_kulliyetli', 'grammar', 'külliyatlı', "'külliyatlı' yerine 'külliyetli' kullanılmalıdır.", "'Çok, bol' anlamındaki sözcük 'külliyatlı' değil 'külliyetli'dir ('külliyat' bir yazarın bütün eserleri demektir).", ('külliyetli',)),
    ('dy_tr_romanca_rumence', 'grammar', 'romanca(?:y[ıa]|da|dan|s[ıi])?', "'Romanca' yerine 'Rumence' (veya 'Roman dilleri') kullanılmalıdır.", "Romanya'nın dili 'Romanca' değil 'Rumence'dir; Latince kökenli diller grubu ise 'Roman dilleri' olarak adlandırılır.", ('Rumence', 'Roman dilleri')),
    ('dy_tr_balet_erkek_dansci', 'style', '(?:balet(?:i|e|in|ler[a-zçğıöşüâîû]*)?|erkek\\s+balerin[a-zçğıöşüâîû]*)', "'balet / erkek balerin' yerine 'erkek dansçı' kullanılmalıdır.", "Erkek bale dansçısı için 'balet' veya 'erkek balerin' yerine 'erkek dansçı' ya da 'erkek bale sanatçısı' ifadesi kullanılmalıdır.", ('erkek dansçı', 'erkek bale sanatçısı')),
    ('dy_tr_kareografi_koreografi', 'grammar', 'kareograf[a-zçğıöşüâîû]*', "'kareografi' yerine 'koreografi' yazılmalıdır.", "Dans adımlarının düzenlenmesi anlamına gelen sözcüğün doğru yazımı 'kareografi' değil 'koreografi'dir.", ('koreografi',)),
    ('dy_tr_kene_isiran_isirdigi', 'grammar', '(?:kene|köpek|yılan|akrep|arı|böcek)\\s+(?:ısıran|sokan)\\s+(?:\\d+\\s+kişi|kişi|çocuk|adam|kadın|genç|yaşlı|emekli|köylü|vatandaş|turist|asker|işçi|çiftçi|bebek|hasta|öğrenci)', "Anlam belirsizliğini önlemek için 'kenenin ısırdığı / yılanın soktuğu' biçimi kullanılmalıdır.", "Özne-nesne karışıklığını önlemek için 'kene ısıran / yılan sokan kişi' yerine 'kenenin ısırdığı / yılanın soktuğu kişi' biçiminde edilgen/sıfat-fiil yapısı kurulmalıdır.", ('...nın ısırdığı / soktuğu',)),
    ('dy_tr_atac_atas', 'grammar', '(?:(?:plastik|metal|madenî|madeni|renkli|kırtasiye|ofis|tel|küçük)\\s+ataç[a-zçğıöşüâîû]*|ataç(?:la|ıyla)\\s+(?:tuttur|birleştir|tutturul|bağla|sabitle)[a-zçğıöşüâîû]*|(?:k[aâ]ğıtlar[ıi]|belgeler[ıi]|evraklar[ıi]|sayfalar[ıi]|notlar[ıi]|dosyalar[ıi])\\s+ataç[a-zçğıöşüâîû]*)', "Kırtasiye gereci anlamında 'ataç' yerine 'ataş' yazılmalıdır.", "Kâğıtları tutturmaya yarayan gerecin adı 'ataç' değil Fransızca kökenli 'ataş'tır ('ataç' atalardan gelen demektir).", ('ataş',)),
    ('dy_tr_muvannit_muannit', 'grammar', 'muvanni[dt][a-zçğıöşüâîû]*', "'muvannit' yerine 'muannit' yazılmalıdır.", "'İnatçı, direngen' anlamındaki sözcük 'muvannit' değil 'muannit' şeklinde yazılır.", ('muannit',)),
    ('dy_tr_servis_etmek', 'turkish_word', 'servis\\s+(?:et(?:m[aei]|t[iı]|s[aei])?[a-zçğıöşüâîû]*|ed[ie][a-zçğıöşüâîû]*)|(?:yemek|çay|kahve|içecek|tatlı|meze|salata|kahvaltı|pasta|çorba)\\s+servisi?\\s+yap[a-zçğıöşüâîû]*', "'servis etmek' yerine 'vermek / sunmak / ikram etmek' kullanılmalıdır.", "Yiyecek-içecek sunumu veya haber iletimi için yabancı kökenli 'servis etmek' yerine 'vermek', 'sunmak', 'ikram etmek' veya 'iletmek' gibi Türkçe fiiller kullanılmalıdır.", ('vermek', 'sunmak', 'ikram etmek')),
    ('dy_tr_telefone_sempatize_ipnotize', 'turkish_word', '(?:telefone|sempatize)\\s+(?:et(?:m[aei]|t[iı]|s[aei])?[a-zçğıöşüâîû]*|ed[ie][a-zçğıöşüâîû]*)|ipnotize', "Yabancı fiil çekimi yerine Türkçe/yerleşik karşılığı ('telefon etmek', 'sempati duymak', 'hipnotize') kullanılmalıdır.", "Yabancı fiil çekimi etkisindeki 'telefone etmek', 'sempatize etmek' ve 'ipnotize' kullanımları yerine 'telefon etmek', 'sempati duymak' ve 'hipnotize / hipnoz' tercih edilmelidir.", ('telefon etmek', 'sempati duymak', 'hipnotize')),
    ('dy_tr_inovasyon_yenilik', 'turkish_word', 'inovasyon[a-zçğıöşüâîû]*|inovatif[a-zçğıöşüâîû]*', "'inovasyon' yerine 'yenilik / yenilikçilik / yenileşim' kullanılmalıdır.", "Yabancı kökenli 'inovasyon / inovatif' sözcükleri yerine Türkçede 'yenilik', 'yenilikçilik', 'yenileşim' veya 'yenilenme' karşılıkları tercih edilmelidir.", ('yenilik', 'yenilikçilik', 'yenileşim', 'yenilenme')),
    ('dy_tr_inziva_hayat_munzevi', 'grammar', 'inziva\\s+(?:hayat(?:\\s+tarz[ıi][a-zçğıöşüâîû]*)?|yaşam(?:\\s+tarz[ıi][a-zçğıöşüâîû]*)?)', "'inziva hayat' yerine 'münzevi hayat' (veya 'inziva hayatı') kullanılmalıdır.", "'İnziva' bir hâl adı (isim) olduğu için 'inziva hayat' biçiminde sıfat gibi kullanılamaz; 'münzevî hayat' veya 'inziva hayatı' denmelidir.", ('münzevi hayat', 'inziva hayatı')),
    ('dy_tr_cruise_kruvaziyer', 'turkish_word', 'cruise\\s+(?:firma|hizmet|filo|sefer|turizm|gemi|yolcu|liman|tatil|şirket|sektör|hat|gezi)[a-zçğıöşüâîû]*', "'cruise' yerine 'kruvaziyer' kullanılmalıdır.", "İngilizce 'cruise' sözcüğü yerine Türkçede yerleşmiş olan 'kruvaziyer' veya 'turistik gemi gezisi' karşılığı kullanılmalıdır.", ('kruvaziyer',)),
    ('dy_tr_mani_duzeltme', 'grammar', '(?:mani\\s+(?:ol(?:m[aei]|du|muş|uyor|acak|ur|up|an|s[aei])?[a-zçğıöşüâîû]*|değil[a-zçğıöşüâîû]*|teşkil|çıkar[a-zçğıöşüâîû]*|yok[a-zçğıöşüâîû]*|söyle[a-zçğıöşüâîû]*|oku[a-zçğıöşüâîû]*|diz[a-zçğıöşüâîû]*)|(?:bir|hiçbir)\\s+manisi|ramazan\\s+manisi)', "'engel / halk şiiri' anlamında 'mâni' biçiminde düzeltme işaretiyle yazılmalıdır.", "'Mani' düzeltme işaretsiz olarak bir ruh hastalığını ifade eder; 'engel' veya 'halk şiiri' anlamında kullanıldığında 'mâni' biçiminde düzeltme işaretiyle yazılmalıdır.", ('mâni',)),
    ('dy_tr_kakofoni_kakisma', 'turkish_word', 'kakofoni[a-zçğıöşüâîû]*', "'kakofoni' yerine 'kakışma' veya 'ses uyumsuzluğu' kullanılmalıdır.", "Yabancı kökenli 'kakofoni' sözcüğü yerine Türkçe 'kakışma' (veya 'ses uyumsuzluğu' / 'tenâfür') kullanılması önerilir.", ('kakışma', 'ses uyumsuzluğu')),
    ('dy_tr_madden_manen_maddeten', 'grammar', '(?:(?:hem\\s+)?madden(?:\\s*,?\\s*(?:ve|hem(?:\\s+de)?))?\\s*,?\\s*manen|manen\\s*,?\\s*(?:ve\\s+)?madden)', "'manen' ile birlikte 'madden' yerine 'maddeten' kullanılmalıdır.", "'Manen' ile birlikte kullanılan ve 'maddi bakımdan' anlamına gelen doğru zarf biçimi 'madden' değil 'maddeten'dir.", ('maddeten ve manen',)),
    ('dy_tr_eksik_zaman_saate_dakikaya', 'grammar', '(?:(?:yarım|bir|iki|üç|dört|beş|\\d+)\\s+saate|(?:beş|on|yirmi|otuz|kırk|elli|\\d+)\\s+dakikaya|(?:bir|iki|üç|dört|beş|\\d+)\\s+güne)\\s+(?:oraday|buraday|gel(?:ir|iyor|ece|di|miş)|dön(?:er|üyor|ece|dü|müş)|var(?:ır|ıyor|acak|dı)|ulaş(?:ır|ıyor|acak|tı)|bit(?:er|iyor|ece|ti)|hazır\\s+ol)[a-zçğıöşüâîû]*', "Zaman ifadesinde '-e kadar' veya '-e kalmaz' tamamlayıcısı eklenmelidir.", "Zaman bildiren yönelme ifadelerinde '-e kadar' veya '-e kalmaz' ögesi düşürülmemelidir ('yarım saate kalmaz / on dakikaya kadar').", ('...e kadar', '...e kalmaz')),
    ('dy_gr_calikusuyu', 'grammar', "çalıkuşu['’]y[au]", '"Çalıkuşu\'yu" yerine "Çalıkuşu\'nu" yazılmalıdır.', 'Belirtisiz isim tamlaması yapısındaki "Çalıkuşu" özel adına durum eki getirilirken araya "y" değil "n" kaynaştırma ünsüzü girer ("Çalıkuşu\'nu", "Çalıkuşu\'na").', ("Çalıkuşu'nu", "Çalıkuşu'na")),
    ('dy_idiom_arapa_kizip_hac', 'style', "arap['’]?a\\s+kızıp\\s+hac['’]?[dt]an\\s+dön[a-zçğıöşü]*", 'Deyimin yerleşik biçimi "Papaza kızıp oruç bozmak"tır.', 'Birine kızarak kendi yararına olan işten vazgeçmeyi anlatan yerleşik deyim "Arap\'a kızıp Hac\'dan dönmek" değil, "Papaza kızıp oruç bozmak"tır.', ('Papaza kızıp oruç bozmak',)),
    ('dy_typo_midyedolma', 'grammar', 'midyedolma[a-zçğıöşü]*', '"midyedolma" ayrı yazılmalıdır.', 'Yemek adı olan "midye dolma" / "midye dolması" bitişik değil, ayrı yazılmalıdır.', ('midye dolma', 'midye dolması')),
    ('dy_typo_mekan', 'grammar', 'mekan(?:lar[a-zçğıöşü]*|sız[a-zçğıöşü]*|da[n]?|ı[mnz]?[a-zçğıöşü]*|a)?', '"mekan" yerine "mekân" yazılmalıdır.', '"Mekân" kelimesi ince "k" sesini göstermek için düzeltme işaretiyle "mekân" şeklinde yazılmalıdır.', ('mekân',)),
    ('dy_typo_milli', 'grammar', 'mîll[iî][a-zçğıöşü]*', '"mîlli" yerine "millî" yazılmalıdır.', '"Millî" kelimesinde düzeltme işareti ilk "i"nin üzerine değil, sonundaki nispet "i"sinin üzerine konmalıdır.', ('millî',)),
    ('dy_tr_seri_katil', 'style', 'seri\\s+katil[a-zçğıöşü]*', '"seri katil" yerine "seri cinayet faili" tercih edilebilir.', 'Çeviri yoluyla yerleşen "seri katil" tamlamasında "seri" sıfatı faili değil cinayeti nitelediğinden "seri cinayet faili" veya "seri cinayetler işleyen katil" ifadesi tercih edilmelidir.', ('seri cinayet faili', 'seri cinayetler işleyen katil')),
    ('dy_tdk_empulsif', 'turkish_word', 'empülsif[a-zçğıöşü]*', '"empülsif" yerine Türkçe karşılık kullanın.', 'Yabancı kökenli "empülsif" sözcüğü yerine Türkçe "dürtüsel" veya "içgüdüsel" sözcükleri kullanılmalıdır.', ('dürtüsel', 'içgüdüsel')),
    ('dy_tdk_domestik', 'turkish_word', 'domestik[a-zçğıöşü]*', '"domestik" yerine Türkçe karşılık kullanın.', 'Yabancı kökenli "domestik" sözcüğü yerine bağlama göre "evcil", "yerel", "ev içi" veya "aileye dair" ifadeleri tercih edilmelidir.', ('ev içi', 'evcil', 'yerel', 'aileye dair')),
    ('dy_gr_askeri_ucret', 'grammar', 'asker[iî]\\s+ücret[a-zçğıöşü]*', '"askerî ücret" yerine "asgari ücret" yazılmalıdır.', '"En az, en düşük" anlamındaki "asgari" sözcüğü "askerî" ile karıştırılmamalı, "asgari ücret" yazılmalıdır.', ('asgari ücret',)),
    ('dy_gr_daralma_hatasi', 'grammar', '(?:istenmiyen|istemiyen|bilmiyen|gelmiyen|gitmiyen|görmiyen|vermiyen|etmiyen|almıyan|olmıyan|kalmıyan|yapmıyan|beklenmiyen|söylemiyen|söylemeyor|istemeyor|beklemeyor|izlemeyor|dinlemeyor)[a-zçğıöşü]*', 'Ünlü daralması yazım hatası (-miyen / -meyor).', '"-yan/-yen" ekinden önce gereksiz daralma yapılmaz ("istenmeyen"); şimdiki zaman "-yor" ekinden önce ise ünlü daralması yazıda gösterilir ("söylemiyorum").', ('istenmeyen', 'söylemiyorum')),
    ('dy_gr_ellemek_yonelmeli', 'grammar', '(?:ona|buna|şuna|onlara|bunlara|şunlara|p[i]?riz(?:ler)?e|kablo(?:lara|ya)|düğme(?:lere|ye)|şalter(?:ler)?e|eşya(?:lara|ya)|masa(?:lara|ya)|yara(?:lara|ya)|soba(?:lara|ya)|ocağa|yemeğe|cam(?:lar)?a|tel(?:ler)?e|çiçek(?:ler)?e)\\s+ell(?:e(?:me[a-zçğıöşü]*|y[aeiı][a-zçğıöşü]*|di[a-zçğıöşü]*|miş[a-zçğıöşü]*|sin[a-zçğıöşü]*)|iyor[a-zçğıöşü]*)', '"ellemek" fiili yönelme (-e) değil belirtme (-i) ekiyle kullanılır.', '"Ellemek" fiili geçişli olduğu için yönelme (-e) değil belirtme (-i) durumuyla kullanılır ("prizleri ellemeyiniz") veya "el sürmeyin" denir.', ('prizleri ellemeyiniz', 'el sürmeyin')),
    ('dy_idiom_viris_gelir', 'style', 'vırıs\\s+gel[a-zçğıöşü]*(?:\\s+tırıs\\s+gi[dt][a-zçğıöşü]*)?', '"vırıs" yerine "vız gelir tırıs gider" kullanılmalıdır.', 'Umursamamak anlamındaki deyimin doğru biçimi "vırıs gelir tırıs gider" değil "vız gelip tırıs gitmek"tir.', ('vız gelir tırıs gider',)),
    ('dy_tdk_subvanse_etmek', 'turkish_word', 's[uü]bvanse\\s+e(?:t|d)[a-zçğıöşü]*', '"sübvanse etmek" yerine Türkçe karşılık kullanın.', 'Yabancı kökenli ve hatalı türetilmiş "sübvanse etmek" yerine Türkçe "desteklemek" veya "maddi destek sağlamak" kullanılmalıdır.', ('desteklemek', 'maddi destek sağlamak')),
    ('dy_gr_imza_sirkuleri', 'grammar', 'imza\\s+s(?:ürkü[a-zçğıöşü]*|irküsü[a-zçğıöşü]*)', 'Doğru ifade "imza sirküleri"dir.', '"Sirküler" sözcüğünün sonundaki "-ler" Türkçe çoğul eki olmadığından atılamaz; doğrusu "imza sirküleri"dir.', ('imza sirküleri',)),
    ('dy_typo_agbi', 'grammar', 'ağbi[a-zçğıöşü]*', '"ağbi" yerine "ağabey" yazılmalıdır.', 'Kelimenin doğru yazımı "ağbi" değil "ağabey"dir (konuşma dilinde "abi").', ('ağabey', 'abi')),
    ('dy_gr_becellesmek', 'grammar', 'becelleş[a-zçğıöşü]*', '"becelleşmek" yerine "cebelleşmek" veya "cedelleşmek" kullanılmalıdır.', '"Becelleşmek" bozulmuş bir biçimdir; doğrusu "cedelleşmek" veya yaygın biçimiyle "cebelleşmek"tir.', ('cebelleşmek', 'cedelleşmek')),
    ('dy_idiom_sahte_pehlivan', 'style', 'sahte\\s+pehlivan[a-zçğıöşü]*', '"sahte pehlivan" yerine "yalancı pehlivan" kullanılmalıdır.', 'Sözünün eri olmayan, yapamayacağı işi yapacakmış gibi görünenler için kullanılan doğru deyim "yalancı pehlivan"dır.', ('yalancı pehlivan',)),
    ('dy_typo_waay', 'grammar', 'wa{2,}y+', '"WAAY" yerine "VAAY" yazılmalıdır.', 'Türk alfabesinde "W" harfi bulunmadığından ünlem "VAAY!" biçiminde "V" harfiyle yazılmalıdır.', ('VAAY', 'vaay')),
    ('dy_gr_birakta', 'grammar', 'bırakta', '"bırakta" yerine "bırak da" yazılmalıdır.', 'Bağlaç olan "da" kendinden önceki sözcükten ayrı yazılır ve sertleşmeye uğramaz ("BIRAKTA" değil "bırak da").', ('bırak da',)),
    ('dy_ispat', 'grammar', 'ıspat(?!ula)[a-zçğıöşü]*', '‘ispat’ (ince i ile)', 'TDK’ye göre doğru yazımı ‘ispat’tır (‘ıspat’ değil).', ('ispat',)),
    ('dy_pl_bay_bey', 'pleonasm', 'bay\\s+[a-zçğıöşü]{2,}(?:\\s+[a-zçğıöşü]{2,})?\\s+bey', '"Bay ... Bey" çift hitabından kaçının.', '"Bay" ve "Bey" saygı sözleri birlikte kullanılmamalı, "Bey" veya "Hanım" sözü ismin sonuna getirilmelidir.', ('... Bey',)),
    ('dy_tdk_toilets', 'turkish_word', '(?:wc\\s*/\\s*)?toilets', '"toilets" yerine "tuvalet" kullanın.', 'Yabancı "WC/toilets" veya "toilets" yerine Türkçe "tuvalet" veya "hela" kullanılmalıdır.', ('tuvalet', 'hela')),
    ('dy_typo_lagir_lugur', 'grammar', '(?:lağ[ıu]r\\s+luğur|lagur\\s+lugur|lagır\\s+luğur|lağır\\s+lugur)', 'Doğru yazım "lagır lugur"dur.', 'Anlamsız sesler çıkarma anlamındaki deyimin doğru yazımı "lagır lugur"dur ("lagur lugur" veya "lağır luğur" değil).', ('lagır lugur',)),
    ('dy_suistimal', 'grammar', 'suiistimal[a-zçğıöşü]*', '‘suistimal’ (tek i ile)', 'TDK’ye göre bu sözcük tek ‘i’ ile ‘suistimal’ biçiminde yazılır.', ('suistimal',)),
    ('dy_typo_sutyen', 'grammar', 'sutyen[a-zçğıöşü]*', '"sutyen" yerine "sütyen" yazılmalıdır.', 'TDK yazım kurallarına göre kelimenin doğru yazımı "sutyen" değil "sütyen"dir.', ('sütyen',)),
    ('dy_typo_hatti_bala', 'grammar', 'hatt(?:-?ı)\\s+b(?:ala|âla|alâ)[a-zçğıöşü]*', '"hattı bala" yerine "hattı bâlâ" yazılmalıdır.', '"Doruk çizgisi" anlamındaki tamlamada Farsça "yüksek" anlamındaki "bâlâ" düzeltme işaretiyle "hattı bâlâ" biçiminde yazılmalıdır.', ('hattı bâlâ',)),
    ('dy_tdk_casino', 'turkish_word', 'casino[a-zçğıöşü]*', '"casino" yerine Türkçe karşılık kullanın.', 'Yabancı imlalı "casino" yerine Türkçe "kumarhane" veya "oyun salonu" kullanılmalıdır.', ('kumarhane', 'oyun salonu')),
    ('dy_typo_hercumerc', 'grammar', '(?:herc(?:\\s+[üu]\\s+|\\s*-\\s*[üu]\\s*-?\\s*)mer[cç][a-zçğıöşü]*|hercümerc(?:ler[a-zçğıöşü]*|t[ae]n?)?)', 'Doğru yazım "hercümerç"tir.', '"Altüst, karmakarışık" anlamındaki sözcük ayrı değil, "hercümerç" biçiminde bitişik ve sonunda "ç" ile yazılır.', ('hercümerç',)),
    ('dy_tr_hollandaca', 'turkish_word', 'hollandaca[a-zçğıöşü]*', '"Hollandaca" yerine "Felemenkçe" veya "Hollanda dili" kullanın.', 'Hollanda\'da konuşulan dil için yeni türetilen "Hollandaca" yerine yerleşik "Felemenkçe" veya "Hollanda dili" adlandırmaları kullanılmalıdır.', ('Felemenkçe', 'Hollanda dili')),
    ('dy_typo_serham_serham', 'grammar', 'serham\\s+serham[a-zçğıöşü]*', '"serham serham" yerine "şahrem şahrem" yazılmalıdır.', '"Parçalanmış hâlde, yarık yarık" anlamındaki deyimin doğru biçimi "serham serham" değil "şahrem şahrem"dir.', ('şahrem şahrem',)),
    ('dy_typo_tapataze', 'grammar', 'tapataze[a-zçğıöşü]*', '"tapataze" yerine "taptaze" yazılmalıdır.', '"Taze" sıfatının pekiştirilmiş biçimi "tapataze" değil "taptaze"dir.', ('taptaze',)),
    ('dy_tr_gorevi_kotuye_kullanma', 'style', 'görev(?:i|ini|lerini)\\s+kötüye\\s+kullan[a-zçğıöşü]*', '"görevi kötüye kullanma" yerine "yetkiyi kötüye kullanma" tercih edilebilir.', 'Görev kullanılmaz, yerine getirilir; kötüye kullanılan yetki olduğundan "yetkiyi kötüye kullanma" ifadesi tercih edilmelidir.', ('yetkiyi kötüye kullanma',)),
    ('dy_tr_esinyeri_muze', 'style', 'esin(?:yeri|evi)[a-zçğıöşü]*', '"esinyeri" / "esinevi" yerine "müze" kullanılmalıdır.', 'Dile yerleşmiş "müze" sözcüğü yerine "esinyeri" veya "esinevi" gibi yapay türetmeler kullanılmamalıdır.', ('müze',)),
    ('dy_typo_tiras', 'grammar', 'traş[a-zçğıöşü]*', '"traş" yerine "tıraş" yazılmalıdır.', 'Kelimenin doğru yazımı "traş" değil, "t" ile "r" arasında ünlü bulunan "tıraş"tır.', ('tıraş',)),
    ('dy_tr_sari_burma_bilezik', 'style', 'sarı\\s+burma\\s+bilezi[kğ][a-zçğıöşü]*', '"sarı burma bilezik" yerine "burma bilezik" kullanılmalıdır.', 'Burularak yapılmış altın bilezik için "sarı burma" değil kısaca "burma" (veya "burma bilezik") denir.', ('burma bilezik', 'burma')),
    ('dy_sp_program_yazim', 'grammar', '(?:proğram|meclîs|harîta)[a-zçğıöşü]*', "Yazım hatası: 'program' / 'meclis' / 'harita' olmalı", "'Program' sözcüğü 'proğram' şeklinde yazılmaz; 'meclis' ve 'harita' sözcüklerinde de 'i' sesi şapkalı ('î') değildir.", ('program', 'meclis', 'harita')),
    ('dy_tr_huzurla_kullan', 'style', 'huzurla\\s+kullan[a-zçğıöşü]*', '"huzurla kullanmak" yerine "gönül rahatlığıyla kullanmak" tercih edilebilir.', '"Huzurla kullanmak" ifadesi yerine bağlama daha uygun olan "gönül rahatlığıyla kullanmak" deyimi tercih edilmelidir.', ('gönül rahatlığıyla kullanmak',)),
    ('dy_tdk_jenerasyon', 'turkish_word', 'jenerasyon[a-zçğıöşü]*', '"jenerasyon" yerine "nesil" veya "kuşak" kullanın.', 'Batı kökenli "jenerasyon" sözcüğü yerine Türkçe "nesil" veya "kuşak" sözcükleri kullanılmalıdır.', ('nesil', 'kuşak')),
    ('dy_tdk_modifiye_etmek', 'turkish_word', 'modifiye\\s+(?:et|ed)[a-zçğıöşü]*', "'Modifiye etmek' yerine Türkçe karşılıkları ('değiştirmek', 'uyarlamak') kullanın", "'Modifiye etmek' yerine Türkçe karşılıkları olan 'değiştirmek', 'uyarlamak' veya 'düzenlemek' ifadeleri tercih edilmelidir.", ('değiştirmek', 'uyarlamak')),
    ('dy_gr_enjekte_sorumlulugu', 'grammar', 'enjekte\\s+(?:sorumluluğu|görevi|yetkisi|işi|süreci)[a-zçğıöşü]*', "Yardımcı fiil eksik: 'enjekte etme sorumluluğu' / 'enjeksiyon sorumluluğu' kullanın", "'Enjekte etmek' gibi yardımcı fiille kurulan birleşik fiillerin yabancı kökenli ilk ögesi yardımcı fiilsiz tek başına ad gibi ('enjekte sorumluluğu') kullanılmamalıdır.", ('enjekte etme sorumluluğu', 'enjeksiyon sorumluluğu')),
    ('dy_st_sumen_alti', 'style', 'sumen\\s+alt(?:ı(?:nda|na|nı)?|a)(?:\\s+(?:et|ed|tut)[a-zçğıöşü]*)?|sümen\\s+altı\\s+(?:et|ed)[a-zçğıöşü]*', "'Sumen altı etmek' yerine 'hasır altı etmek' veya 'minder altı etmek' kullanın", "Fransızca 'sous-main' sözcüğünden benzetmeyle türetilen 'sumen altı (etmek)' yerine yerleşik Türkçe deyimler olan 'hasır altı etmek' veya 'minder altı etmek' kullanılmalıdır.", ('hasır altı etmek', 'minder altı etmek')),
    ('dy_st_yaprak_dolmasi', 'style', 'yaprak\\s+dolma(?:sı(?:n[aeı]|nda|ndan|nın)?|lar[a-zçğıöşü]*)', "'Yaprak dolması' yerine 'yaprak sarması' kullanın", "İçi doldurularak yapılanlara 'dolma', yaprağa sarılarak yapılanlara ise 'sarma' denir; 'yaprak dolması' yerine 'yaprak sarması' ifadesi tercih edilmelidir.", ('yaprak sarması',)),
    ('dy_camiisi', 'grammar', "camii['’]?si(?:n[aei]|nde|nden)?", '‘camisi’ / ‘camii’', '‘Cami’ sözcüğünün üçüncü tekil iyelik eki almış biçimi ‘camisi’ veya ‘camii’dir; ‘camiisi’ biçiminde çift ekleme yapılmaz.', ('camisi', 'camii')),
    ('dy_st_ruzgar_tribunu', 'style', '(?:rüzg[aâ]r|su|buhar|gaz|hidrolik|hidroelektrik|jeneratör)\\s+tribün[a-zçğıöşü]*', "'Tribün' (seyirci yeri) değil 'türbin' olmalı", "Elektrik veya enerji üretiminde kullanılan düzenek için seyirci yeri anlamına gelen 'tribün' değil 'türbin' sözcüğü kullanılmalıdır.", ('rüzgâr türbini', 'türbin')),
    ('dy_st_ilerleyen_yas', 'style', 'ilerleyen\\s+yaş(?:[ıa]|ına|ını|ının|ından|la|ta|tan|lar(?:da|dan|a|ı|ına|ını)?)?', "'İlerleyen yaş' yerine 'ileri yaş' kullanın", "Yaş için sıfat olarak 'ilerleyen yaş' yerine 'ileri yaş' ifadesi kullanılmalıdır ('yaşı ilerlemişti' fiil yapısı da doğrudur).", ('ileri yaş',)),
    ('dy_yanliz', 'grammar', 'yanlız(?!çam)[a-zçğıöşü]*', '‘yalnız’ (l önce, n sonra)', '‘Yalın’ kökünden türediği için ‘yalnız’ biçiminde yazılır (‘yanlız’ değil).', ('yalnız', 'yalnızca')),
    ('dy_st_gambazlamak', 'style', 'gambaz(?:la|lıy)[a-zçğıöşü]*', "'Gambazla-' yerine 'gammazla-' kullanın", "'Arabozucu, iftira atan' anlamındaki sözcük 'gambaz' değil 'gammaz'dır; fiil biçimi de 'gammazlamak' şeklinde kullanılmalıdır.", ('gammazlamak', 'gammazladı')),
    ('dy_kulup_icisleri', 'grammar', '(?:(?:kulübün|ülkenin|devletin|partinin|derneğin|şirketin|kurumun|belediyenin|ailenin|sendikanın|örgütün|kendi|başka\\s+ülkelerin|komşu\\s+ülkelerin)\\s+(?:içişleri|dışişleri)[a-zçğıöşü]*|(?:içişlerine|içişlerimize|içişlerinize)\\s+(?:karış|müdahale)[a-zçğıöşü]*)', '‘iç işleri’ ayrı yazılır (bakanlık adı hariç)', 'Bakanlık adı olan ‘İçişleri/Dışişleri’ dışında, bir kurumun veya ülkenin kendi işleri anlamında ‘iç işleri’ ayrı yazılır (TDK).', ('iç işleri', 'dış işleri')),
    ('dy_sp_tahrat', 'grammar', 'tahrat[a-zçğıöşü]*', "Yazım hatası: 'tahrat' değil 'taharet' olmalı", "Konuşma dilindeki orta hece düşmesi yazıya aktarılmamalıdır; sözcüğün doğru yazımı 'tahrat' değil 'taharet'tir.", ('taharet',)),
    ('dy_st_tig_timar_sahmerdan', 'style', 't[ıi][gğ]\\s+t[ıi]mar\\s+[sş]ahmerdan', "Deyimin doğru biçimi: 'tigteber şah-ı merdan'", "Deyimin doğru biçimi 'tıg tımar şahmerdan' değil 'tigteber şah-ı merdan'dır (tiğteber şâh-ı merdan).", ('tigteber şah-ı merdan', 'tiğteber şâh-ı merdan')),
    ('dy_st_mali_bulmus_magrip', 'style', '(?:mal[ıi]\\s+bulmu[sş]\\s+ma[gğ]r[iı](?:p|b[iî])|mal\\s+bulmu[sş]\\s+ma[gğ]r[iı]p)', "Deyimin doğrusu: 'mal bulmuş mağribî'", "Deyimin aslı 'malı bulmuş mağrip' değil 'mal bulmuş mağribî'dir; 'mağribî' Kuzey Afrikalı kimse anlamına gelir.", ('mal bulmuş mağribî', 'mal bulmuş mağribi')),
    ('dy_gr_restoresi', 'grammar', '(?:restore|organize|elimine|monte)si(?:n[aei]|nde|nden|yle)?', "Ad biçimi kullanılmalı: 'restorasyonu' / 'organizasyonu' / 'eliminasyonu'", "'Restore, organize, elimine, monte' gibi sözcükler yardımcı fiilsiz doğrudan iyelik eki alamaz; 'restorasyon, organizasyon, eliminasyon, montaj' ad biçimleri ya da 'restore edildi' gibi yapılar kullanılmalıdır.", ('restorasyonu', 'organizasyonu', 'eliminasyonu')),
    ('dy_saat_eki', 'grammar', "(?<![0-9.])(?:(?:0?[1234578]|1[123457]|2[023])[.:]00['’](?:a|da|dan|ı|ya|yı)|(?:0?[27]|1[27]|2[02])[.:]00['’][ei]|(?:0?[345]|15)[.:]00['’]d(?:e|en)|(?:0?9|10)[.:]00['’](?:e|de|den|i|ye|yi)|0?6[.:]00['’](?:[aeıi]|y[ei]))", 'Saatlere gelen ekler okunuşa göre yazılır', 'Tam saatlere gelen ekler saatin okunuşuna göre ünlü ve ünsüz uyumuna uyar (örn. 22.00’ye, 15.00’te, 09.00’da, 06.00’ya).', ('22.00’ye', '15.00’te', '09.00’da')),
    ('dy_sp_kiraliyim_daralma', 'grammar', '(?:kiralıy|başlıy|anlıy|hazırlıy|kutlıy|arıy|ağlıy|oynıy)ayım|(?:bekliy|söyliy|dinliy|istiy|izliy|özliy|temizliy)eyim', "Gereksiz ünlü daralması: 'kiralayayım' / 'başlayayım' / 'bekleyeyim' olmalı", "İstek kipinde '-a/-e' ile biten fiil köklerinde 'y' kaynaştırma ünsüzü öncesi ünlü daralması yapılmaz; 'kiralıyayım' değil 'kiralayayım' yazılır.", ('kiralayayım', 'başlayayım', 'bekleyeyim')),
    ('dy_st_kabina_varamaz', 'style', '(?:kabına|k[aâ]mına)\\s+(?:varama|varılma|erişeme|yetişeme)[a-zçğıöşü]*', "Deyimin doğrusu: 'kâbına varamaz'", "'Birinin düzeyine erişememek' anlamındaki deyimde kullanılan sözcük 'kap' veya 'kâm' değil, 'topuk' anlamındaki 'kâb'dır; doğrusu 'kâbına varamamak'tır.", ('kâbına varamaz',)),
    ('dy_st_tevahur', 'style', 'tevahür[a-zçğıöşü]*', "'Tevahür' diye bir sözcük yoktur ('tefahür' / 'tevatür' / 'tehavür' olabilir)", "Türkçede 'tevahür' diye bir sözcük yoktur; bağlama göre 'tefahür' (övünme), 'tehavür' (coşma/öfke), 'tevatür' (yaygın söylenti) veya 'tevarüs' (mirasa konma) kastedilmiş olabilir.", ('tefahür', 'tehavür', 'tevatür', 'tevarüs')),
    ('dy_sevkat_musvik', 'grammar', '(?:şevkat(?!iye)|müşvik)[a-zçğıöşü]*', '‘şefkat’ / ‘müşfik’ (‘f’ ile)', 'TDK’ye göre doğruları ‘şefkat’ ve ‘müşfik’tir (‘v’ ile değil).', ('şefkat', 'müşfik')),
    ('dy_insan_gasp', 'grammar', '(?:beni|seni|bizi|sizi|içeri?dekileri|kişiyi|kişileri|insanı|insanları|vatandaşı|vatandaşları|turisti|turistleri|kadını|kadınları|adamı|adamları|çocuğu|çocukları|genci|gençleri|öğrenciyi|öğrencileri|yaşlıyı|yaşlıları|yolcuyu|yolcuları|şoförü|şoförleri|sürücüyü|sürücüleri|kuyumcuyu|esnafı|müşteriyi|mağduru|arkadaşı|arkadaşları)\\s+gasp\\s+(?:et|ed)[a-zçğıöşü]*', 'İnsan değil mal/hak gasp edilir', '‘Gasp etmek’ mal, para veya hak için kullanılır; kişiler için ‘soymak’, ‘parasını gasp etmek’ veya ‘alıkoymak’ denir (Dil Yâresi).', ('parasını gasp etti', 'soydu')),
    ('dy_sp_membasi', 'grammar', 'membası(?:n[aeı]|nda|ndan|nın)?', "'Membası' yerine 'kaynağı' veya 'menbaı' kullanın", "Arapça kökenli 'menba' sözcüğü 'membası' şeklinde değil 'menbaı' biçiminde çekimlenir; Türkçe 'kaynağı' sözcüğünün kullanılması daha uygundur.", ('kaynağı', 'menbaı')),
    ('dy_gram_koordineli', 'grammar', 'koordine(?:li[a-zçğıöşü]*|yi|ye|de|den|nin|si[a-zçğıöşü]*)', "'Koordineli/koordineyi' yerine 'koordine' veya 'koordinasyon' kullanın.", "'Koordine' sıfatına tekrar '-li' eki getirilmez ('koordineli') ve sıfat isim gibi çekimlenmez ('koordineyi'); 'koordine' veya 'koordinasyon/eşgüdüm' kullanılmalıdır.", ('koordine', 'koordinasyon', 'eşgüdüm')),
    ('dy_sp_ez_cumleyle', 'grammar', 'ez\\s+cümle(?:yle|lerle|si|de)?|ezcümleyle', "Doğru biçimi bitişik ve eksiz 'ezcümle'dir", "'Kısaca, bu cümleden olarak' anlamındaki zarf bitişik yazılan 'ezcümle'dir; ayrı yazılıp ek getirilmiş 'ez cümleyle' veya 'ezcümleyle' biçimleri yanlıştır.", ('ezcümle',)),
    ('dy_st_icten_pazarlikci', 'style', '(?:içten|içinden)\\s+pazarlıkçı[a-zçğıöşü]*', "Deyimin doğrusu: 'içten pazarlıklı' / 'içinden pazarlıklı'", "'Gizli niyetini belli etmeyen' kimse için kullanılan deyim 'içten pazarlıkçı' değil 'içten pazarlıklı' (veya 'içinden pazarlıklı') şeklindedir.", ('içten pazarlıklı', 'içinden pazarlıklı')),
    ('dy_st_haddine_tecavuz', 'style', 'hadd(?:i|in[ae]|im[ae]|imiz[ae]|iniz[ae]|leri(?:n[ae])?)\\s+tecavüz\\s+(?:et|ed)[a-zçğıöşü]*', "'Haddine tecavüz etmek' yerine 'haddini aşmak' kullanın", "'Sınırını aşmak' anlamındaki deyim 'haddine tecavüz etmek' değildir; doğrusu 'haddini aşmak' veya tek başına 'tecavüz etmek'tir.", ('haddini aşmak',)),
    ('dy_sp_tu_kaka', 'grammar', 't[uü]\\s+kaka', "Bitişik yazılır: 'tukaka' / 'tükaka'", "'Berbat, kötü, değersiz' anlamındaki 'tukaka / tükaka' ifadesi ayrı değil bitişik yazılır.", ('tukaka', 'tükaka')),
    ('dy_sp_muhattap', 'grammar', 'muhatta[pb][a-zçğıöşüâîû]*', "Yazım hatası: tek 't' ile 'muhatap' olmalı", "Sözcüğün doğru yazılışı çift 't' ile 'muhattap' değil, tek 't' ile 'muhatap'tır.", ('muhatap',)),
    ('dy_sp_hakketen', 'grammar', 'hakk[ea]ten', "Yazım hatası: 'hakikaten' olmalı", "'Hakikaten' sözcüğünün hece yutularak 'hakketen' veya 'hakkaten' biçiminde yazılması yanlıştır.", ('hakikaten',)),
    ('dy_gr_tezat_bir_sekilde', 'grammar', 'tezat\\s+bir\\s+(?:şekilde|biçimde|durumda)', "'Tezat' sıfat değildir: 'tezat oluşturur bir şekilde' / 'çelişkili bir şekilde' kullanın", "'Tezat' isim soylu bir sözcük olduğundan doğrudan sıfat gibi 'tezat bir şekilde' kalıbıyla kullanılmaz; 'tezat teşkil eder bir şekilde', 'tezat oluşturur bir şekilde' veya 'çelişkili bir şekilde' denmelidir.", ('tezat teşkil eder bir şekilde', 'tezat oluşturur bir şekilde', 'çelişkili bir şekilde')),
    ('dy_gr_mac_gitmeme_cezasi', 'grammar', 'maç\\s+gitmeme\\s+ceza[a-zçğıöşü]*', "Yönelme eki eksik: 'maça gitmeme cezası' / 'stada gitmeme cezası'", "'Maç gitmeme cezası' ifadesinde yönelme durumu eki eksiktir; 'maça gitmeme cezası' veya 'stada gitmeme cezası' biçiminde yazılmalıdır.", ('maça gitmeme cezası', 'stada gitmeme cezası')),
    ('dy_st_curmu_kadar', 'style', 'cürmü[mn]?\\s+kadar\\s+yer(?:\\s+yak[a-zçğıöşü]*)?', "Deyimin doğrusu: 'cirmi kadar yer yakar'", "Deyimde geçen sözcük 'cürüm' (suç) değil 'cirim' (cisim, hacim) anlamındaki 'cirm'dir; doğrusu 'cirmi kadar yer yakar' biçimindedir.", ('cirmi kadar yer yakar',)),
    ('dy_kaza_gerceklesmek', 'style', '(?:gerçekleş(?:en|miş|ecek)\\s+(?:(?:trafik|iş|uçak|tren|maden)\\s+)?(?:kaza(?:sı|lar[a-zçğıöşü]*)?|deprem[a-zçğıöşü]*|felaket[a-zçğıöşü]*)|(?:kaza|kazanın|kazalar|deprem|depremin|felaket)\\s+(?:\\S+\\s+){0,3}gerçekleş(?:ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|iyor[a-zçğıöşü]*|mesi[a-zçğıöşü]*))', 'Olumsuz olaylar ‘gerçekleşmez’, ‘meydana gelir / olur’', '‘Gerçekleşmek’ istenen veya tasarlanan işler için kullanılır; kaza, deprem ve felaketler için ‘oldu’ veya ‘meydana geldi’ denir (Dil Yâresi).', ('meydana geldi', 'oldu')),
    ('dy_st_ruh_haleti', 'style', 'ruh\\s+h[aâ]let(?:i|ine|ini|inde|inden|inin)?', "'Ruh haleti' yerine 'ruh hali' veya 'ruhsal durum' kullanın", "'Ruh haleti' biçimi tamlama açısından yanlıştır; bunun yerine 'ruh hali', 'ruhsal durum' veya 'haletiruhiye' kullanılmalıdır.", ('ruh hali', 'ruhsal durum', 'haletiruhiye')),
    ('dy_st_gereksiz_yapmak', 'style', '(?:bekleme|bekleyiş|bitiş|geliş)\\s+yap(?:mak|ma[yz]?|tı[km]?|mış|ıyor|ar|acak|acağ|ın|ınız|alım|sın|an|ıp|ıl[a-zçğıöşüâîû]*)[a-zçğıöşüâîû]*', "Gereksiz 'yapmak' yardımcı fiili: doğrudan fiil kullanın", "Doğrudan fiille ifade edilebilen durumlarda 'bekleme yapmak', 'bitiş yapmak', 'geliş yapmak' gibi gereksiz 'yapmak' yardımcı fiili kullanımından kaçınılmalıdır.", ('beklemek', 'bitmek', 'gelmek')),
    ('dy_st_cagcil', 'style', 'çağcıl[a-zçğıöşü]*', "'Çağcıl' yerine 'çağdaş' tercih edilir", "Türkçede yaygınlaşmamış 'çağcıl' sözcüğü yerine yerleşik 'çağdaş' sözcüğünü kullanın.", ('çağdaş',)),
    ('dy_sp_filim', 'grammar', '(?:(?:bu|bir|o|şu|hangi|aynı|korku|macera|aksiyon|komedi|dram|sinema|kısa|uzun|belgesel|eski|yeni|güzel|iyi|harika|müthiş)\\s+filim(?:i|e|de|den)?|filim\\s+(?:izle|seyret|çek|oyna|bitti|başla|yap|kop)[a-zçğıöşü]*|filim(?:ler|ci)[a-zçğıöşü]*)', "Yazım hatası: 'film' yazılır", "Doğru yazımı 'film'dir; 'filim' biçiminde ünlü türemesiyle yazılmaz.", ('film',)),
    ('dy_wd_istifaci', 'turkish_word', 'istifacı[a-zçğıöşü]*', "'İstifacı' yerine 'müstafi / istifa eden' kullanın", "TDK sözlüğünde 'istifacı' diye bir sözcük yoktur; kendi isteğiyle görevinden ayrılan kişi için 'müstafi' veya 'istifa eden' kullanılır.", ('müstafi', 'istifa eden')),
    ('dy_sp_ilkkanun', 'grammar', 'ilkkanun[a-zçğıöşü]*', "Yazım hatası: 'ilk kânun' yazılır", "'İlkkanun' biçiminde bitişik ve düzeltme işaretsiz yazım yanlıştır; TDK'ye göre 'ilk kânun' (veya eskimiş yazımla 'ilkkânun') biçiminde yazılır.", ('ilk kânun', 'ilkkânun')),
    ('dy_sp_ukela', 'grammar', 'ükela[a-zçğıöşü]*', "Yazım hatası: 'ukala' yazılır", "Doğru yazımı 'ukala'dır; 'ükela' biçiminde yazılmaz.", ('ukala',)),
    ('dy_sp_tonbul', 'grammar', 'tonbul[a-zçğıöşü]*', "Yazım hatası: 'tombul' yazılır", "Doğru yazımı 'tombul'dur; 'n-b' değişimi nedeniyle 'tonbul' yazılmaz.", ('tombul',)),
    ('dy_sp_harikulade', 'grammar', 'harikûlade[a-zçğıöşü]*', "Yazım hatası: 'harikulade' yazılır", "Doğru yazımı 'harikulade'dir; 'u' üzerinde düzeltme işareti (şapka) kullanılmaz.", ('harikulade',)),
    ('dy_sp_her_halukarda', 'grammar', 'her\\s+h[âa]l[üu]\\s+k[âa]rda|her\\s+h[âa]l\\s+[üu]\\s+k[âa]rda', "Yazım hatası: 'her hâlükârda' bitişik yazılır", "Doğru yazımı bitişik olarak 'her hâlükârda'dır; 'her hâlü kârda' şeklinde ayrı yazılmaz.", ('her hâlükârda',)),
    ('dy_yayinlamak_yayimlamak', 'style', '(?:(?:kitap|kitab[ıu]|dergi|gazete|makale|roman|öykü|eser|rapor|genelge|yönetmelik|bildiri)[a-zçğıöşü]*\\s+(?:\\S+\\s+){0,3}yayınla[a-zçğıöşü]+|yayınla[a-zçğıöşü]+\\s+(?:kitap|dergi|gazete|makale|roman|öykü|eser|rapor|genelge|yönetmelik|bildiri)[a-zçğıöşü]*)', 'Basılı yayınlarda ‘yayımlamak’', 'Geleneksel kullanımda ve Dil Yâresi’ne göre kitap, dergi, makale gibi basılı eserler için ‘yayımlamak / yayımlanmak’; radyo-TV için ‘yayınlamak’ tercih edilir.', ('yayımlamak',)),
    ('dy_wd_balig_etmek', 'turkish_word', 'baliğ\\s+(?:et[a-zçğıöşü]*|ed[a-zçğıöşü]*)', "'Baliğ etmek' yerine 'iblağ etmek' veya 'baliğ olmak' kullanın", "'Baliğ' sözcüğü 'etmek' değil 'olmak' ile kullanılır ('baliğ olmak'); 'artırmak, ulaştırmak' anlamında ise 'iblağ etmek' denir.", ('iblağ etmek', 'baliğ olmak')),
    ('dy_sp_unlu_dusmesi_zabit_resim', 'grammar', 'zabıt(?:ı(?:m|n|mız|nız)?|ını?|ına|ında|ından)|resim(?:i(?:m|n|miz|niz)?|ini?|ine|inde|inden|e)', "Ünlü düşmesi: 'zaptı / resmi' yazılır", "Ünlüyle başlayan ek aldığında orta hece ünlüsü düşer: 'zabıtı' yerine 'zaptı', 'resimi' yerine 'resmi' yazılır.", ('zaptı', 'resmi')),
    ('dy_sp_hatrina_burda', 'grammar', 'hatr[ı][a-zçğıöşü]*|burda(?:n|y[ıi][mz]|s[ıi]n(?:[ıi]z)?|lar|ki[a-zçğıöşü]*)?', "Yazım hatası: 'hatırına / burada' yazılır", "'Hatır' sözcüğü ek aldığında ünlü düşmesi olmaz ('hatırına'); 'burda' yerine de 'burada' yazılır.", ('hatırına', 'burada')),
    ('dy_kitlemek', 'grammar', 'kitl(?:e(?:mek|me[a-zçğıöşü]*|di[a-zçğıöşü]*|miş[a-zçğıöşü]*|yece[kğ][a-zçğıöşü]*|yip|yerek|yin[a-zçğıöşü]*|yen[a-zçğıöşü]*|sin[a-zçğıöşü]*|se(?:m|n|k|niz|ler)?|ndi[a-zçğıöşü]*|nmiş[a-zçğıöşü]*|nece[kğ][a-zçğıöşü]*|nip|nerek|nıyor[a-zçğıöşü]*|niyor[a-zçğıöşü]*|nmek|nme[a-zçğıöşü]*)|iyor[a-zçğıöşü]*)', '‘kilitlemek’', '‘Kilit’ kökünden türediği için doğrusu ‘kilitlemek’tir (‘kitlemek’ değil; ‘kitlesel’ ile karıştırılmamalıdır).', ('kilitlemek',)),
    ('dy_sp_herhangibir', 'grammar', 'herhangibir[a-zçğıöşü]*', "Yazım hatası: 'herhangi bir' ayrı yazılır", "'Herhangi' sözcüğü 'bir' veya 'biri' ile birlikte kullanıldığında ayrı yazılır: 'herhangi bir', 'herhangi biri'.", ('herhangi bir', 'herhangi biri')),
    ('dy_sp_melemen', 'grammar', 'melemen[a-zçğıöşü]*', "Yazım hatası: 'menemen' yazılır", "Yemeğin doğru adı ve TDK'ye göre yazımı 'menemen'dir; 'melemen' yazılmaz.", ('menemen',)),
    ('dy_sp_gayrimenkul', 'grammar', 'gayrımenkul[a-zçğıöşü]*', "Yazım hatası: 'gayrimenkul' yazılır", "Doğru yazımı ince 'i' ile 'gayrimenkul'dür; 'gayrımenkul' yazılmaz.", ('gayrimenkul',)),
    ('dy_sp_hickimse_biryerde', 'grammar', 'hiçkimse[a-zçğıöşü]*|biryer(?:de|den|e|ler[a-zçğıöşü]*)?', "Yazım hatası: 'hiç kimse / bir yerlerde' ayrı yazılır", "'Hiç kimse' ve 'bir yerde / bir yerlerde' ifadeleri ayrı yazılır.", ('hiç kimse', 'bir yerlerde')),
    ('dy_sp_entellektuel', 'grammar', 'entellektüel[a-zçğıöşü]*', "Yazım hatası: 'entelektüel' yazılır", "Doğru yazımı tek 'l' ile 'entelektüel'dir; 'entellektüel' biçiminde yazılmaz.", ('entelektüel',)),
    ('dy_sp_yanisira_hernekadar', 'grammar', 'yanısıra|hernekadar|hernedense', "Yazım hatası: 'yanı sıra / her ne kadar' ayrı yazılır", "'Yanı sıra', 'her ne kadar' ve 'her nedense' ifadeleri ayrı yazılır.", ('yanı sıra', 'her ne kadar', 'her nedense')),
    ('dy_refah_sifat', 'grammar', '(?:daha|en|çok|pek)\\s+refah\\s+bir\\s+(?:gelecek|yaşam|hayat|toplum|ülke|yarın|dünya|ortam|dönem)[a-zçğıöşü]*|(?:daha|en|çok|pek)\\s+refah(?=[.,;:!?]|\\s+(?:ol[a-zçğıöşü]*|hale))', '‘refah’ addır; sıfatı ‘müreffeh / gönençli’dir', '‘Refah’ isim olduğu için ‘daha refah’ biçiminde sıfat gibi derecelendirilmez; yerine ‘müreffeh’ veya ‘varlıklı’ kullanılır.', ('müreffeh', 'varlıklı')),
    ('dy_sp_tahammuden', 'grammar', 'tahammüden', "Yazım hatası: 'taammüden' yazılır", "Doğru yazımı 'taammüden'dir; 'tahammüden' yazılmaz.", ('taammüden',)),
    ('dy_st_olumsuz_sans', 'style', '(?:hastalanma|kanser\\s+olma|enfeksiyon\\s+kapma|ölme|ölüm|kaza\\s+yapma|kaza|yaralanma|sakatlanma|iflas\\s+etme)\\s+şans(?:ı(?:mız|nız|n)?|ları)?[a-zçğıöşü]*', "Olumsuz durumlarda 'şans' yerine 'ihtimal/risk' kullanın", "'Şans' olumlu durumlar için kullanılır; hastalık veya kaza gibi olumsuz durumlarda 'ihtimal', 'olasılık' veya 'risk' sözcüklerini kullanın.", ('ihtimali', 'olasılığı', 'riski')),
    ('dy_sp_egemenlik', 'grammar', '(?:eğemen|eyemen)[a-zçğıöşü]*', "Yazım hatası: 'egemen / egemenlik' yazılır", "Doğru yazımı sert 'g' ile 'egemen / egemenlik'tir; 'eğemenlik' veya 'eyemenlik' yazılmaz.", ('egemen', 'egemenlik')),
    ('dy_sp_la_yemfa', 'grammar', 'la\\s*yemfa|layemfa', "Yazım hatası: 'la yenfa / layenfa' yazılır", "Deyimdeki doğru biçim 'la yemfa' değil, 'la yenfa' veya 'layenfa'dır.", ('la yenfa', 'layenfa')),
    ('dy_sp_basibozuk', 'grammar', 'başı\\s+bozuk(?:lar[a-zçğıöşü]*|luk[a-zçğıöşü]*|luğ[a-zçğıöşü]*|ça|\\s+(?:bir|asker|birlik|kalabalık|güruh|çete|kişi|adam|insan|grup|düzen|hareket|tavır))', "Yazım hatası: 'başıbozuk' bitişik yazılır", "'Başıbozuk' sözcüğü bitişik yazılır; 'başı bozuk' biçiminde ayrı yazılmaz.", ('başıbozuk',)),
    ('dy_gr_iyelik_ozel_ad_kaynastirma', 'grammar', "(?:[a-zçğıöşü]+oğlu|[a-zçğıöşü]*(?:adası|kalesi|köprüsü|tepesi|gölü|denizi|boğazı|ovası|dağı|deresi|caddesi|sokağı|meydanı|mahallesi|ilçesi|üniversitesi|fakültesi|hastanesi|lisesi|camisi|müzesi|sarayı|kapısı|kulesi|havalimanı|limanı|körfezi|yarımadası|vadisi|şelalesi|yaylası|mağarası|belediyesi|valiliği|bakanlığı|başkanlığı|müdürlüğü|okulu)|(?:halk|öğretmen|ordu|polis|yayın|basım|konuk|huzur|doğum|bakım|can)evi|yazgülü)['’]y[aeiıuü]", "İyelik ekli özel adda 'y' yerine 'n' kaynaştırma ünsüzü kullanın", "Belirtisiz isim tamlaması yapısındaki özel adlara durum eki getirilirken iyelik ekinden sonra 'y' değil 'n' kaynaştırma ünsüzü kullanılır.", ('-n- kaynaştırma ünsüzü ile yazın (-na/-ne/-nı/-ni/-nu/-nü)',)),
    ('dy_tdk_resepsiyon', 'turkish_word', 'resepsiyon(?:lar)?\\s+(?:ver|düzenle)[a-zçğıöşü]*', "'Resepsiyon' yerine 'kabul töreni / resmikabul' kullanın", "Ağırlama töreni anlamındaki yabancı 'resepsiyon' sözcüğü yerine Türkçe 'kabul töreni' veya 'resmikabul' sözcüklerini kullanabilirsiniz.", ('kabul töreni', 'resmikabul')),
    ('dy_sp_palyanco', 'grammar', 'palyanço[a-zçğıöşü]*', "'palyanço' yerine 'palyaço' yazılmalıdır.", "Sözcüğün doğru yazımı 'palyanço' değil, 'palyaço'dur.", ('palyaço',)),
    ('dy_idiom_baki_kalan_kubbe', 'style', 'b[aâ]k[iî]\\s+kalan\\s+kubbe[a-zçğıöşü]*', "Yanlış alıntı: 'bâkî kalan bu kubbede bir hoş sadâ' olmalıdır.", "Bâkî'nin 'Bâkî kalan bu kubbede bir hoş sadâ imiş' dizesinde kalıcı olan 'kubbe' değil 'sadâ'dır; 'baki kalan kubbe' kullanımı alıntı/teşbih hatasıdır.", ('bâkî kalan bu kubbede bir hoş sadâ',)),
    ('dy_tdk_epuvantabl', 'turkish_word', '(?:épouvantable|epuvantabl)', 'Yabancı sözcük yerine Türkçe karşılık kullanın.', "Yabancı kökenli 'épouvantable / epuvantabl' sözcüğü yerine 'korkunç, ürkütücü, çok kötü, perişan' gibi Türkçe karşılıklar kullanılmalıdır.", ('korkunç', 'ürkütücü', 'çok kötü', 'perişan')),
    ('dy_idiom_umuda_kar_yagdi', 'style', '(?:umud(?:a|uma|una|umuza|unuza|larına)|umutlar(?:a|ıma|ına|ımıza|ınıza|ına))\\s+kar\\s+yağ[a-zçğıöşü]*', "Deyim hatası: 'güvendiği dağlara kar yağmak' kullanılmalıdır.", "'Umuda kar yağdı' kalıbı yerleşik deyimin bozulmuş biçimidir; bunun yerine 'güvendiği dağlara kar yağmak' veya 'güvendiği dal elinde kalmak' deyimleri kullanılır.", ('güvendiği dağlara kar yağmak', 'güvendiği dal elinde kalmak')),
    ('dy_gr_ebatlar', 'grammar', 'ebatlar[a-zçğıöşü]*', "'ebat' zaten çoğuldur; 'ebatlar' yerine 'ebat' veya 'boyutlar' kullanın.", "'Ebat' sözcüğü zaten 'boyutlar' anlamında çoğuldur; yeniden '-lar' eki getirilerek 'ebatlar' biçiminde kullanılması yerine 'ebat' veya 'boyutlar' tercih edilmelidir.", ('ebat', 'boyutlar')),
    ('dy_gr_tasdiklemek', 'grammar', '(?:tasdik|tavsiye|tarif)(?:le(?:me[k]?|mey[aei]|di[knm]?|miş|yece[kğ]|y[ae]n|y[ae]r[ae]k|yip|se[knm]?|t(?:me[k]?|ti[knm]?|tir[a-zçğıöşü]*|iyor[a-zçğıöşü]*)|n(?:me[k]?|di[knm]?|iyor[a-zçğıöşü]*))|liyor[a-zçğıöşü]*)', "'-le-' yerine 'etmek / ettirmek' yardımcı fiilini kullanın", "'Tasdik, tavsiye, tarif' isimlerinden '-le-' ekiyle fiil türetilmez; 'etmek / ettirmek' yardımcı fiilleri kullanılır.", ('tasdik etmek / ettirmek', 'tavsiye etmek', 'tarif etmek')),
    ('dy_sp_mundar', 'grammar', 'mundar[a-zçğıöşü]*', "'mundar' yerine 'murdar' yazılmalıdır.", "Sözcüğün ölçünlü yazılı Türkçedeki doğru biçimi 'mundar' değil, 'murdar'dır.", ('murdar',)),
    ('dy_sp_rolanti', 'grammar', '(?:rolanti|rölinti)[a-zçğıöşü]*', "'rölanti' şeklinde yazılmalıdır.", "Sözcüğün doğru yazımı 'rolanti' veya 'rölinti' değil, 'rölanti'dir.", ('rölanti',)),
    ('dy_sp_sinir_otesi', 'grammar', 'sınırötesi[a-zçğıöşü]*', "'sınırötesi' ayrı yazılmalıdır: 'sınır ötesi'.", "TDK Yazım Kılavuzu'na göre 'sınır ötesi' birleşimi bitişik değil, ayrı yazılır.", ('sınır ötesi',)),
    ('dy_col_cagrisim_etmek', 'style', '(?:çağrışım|sağaltım)\\s+(?:et(?:mek|me[a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*|tir[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|en|ip|erek|il[a-zçğıöşü]*|ebil[a-zçğıöşü]*))', "Yardımcı fiil yerine doğrudan 'çağrıştırmak' veya 'sağaltmak' kullanın.", "'Çağrışım etmek/ettirmek' ve 'sağaltım etmek' gibi gereksiz yardımcı fiilli yapılar yerine doğrudan 'çağrıştırmak' ve 'sağaltmak' fiilleri kullanılmalıdır.", ('çağrıştırmak', 'sağaltmak')),
    ('dy_col_tatmin_almak', 'style', 'tatmin\\s+al(?:mak|ma[a-zçğıöşü]*|d[ıi][a-zçğıöşü]*|m[aeıiuü][a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|ır[a-zçğıöşü]*|abil[a-zçğıöşü]*|ıp|arak|an|alım|ayım|ın)', "'tatmin almak' yerine 'tatmin olmak' veya 'tatmin etmek' kullanın.", "Türkçede 'tatmin' sözcüğü 'almak' fiiliyle değil, 'tatmin olmak' veya 'tatmin etmek' biçiminde kullanılır.", ('tatmin olmak', 'tatmin etmek')),
    ('dy_sp_uzre', 'grammar', 'üzre', "'üzre' yerine 'üzere' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre sözcüğün doğru yazımı 'üzre' değil, 'üzere'dir.", ('üzere',)),
    ('dy_sp_standart_yumusama', 'grammar', 'standart(?:ı[a-zçğıöşü]*|a|ın[a-zçğıöşü]*)|stantart[a-zçğıöşü]*', "Ünsüz yumuşaması / yazım hatası: 'standardı', 'standarda' veya 'standart' yazılmalıdır.", "'Standart' sözcüğü ünlüyle başlayan bir ek aldığında sondaki 't' ünsüzü yumuşayarak 'd'ye dönüşür ('standardı', 'standarda'). 'Stantart' yazımı da hatalıdır.", ('standardı', 'standarda', 'standart')),
    ('dy_sp_aksetmek_ask', 'grammar', 'akş(?:et(?:mek|me[a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*|sin[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|en|ip|erek|il[a-zçğıöşü]*|ebil[a-zçğıöşü]*))', "'akşetmek' değil 'aşketmek' yazılmalıdır.", "Türkçede 'akşetmek' diye bir fiil yoktur; 'hızla vurmak' anlamındaki doğru yazım 'aşketmek'tir (yansımak anlamındaki 'aksetmek' ile karıştırılmamalıdır).", ('aşketmek',)),
    ('dy_sp_c_c_karisimi', 'grammar', '(?:akçiğer|bıca[kğ]|baça[kğ])[a-zçğıöşü]*', "Yazım yanlışı: doğru yazım 'akciğer', 'bıçak' veya 'bacak'tır.", "'c' ve 'ç' harfleri karıştırılmamalı; 'akçiğer', 'bıcak', 'baçak' yerine 'akciğer', 'bıçak', 'bacak' yazılmalıdır.", ('akciğer', 'bıçak', 'bacak')),
    ('dy_ww_hayvan_hamile', 'style', '(?:hamile\\s+(?:hayvan|kedi|köpe[kğ]|ine[kğ]|koyun|keçi|kısrak|balina|yunus|ayı|aslan|kaplan|fil|zürafa|maymun|tavşan|fare|sincap|kirpi|panda|fok|kanguru)[a-zçğıöşüâîû]*|(?:hayvan|kedi|köpe[kğ]|ine[kğ]|koyun|keçi|kısrak|balina|yunus|ayı|aslan|kaplan|fil|zürafa|maymun|tavşan|fare|sincap|kirpi|panda|fok|kanguru)(?:(?:lar)?(?:[ıiuü]?n|[ıiuü]?m(?:[ıiuü]z)?|n[ıiuü]n|s[ıiuü]n[ıiuü]?n)?)?\\s+hamile)', "Hayvanlar için 'hamile' yerine 'gebe' kullanın", "'Hamile' sözcüğü yalnızca kadınlar için kullanılır; hayvanlar için 'gebe' sözcüğü kullanılmalıdır.", ('gebe',)),
    ('dy_sp_sezaryan', 'grammar', 'sezaryan[a-zçğıöşü]*', "'sezaryan' yerine 'sezaryen' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre sözcüğün doğru yazımı 'sezaryan' değil, 'sezaryen'dir.", ('sezaryen',)),
    ('dy_sp_pesperisan', 'grammar', 'pesperişan[a-zçğıöşü]*', "'pesperişan' yerine 'perperişan' yazılmalıdır.", "TDK Sözlüğü'nde yer alan doğru pekiştirmeli biçim 'pesperişan' değil, 'perperişan'dır.", ('perperişan',)),
    ('dy_sp_aceliyet', 'grammar', 'aceliyet[a-zçğıöşü]*', "'aceliyet' yanlış bir biçimdir; 'muacceliyet' veya 'acele' kullanın.", "Türkçede 'aceliyet' diye bir sözcük yoktur; bağlama göre 'muacceliyet', 'acele' veya 'acelecilik' kullanılmalıdır.", ('muacceliyet', 'acele', 'acelecilik')),
    ('dy_col_hakliligi_tevdi', 'style', 'haklılığ[a-zçğıöşü]*\\s+tevdi\\s+(?:et(?:mek|me[a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|il[a-zçğıöşü]*|ecek[a-zçğıöşü]*|en))', "'haklılığını tevdi etmek' yerine 'haklılığını teslim etmek' kullanın.", "'Tevdi etmek' emanet etmek/bırakmak anlamındadır; bir kimsenin haklılığını doğrulamak için 'haklılığını tevdi etmek' değil, 'haklılığını teslim etmek' denir.", ('haklılığını teslim etmek', 'haklılığının teslim edilmesi')),
    ('dy_sp_masallah', 'grammar', 'm[aâ]-ş[aâ]-allah[a-zçğıöşü]*', "'mâ-şâ-Allah' yerine 'maşallah' yazılmalıdır.", "Güncel Türkçe yazım kurallarına göre sözcük 'mâ-şâ-Allah' biçiminde değil, 'maşallah' şeklinde bitişik yazılır.", ('maşallah',)),
    ('dy_sp_la_lettayin', 'grammar', 'l[aâ]\\s+lettayin', "'la lettayin' bitişik yazılmalıdır: 'lalettayin'.", "Sözcük ayrı ('la lettayin') değil, 'lalettayin' (veya 'lâlettayin') biçiminde bitişik yazılır.", ('lalettayin', 'lâlettayin')),
    ('dy_sp_kadim_sapka', 'grammar', 'kâdim[a-zçğıöşü]*', "'kâdim' yerine 'kadim' yazılmalıdır.", "'Kadim' sözcüğünün ilk ünlüsünde düzeltme işareti (^) yoktur; 'kâdim' yazımı yanlıştır.", ('kadim',)),
    ('dy_idiom_sinegin_kanadindan', 'style', 'sineğin\\s+kanadından\\s+yağ\\s+çıkar[a-zçğıöşü]*', "Deyim hatası: 'sinekten yağ çıkarmak' kullanılmalıdır.", "Deyim özgün biçimiyle 'sineğin kanadından yağ çıkarmak' değil, 'sinekten yağ çıkarmak' şeklinde kullanılır.", ('sinekten yağ çıkarmak',)),
    ('dy_gr_yasittas', 'grammar', '(?:yaşıttaş|kuşaktaş)[a-zçğıöşü]*', "'yaşıttaş' veya 'kuşaktaş' yerine 'yaşıt' / 'akran' kullanın.", "'Yaşıttaş' ve 'kuşaktaş' sözcükleri TDK sözlüğünde yer almaz; bunların yerine 'yaşıt', 'akran' veya 'aynı kuşaktan' kullanılmalıdır.", ('yaşıt', 'akran', 'aynı kuşaktan')),
    ('dy_sp_eskiya', 'grammar', 'eşkiya[a-zçğıöşüâîû]*', "Yazım hatası: 'eşkıya' olmalı", "'Eşkıya' sözcüğü ikinci hecede 'i' ile değil, noktasız 'ı' harfiyle ('eşkıya') yazılır.", ('eşkıya',)),
    ('dy_st_siyaset_etmek', 'style', 'siyaset\\s+(?:et(?:mek|ti[kğmn]?|miş|se[kn]?|sin|meli|m(?:ey[ae]|i[oy])[a-zçğıöşüâîû]*|me[sz]?)|ed(?:iyor|er|ecek|eceğ|ebil|em[ei]|en|ip|elim))[a-zçğıöşüâîû]*', "'Siyaset etmek' yerine 'siyaset yapmak' kullanın", "'Siyasetle uğraşmak' anlamında 'siyaset etmek' yerine 'siyaset yapmak' deyimi kullanılmalıdır.", ('siyaset yapmak',)),
    ('dy_tdk_feminize_etmek', 'turkish_word', 'feminize\\s+(?:et|ed)[a-zçğıöşüâîû]*', 'Yabancı ifade: Türkçe karşılık kullanın', "Yabancı kökenli 'feminize etmek' ifadesi yerine 'kadınlara da yer vermek' veya 'kadın sayısını artırmak' gibi Türkçe karşılıklar kullanılmalıdır.", ('kadınlara da yer vermek', 'kadın sayısını artırmak')),
    ('dy_id_halele_ugramak', 'style', 'halele\\s+uğra[a-zçğıöşüâîû]*', "Yanlış deyim: 'halel gelmek' veya 'haleldar olmak' olmalı", "Türkçede 'halele uğramak' diye bir deyim yoktur; yerine 'halel gelmek' veya 'haleldar olmak' deyimleri kullanılır.", ('halel gelmek', 'haleldar olmak')),
    ('dy_id_mevzu_etmek', 'style', 'mevzu\\s+(?:et(?:mek|ti[kğmn]?|miş|se[kn]?|sin|meli|m(?:ey[ae]|i[oy])[a-zçğıöşüâîû]*|me[sz]?)|ed(?:iyor|er|ecek|eceğ|ebil|em[ei]|en|ip|elim|il[a-zçğıöşüâîû]*))[a-zçğıöşüâîû]*', "'Mevzu etmek' yerine 'mevzubahis etmek' kullanın", "'Mevzu etmek' yerine 'mevzubahis etmek' veya 'mevzua girmek' ifadeleri kullanılmalıdır.", ('mevzubahis etmek', 'mevzua girmek')),
    ('dy_ww_hayalden_istifa', 'style', 'hayal(?:ler)?(?:i[mn]?)?den\\s+istifa\\s+(?:et|ed)[a-zçğıöşüâîû]*', "Anlam uyumsuzluğu: 'hayalden vazgeçmek' olmalı", "'İstifa etmek' yalnızca bir işten veya görevden ayrılmak için kullanılır; bir hayal için 'vazgeçmek' denmelidir.", ('hayalinden vazgeçmek',)),
    ('dy_gr_ihsasi_rey_yapmak', 'grammar', 'ihsas(?:-ı|ı)\\s+rey\\s+(?:yap|et|ed)[a-zçğıöşüâîû]*', "Yanlış yardımcı fiil: 'ihsas-ı reyde bulunmak' olmalı", "'İhsas-ı rey' deyimi 'yapmak' veya 'etmek' fiilleriyle değil, 'ihsas-ı reyde bulunmak' biçiminde kullanılır.", ('ihsas-ı reyde bulunmak',)),
    ('dy_gr_binaen_hal', 'grammar', '(?!yani\\b|hani\\b|yeni\\b|aynı\\b)(?:[a-zçğıöşüâîû]{2,}[nsy][ıiuü]|bunu|şunu|onu)\\s+binaen', "Durum eki hatası: 'binaen' öncesi yönelme (-e/-a) hali olmalı", "'Binaen' sözcüğünden önce gelen isim belirtme (-i) halinde değil, yönelme (-e) halinde olmalıdır (ör. 'önemine binaen', 'buna binaen').", ('-e binaen',)),
    ('dy_ww_kelime_haznesi', 'grammar', '(?:kelime|sözcük)\\s+hazne[a-zçğıöşüâîû]*', "Yanlış sözcük: 'kelime hazinesi' olmalı", "'Hazne' depo anlamındadır; sözcük dağarcığı anlamında 'kelime haznesi' değil 'kelime hazinesi' denmelidir.", ('kelime hazinesi',)),
    ('dy_sp_gurup_colloc', 'grammar', '(?:(?:yaş|kan|müzik|dans|tiyatro|çalışma|araştırma|arkadaş|öğrenci|meclis|parti|hedef|risk|destek|kontrol|deney|meslek)\\s+(?:gurup(?:lar[a-zçğıöşüâîû]*|t[ae]n?)?|gurub[au][a-zçğıöşüâîû]*)|gurup\\s+(?:halinde|başkan[a-zçğıöşüâîû]*|toplantı[a-zçğıöşüâîû]*|sözcü[a-zçğıöşüâîû]*|karar[a-zçğıöşüâîû]*|üye[a-zçğıöşüâîû]*|çalışma[a-zçğıöşüâîû]*|terapi[a-zçğıöşüâîû]*|indirim[a-zçğıöşüâîû]*|oluştur[a-zçğıöşüâîû]*|ol(?:arak|up|muş)))', "Yazım hatası: topluluk anlamında 'grup' olmalı", "Topluluk anlamındaki sözcük 'gurup' değil 'grup' biçiminde yazılır ('gurup' gün batımı demektir).", ('grup',)),
    ('dy_sp_anutcu', 'grammar', 'anutçu[a-zçğıöşüâîû]*', "Yazım hatası: 'hanutçu' / 'hanutçuluk' olmalı", "Mağazaya müşteri götürüp komisyon alma işi anlamındaki sözcük 'h' ile 'hanutçu' / 'hanutçuluk' biçiminde yazılır ('anut' inatçı demektir).", ('hanutçu', 'hanutçuluk')),
    ('dy_id_ruhunu_yad_sad_etmek', 'style', 'ruh(?:unu|umuzu|larını)\\s+(?:y[aâ]d|ş[aâ]d)\\s+(?:et|ed)[a-zçğıöşüâîû]*', "Yanlış deyim: 'ruhu şad olsun' olmalı", "Ölen birinin ardından 'ruhunu yad etmek' veya 'ruhunu şad etmek' değil, 'ruhu şad olsun' denir.", ('ruhu şad olsun',)),
    ('dy_sp_hamaset_sapka', 'grammar', 'hâmaset[a-zçğıöşüâîû]*', "Yazım hatası: 'hamaset' veya 'hamâset' olmalı", "'Hamaset' sözcüğündeki uzun ünlü ilk hecede değil ikinci hecededir; 'hâmaset' yazımı yanlıştır ('hamaset' veya 'hamâset').", ('hamaset', 'hamâset')),
    ('dy_sp_itiraf_sapka', 'grammar', 'itirâf[a-zçğıöşüâîû]*', "Yazım hatası: 'itiraf' veya 'îtiraf' olmalı", "'İtiraf' sözcüğünde uzun olan ünlü 'a' değil ilk 'i'dir; 'itirâf' yazımı yanlıştır ('itiraf' veya 'îtiraf').", ('itiraf', 'îtiraf')),
    ('dy_sp_lafuguzaf', 'grammar', 'l[aâ]f(?:\\s*-\\s*[uüıi]\\s*|\\s+[uüıi]\\s+)güzaf[a-zçğıöşüâîû]*', "Yazım hatası: bitişik 'lafügüzaf' olmalı", "'Lafügüzaf' sözcüğü tireli ve ayrı değil, bitişik olarak 'lafügüzaf' veya 'lâfügüzaf' biçiminde yazılır.", ('lafügüzaf', 'lâfügüzaf')),
    ('dy_sp_icat_sapka', 'grammar', 'icâ[td][a-zçğıöşüâîû]*', "Yazım hatası: 'icat' veya 'îcat' olmalı", "'İcat' sözcüğünde 'a' üzerinde düzeltme işareti yoktur; 'icât' yazımı yanlıştır ('icat' veya 'îcat').", ('icat', 'îcat')),
    ('dy_sp_megersem', 'grammar', 'meğersem(?:ki)?', "Yazım hatası: 'meğer' veya 'meğerse' olmalı", "Bağlacın doğru biçimi 'meğersem' değil, 'meğer' veya 'meğerse'dir.", ('meğer', 'meğerse')),
    ('dy_sp_eskaza', 'grammar', 'eskaza', "Yazım hatası: 'ezkaza' olmalı", "'Yanlışlıkla, kazara' anlamındaki sözcük 'eskaza' değil, 'ezkaza'dır.", ('ezkaza',)),
    ('dy_ww_mahsun_mahzun', 'grammar', '(?:(?:çok|pek|oldukça|biraz|hayli)\\s+mahsun|mahsun\\s+(?:görün[a-zçğıöşüâîû]*|bir\\s+(?:yüz|bakış|ses|ifade|gülüş|tebessüm|tavır|hal|şekilde)[a-zçğıöşüâîû]*|bakış[a-zçğıöşüâîû]*|gözlerle))', "Yanlış sözcük: üzgün anlamında 'mahzun' olmalı", "'Hüzünlü, üzgün' anlamındaki sözcük 'mahsun' değil, 'mahzun'dur ('mahsun' korunmuş demektir).", ('mahzun',)),
    ('dy_sp_zarar_sapka', 'grammar', 'zarâr[a-zçğıöşüâîû]*', "Yazım hatası: şapkasız 'zarar' / 'zararı' olmalı", "'Zarar' sözcüğünde uzun ünlü yoktur; 'zarârı' biçiminde şapkalı yazılmaz, doğrusu 'zararı'dır.", ('zarar', 'zararı')),
    ('dy_sp_hibe_sapka', 'grammar', 'hîbe[a-zçğıöşüâîû]*', "Yazım hatası: şapkasız 'hibe' olmalı", "'Hibe' sözcüğündeki ilk ünlü kısa olduğundan 'hîbe' biçiminde düzeltme işaretiyle yazılmaz.", ('hibe',)),
    ('dy_ww_tabi_tabii', 'grammar', '(?:tâbi\\s+ki|(?:gayet|pek|son\\s+derece|en)\\s+tâbi|tâbi\\s+(?:afet|gaz|güzellik|kaynak|ortam|denge|hukuk|bilim)[a-zçğıöşüâîû]*)', "Yanlış sözcük: doğal anlamında 'tabiî' / 'tabii' olmalı", "'Doğal, olağan, elbette' anlamındaki sözcük 'tâbi' (bağlı) değil, 'tabiî' veya 'tabii'dir.", ('tabii', 'tabiî')),
    ('dy_sp_kusur', 'grammar', 'küsür[a-zçğıöşüâîû]*', "Yazım hatası: 'küsur' olmalı", "Sözcüğün doğru yazılışı 'küsür' değil, 'küsur'dur.", ('küsur',)),
    ('dy_sp_kilot', 'grammar', 'kilot(?:u[a-zçğıöşüâîû]*|a|ta[a-zçğıöşüâîû]*|lar[a-zçğıöşüâîû]*|l[au][a-zçğıöşüâîû]*|suz[a-zçğıöşüâîû]*)?', "Yazım hatası: 'külot' olmalı", "Sözcüğün doğru yazılışı 'kilot' değil, 'külot'tur.", ('külot',)),
    ('dy_sp_dinazor', 'grammar', 'dinazor[a-zçğıöşüâîû]*', "Yazım hatası: 'dinozor' olmalı", "Sözcüğün doğru yazılışı 'dinazor' değil, 'dinozor'dur.", ('dinozor',)),
    ('dy_ww_mutevazi_mutevazi', 'grammar', '(?:(?:çok|son\\s+derece|gayet|oldukça|pek|en|daha)\\s+mütevazi|mütevazi\\s+(?:bir\\s+)?(?:insan|kişi|adam|kadın|sanatçı|yazar|oyuncu|hayat|yaşam|yaşantı|kişilik|karakter|tavır|tutum|bütçe|sofra|ev|dükkân|dükkan|tören|açıklama|yaklaşım|duruş|gülümseme|gelir|maaş|imkân|imkan|şekilde)[a-zçğıöşüâîû]*|mütevazili[kğ][a-zçğıöşüâîû]*)', "Yanlış sözcük: 'mütevazı' olmalı", "'Alçak gönüllü' anlamındaki sözcük 'mütevazi' (paralel) değil, sonu 'ı' ile biten 'mütevazı'dır.", ('mütevazı',)),
    ('dy_sp_siluet', 'grammar', 'silüet[a-zçğıöşüâîû]*', "Yazım hatası: 'siluet' olmalı", "Sözcüğün doğru yazılışı 'silüet' değil, 'siluet'tir.", ('siluet',)),
    ('dy_sp_hakem_sapka', 'grammar', 'hâkem[a-zçğıöşüâîû]*', "Yazım hatası: şapkasız 'hakem' olmalı", "'Hakem' sözcüğünün ilk hecesindeki 'a' kısa olduğundan şapka konmaz; 'hâkem' yazımı yanlıştır.", ('hakem',)),
    ('dy_sp_gravat', 'grammar', 'gravat[a-zçğıöşüâîû]*', "Yazım hatası: 'kravat' olmalı", "Sözcüğün doğru yazılışı 'gravat' değil, 'kravat'tır.", ('kravat',)),
    ('dy_sp_vaiz', 'grammar', 'vaız[a-zçğıöşüâîû]*(?:\\s+ver[a-zçğıöşüâîû]*)?', "Yazım hatası: 'vaaz eden' veya 'vaiz' olmalı", "'Vaaz' ve 'vaiz' sözcükleri karıştırılarak 'vaız' veya 'vaız veren' yazılmaz; yerine 'vaaz eden' veya 'vaiz' denmelidir.", ('vaaz eden', 'vaiz')),
    ('dy_sp_hatta_sapka', 'grammar', '(?:h[aâ]ttâ|hâtta)', "Yazım hatası: şapkasız 'hatta' olmalı", "'Hatta' bağlacında düzeltme işareti kullanılmaz; 'hâttâ' yazımı yanlıştır.", ('hatta',)),
    ('dy_ww_hazin_sapka', 'grammar', '(?:(?:çok|pek|oldukça|son\\s+derece|gayet|en)\\s+hâzin|hâzin\\s+(?:bir\\s+)?(?:son|olay|hikâye|hikaye|öykü|durum|manzara|tablo|ölüm|vefat|ayrılık|sonuç|şarkı|türkü|ses|bakış|akıbet|kader|şekilde)[a-zçğıöşüâîû]*)', "Yanlış sözcük: acıklı anlamında 'hazin' olmalı", "'Hüzünlü, acıklı' anlamındaki sıfat şapkasız 'hazin' olarak yazılır ('hâzin' hazine koruyucusu demektir).", ('hazin',)),
    ('dy_sp_arzetmek', 'grammar', 'arz(?:et(?:mek|ti[kğmn]?|miş|se[kn]?|sin|meli|m(?:ey[ae]|i[oy])[a-zçğıöşüâîû]*|me[sz]?)|ed(?:iyor|er|ecek|eceğ|ebil|em[ei]|en|ip|elim|il[a-zçğıöşüâîû]*))[a-zçğıöşüâîû]*', "Yazım hatası: ayrı yazılmalı ('arz etmek')", "'Arz etmek' yardımcı fiili ayrı yazılır ('arz ediyor'); bitişik yazımı yanlıştır.", ('arz etmek',)),
    ('dy_id_akil_ishali', 'style', 'akıl\\s+ishali[a-zçğıöşüâîû]*', "Yanlış deyiş: 'ağız ishali' olmalı", "Çok ve boş konuşma anlamındaki deyiş 'akıl ishali' değil, 'ağız ishali'dir.", ('ağız ishali',)),
    ('dy_sp_sitkim_siyrildi', 'grammar', 'sıtk(?:ım|ın|ı|ımız|ınız|ları)\\s+sıyrıl[a-zçğıöşüâîû]*', "Yazım hatası: 'd' ile 'sıdkım sıyrıldı' olmalı", "Deyimin doğru yazılışı 't' ile 'sıtkım sıyrıldı' değil, 'd' ile 'sıdkım sıyrıldı'dır.", ('sıdkım sıyrıldı',)),
    ('dy_tdk_duayen', 'turkish_word', '(?:en\\s+)?duayen[a-zçğıöşüâîû]*', 'Yabancı kökenli sözcük: Türkçe karşılık kullanın', "Fransızca kökenli 'duayen' (ve özellikle 'en duayen') yerine 'kıdemli', 'emektar' veya 'meslek büyüğü' gibi Türkçe karşılıklar kullanılmalıdır.", ('kıdemli', 'emektar', 'meslek büyüğü')),
    ('dy_tdk_mauvaise_fois', 'turkish_word', 'mauvaise\\s+fois', 'Yabancı ve hatalı yazılmış ifade: "mauvaise fois" yerine "kötü niyet" kullanın.', 'Türkçede "kötü niyet" karşılığı varken Fransızca "mauvaise foi" deyimini kullanmaktan kaçının; üstelik "mauvaise fois" yazımı Fransızcada da hatalıdır.', ('kötü niyet', 'mauvaise foi')),
    ('dy_typo_nietzsche', 'grammar', '(?:nietzche|nietsche)', 'Yazım hatası: Doğru yazım "Nietzsche"dir.', 'Filozof Friedrich Nietzsche\'nin soyadı yazılırken "z" ile "c" harfleri arasındaki "s" harfi unutulmamalıdır.', ('Nietzsche',)),
    ('dy_gr_folklorcu', 'grammar', 'folklorcü[a-zçğıöşü]*', 'Ünlü uyumu hatası: "folklorcü" yerine "folklorcu" yazılmalıdır.', '"Folklor" sözcüğünün son hecesindeki kalın ünlüye uygun olarak doğru biçim "folklorcu / folklorcular"dır.', ('folklorcu', 'folklorcular')),
    ('dy_typo_kiptiyoz', 'grammar', 'kıptiyoz[a-zçğıöşü]*', 'Yazım hatası: "kıptiyoz" yerine "kıtıpiyos" veya "kıtipiyoz" kullanın.', 'Sözcüğün doğru yazımı "kıptiyoz" değil, "kıtıpiyos" veya "kıtipiyoz"dur ve sıfat olduğundan "kıptiyozluk yapmak" biçiminde kullanılmaz.', ('kıtıpiyos', 'kıtipiyoz')),
    ('dy_tdk_kompiutr_ordinator', 'turkish_word', '(?:kompiutr|ordinatör)[a-zçğıöşü]*', 'Yabancı sözcük yerine Türkçe "bilgisayar" karşılığını kullanın.', 'Yabancı "kompiutr" ve "ordinatör" sözcükleri yerine Türkçe karşılığı olan "bilgisayar" kullanılmalıdır.', ('bilgisayar',)),
    ('dy_st_mahdume', 'style', 'mahdume[a-zçğıöşü]*', 'Hatalı sözcük: Kız evlat için "mahdume" yerine "kerime" veya "kızı" kullanın.', 'Osmanlıcada "mahdum" erkek evlat demektir ve "mahdume" biçimi kullanılmaz; kız evlat için "kerime" veya "kızı" denmelidir.', ('kerime', 'kızı')),
    ('dy_gram_iadei_itibar_yapmak', 'grammar', 'iade[- ]?i\\s+itibar\\s+yap(?:mak|ma[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|tı[a-zçğıöşü]*|acak[a-zçğıöşü]*|mış[a-zçğıöşü]*|ar[a-zçğıöşü]*|ıl[a-zçğıöşü]*)', "'İade-i itibar yapmak/yapılmak' yerine 'itibarı iade edilmek' kullanın.", "'İade-i itibar' ifadesiyle 'yapmak/yapılmak' kullanılmaz; 'itibarı iade edilmek' veya 'iade-i itibar sağlamak/etmek' denir.", ('itibarı iade edilmek', 'iade-i itibar sağlamak')),
    ('dy_tdk_deja_vu', 'turkish_word', 'd[eé]j[aà]\\s+vu', 'Yabancı ifade yerine "daha önce görmüşlük duygusu" kullanın.', 'Türkçe metinlerde Fransızca "déjà vu / deja vu" yerine "daha önce görmüşlük duygusu" (veya yerleşik yazımla "dejavu") tercih edilmelidir.', ('daha önce görmüşlük duygusu', 'dejavu')),
    ('dy_gr_futbolcu_futbolu', 'grammar', 'futbol(?:c[üö]|ü)[a-zçğıöşü]*', 'Ek/ünlü uyumu hatası: "futbolu" veya "futbolcu" yazılmalıdır.', '"Futbol" sözcüğüne gelen eklerde inceltme yapılmaz; doğru biçimler "futbolu" ve "futbolcu / futbolcular"dır.', ('futbolu', 'futbolcu', 'futbolcular')),
    ('dy_typo_gayriciddi', 'grammar', '(?:gayr[iı](?:-|\\s+)cidd[iî][a-zçğıöşü]*|gayrıcidd[iî][a-zçğıöşü]*)', 'Yazım hatası: Bitişik ve çizgisiz olarak "gayriciddî" yazılmalıdır.', 'Olumsuzluk bildiren "gayri-" ön eki kısa çizgisiz, "i" ile ve bitişik yazılır: "gayriciddî" (veya "gayriciddi").', ('gayriciddî', 'gayriciddi')),
    ('dy_st_el_bagaji', 'style', 'el\\s+bagaj[ıi][a-zçğıöşü]*', 'Çeviri kalıbı: "el bagajı" yerine "el çantası" kullanın.', 'İngilizce "hand luggage" ifadesinin bire bir çevirisi olan "el bagajı" yerine Türkçede "el çantası" (veya "kabin çantası") tercih edilmelidir.', ('el çantası', 'kabin çantası')),
    ('dy_st_revnak_revak', 'style', '(?:(?:osmanlı|selçuklu|tarih[iî]|cami|medrese|avlu|kemerli|sütunlu|mermer)\\s+revna[kğ][a-zçğıöşü]*|revna[kğ](?:[ıi]|lar[ıi])?n?\\s+alt[ıi]n?d[ae]n?)', 'Sözcük karışımı: Mimari yapı için "revnak" değil "revak" kullanın.', '"Parlaklık, göz alıcılık" anlamındaki "revnak" ile kemerli mimari örtü anlamına gelen "revak" karıştırılmamalıdır; mimari yapı için doğrusu "revak"tır.', ('revak', 'revakları', 'revakların altında')),
    ('dy_yeni_camii', 'grammar', 'yeni\\s+camii', '‘Yeni Cami’', 'Sıfat tamlaması biçimindeki cami adlarında sonu tek ‘i’ ile ‘Yeni Cami’ veya ‘Yenicami’ yazılır.', ('Yeni Cami', 'Yenicami')),
    ('dy_typo_haya', 'grammar', '(?:(?<=\\bar\\s)haya|(?<=\\bedep\\s)haya|haya(?=\\s+(?:et[a-zçğıöşü]*|ed[a-zçğıöşü]*|duygu[a-zçğıöşü]*|perde[a-zçğıöşü]*|sahib[a-zçğıöşü]*|ve\\s+(?:ar|edep))))', 'Yazım hatası: Utanma duygusu anlamında "hayâ" yazılmalıdır.', '"Utanma duygusu, edep" anlamındaki sözcük düzeltme işaretiyle "hayâ" şeklinde yazılır; şapkasız "haya" sözcüğü "er bezi, testis" anlamına gelir.', ('hayâ',)),
    ('dy_gr_zaruriyet', 'grammar', 'zaruriyet[a-zçğıöşü]*', 'Hatalı türetme: "zaruriyet" yerine "zaruret" veya "zorunluluk" kullanın.', 'Türkçede "zaruriyet" diye bir sözcük yoktur; doğrusu "zaruret" veya "zorunluluk"tur.', ('zaruret', 'zorunluluk')),
    ('dy_gr_tiklim_ikileme', 'grammar', '(?<!\\btıklım\\s)tıklım(?!\\s+(?:tıklım|tıkış)\\b)', 'Eksik ikileme: "tıklım" yerine "tıklım tıklım" kullanın.', 'Yalnızca ikileme olarak kullanılan "tıklım" sözcüğü tek başına kullanılamaz; "tıklım tıklım" (veya "tıklım tıkış") denmelidir.', ('tıklım tıklım', 'tıklım tıkış')),
    ('dy_typo_burudet', 'grammar', 'burudet[a-zçğıöşü]*', 'Yazım hatası: "burudet" değil, "bürudet" yazılmalıdır.', '"Soğukluk, kırgınlık" anlamındaki kelimenin doğru yazımı "burudet" değil, "bürudet"tir.', ('bürudet',)),
    ('dy_gr_vakai_adiye', 'grammar', '(?:vaka[- ]?[iy]\\s+adliy[ae][a-zçğıöşü]*|vakai\\s+adiy[ae][a-zçğıöşü]*)', 'Kalıp ifade hatası: Doğrusu "vaka-i adiye"dir.', '"Olağan, sıradan olay" anlamındaki kalıp ifade "vakai adliyeden" değil, "vaka-i adiye"dir.', ('vaka-i adiye', 'olağan olay')),
    ('dy_gr_ile_eki_lan', 'grammar', '(?:(?:benim|senin|onun|bizim|sizin|bunlar|şunlar|onlar|kimin)l[ae]n|(?:paray|babam|annem|kafam|elim|gözüm|arabam|evim|işim|eşim|dostum|arkadaşım|kardeşim|hocam|abim|ablam|ağabeyim)l[ae]n)', 'Ek hatası: "-lan/-len" yerine "-la/-le" kullanılmalıdır.', '"İle" edatının ekleşmiş biçimi olan "-la/-le" eklerinin sonuna "-n" sesi getirilmez ("paraylan" değil "parayla", "babamlan" değil "babamla", "benimlen" değil "benimle").', ('parayla', 'babamla', 'benimle', 'onunla')),
    ('dy_st_kosesini_yazmak', 'style', 'köşe(?:m[i]|n[i]|sini|mizi|nizi|lerini)\\s+yaz(?:a(?:ma|bil)|ıyor|acak|acağ|d[ıu]|mış|ar|s[ıa]|m[aı])[a-zçğıöşü]*', 'Anlatım hatası: "köşesini yazmak" yerine "yazısını yazmak" kullanın.', 'Gazete sütunu anlamındaki "köşe" yazılmaz, köşedeki "yazı" yazılır; "köşesini yazmak" yerine "yazısını yazmak" veya "köşe yazısını yazmak" denmelidir.', ('yazısını yaz-', 'köşe yazısını yaz-')),
    ('dy_typo_kose_yazisi', 'grammar', '(?:köşeyazar[a-zçğıöşü]*|köşeyazı[a-zçğıöşü]*)', 'Yazım hatası: "köşe yazısı" ve "köşe yazarı" ayrı yazılır.', '"Köşe yazısı" ve "köşe yazarı" tamlamaları ayrı yazılır.', ('köşe yazarı', 'köşe yazısı')),
    ('dy_st_sayfalik_dava', 'style', '(?:(?:\\d+|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin)\\s+)+sayfalık\\s+dava(?!\\s+(?:dilekçe|dosya|metn|metin|karar|rapor|tutana|evrak|belge|savunma|kitab|kitap|konu)[a-zçğıöşü]*)', 'Eksik sözcük: "... sayfalık dava" yerine "... sayfalık dava dilekçesi/dosyası" kullanın.', 'Sayfalarla ölçülen şey "dava" değil "dava dilekçesi" veya "dava dosyası"dır.', ('dava dilekçesi', 'dava dosyası')),
    ('dy_gr_amir_kilmak', 'grammar', '(?<=m[ae]s[ıi]n[ıi]\\s)amir\\s+kıl[a-zçğıöşü]*', 'Hatalı fiil kullanımı: "amir kılıyor" yerine "amirdir" kullanın.', 'Emredici anlamındaki "amir" sözcüğü "kılmak" yardımcı fiiliyle "amir kılıyor" biçiminde kullanılmaz; hukuk dilinde "amirdir", "hükmünü koymaktadır" veya "emretmektedir" denir.', ('amirdir', 'hükmünü koymaktadır', 'emretmektedir')),
    ('dy_tdk_yiddish', 'turkish_word', 'yiddish', 'Yabancı yazım: "Yiddish" yerine "Yidiş" veya "Yahudi Almancası" kullanın.', 'Türkçe metinlerde İngilizce "Yiddish" yazımı yerine "Yidiş" veya "Yahudi Almancası" kullanılmalıdır.', ('Yidiş', 'Yahudi Almancası')),
    ('dy_tdk_nicosia', 'turkish_word', 'nicosia', 'Yabancı yer adı: "Nicosia" yerine "Lefkoşa" kullanın.', 'Kıbrıs\'ın başkenti için Türkçe metinlerde yabancı "Nicosia" adı yerine "Lefkoşa" kullanılmalıdır.', ('Lefkoşa',)),
    ('dy_gram_fikri_takip_yapmak', 'grammar', 'fikri\\s+takip\\s+yap(?:mak|ma[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|tı[a-zçğıöşü]*|acak[a-zçğıöşü]*|mış[a-zçğıöşü]*|ar[a-zçğıöşü]*|malı[a-zçğıöşü]*|sa[a-zçğıöşü]*)', "'Fikri takip yapmak' yerine 'fikri takibi olmak / fikri takip sahibi olmak' kullanın.", "'Fikri takip' ifadesi 'yapmak' yardımcı fiiliyle kullanılmaz; 'fikri takibi olmak' veya 'fikri takip sahibi olmak' denir.", ('fikri takibi olmak', 'fikri takip sahibi olmak')),
    ('dy_typo_buut', 'grammar', 'buğut[a-zçğıöşü]*', 'Yazım hatası: "buğut" değil, "buut" (veya "boyut") yazılmalıdır.', '"Boyut, uzunluk" anlamındaki sözcüğün doğru yazımı "buğut" değil, "buut"tur (günümüzde yaygın olarak "boyut" kullanılır).', ('buut', 'boyut')),
    ('dy_st_zurefanin_duskunu', 'style', 'zürafanın\\s+düşkünü', 'Deyim hatası: "zürafanın düşkünü" değil, "zürefanın düşkünü"dür.', 'Deyimdeki sözcük hayvan adı olan "zürafa" değil, "zarifler, kibarlar" anlamındaki "zürefa / zürefâ"dır.', ('zürefanın düşkünü', 'zürefânın düşkünü')),
    ('dy_gr_hakaretlesmek', 'grammar', '(?:hakaretleş|kavgalaş)[a-zçğıöşü]+', 'Yanlış işteş fiil türetimi', '"Hakaret etmek" ve "kavga etmek"ten "hakaretleşmek" veya "kavgalaşmak" gibi işteş fiiller türetilemez; bunun yerine "küfürleşmek" veya "sövüşmek" kullanılmalıdır.', ('küfürleşmek', 'sövüşmek')),
    ('dy_typo_ekumanik', 'grammar', 'ekümanik', 'Doğru yazım: ekümenik', 'Sözcüğün doğru yazımı "ekümanik" değil, "ekümenik"tir.', ('ekümenik',)),
    ('dy_tdk_konspiratif', 'turkish_word', 'konspiratif', 'Yabancı türetim yerine Türkçe karşılık kullanın', 'Yabancı dillere öykünülerek türetilen "konspiratif" sözcüğü yerine Türkçede yerleşik "komplocu", "entrikacı" veya "komployla ilişkili" karşılıkları kullanılmalıdır.', ('komplocu', 'entrikacı', 'komployla ilişkili')),
    ('dy_tdk_ilizyone', 'turkish_word', 'il[iü]zyone', 'Uydurma yabancı sıfat: ilizyone', '"İllüzyon" sözcüğünden bozularak uydurulan "ilizyone" yerine Türkçede anlaşılır "yanılsamalı" veya "aldatıcı" gibi sözcükler kullanılmalıdır.', ('yanılsamalı', 'aldatıcı')),
    ('dy_colloc_tekaut_asker', 'grammar', 'tekaüt(?=\\s+asker[a-zçğıöşü]*)', 'Doğrusu: mütekait / emekli asker', '"Tekaüt" emeklilik durumunu bildiren isimdir, sıfat olanı "mütekait"tir; bu nedenle "tekaüt asker" değil "mütekait asker" veya "emekli asker" denmelidir.', ('mütekait', 'emekli')),
    ('dy_typo_usturlop', 'turkish_word', 'usturlop(?:lu)?', 'Doğrusu: usturuplu', '"Ölçülü, derli toplu, uygun" anlamındaki sözcüğün doğru biçimi "usturlop" değil, "usturuplu"dur.', ('usturuplu',)),
    ('dy_tavsiye_vermek', 'style', 'tavsiye(?:ler)?\\s+ver(?:m[ae]|d[iı]|iy|ir|ec[ae][kğ]|miş|en|ip|erek|ebil|eyim|elim|iniz|in|sin)[a-zçğıöşü]*', '‘tavsiyede bulunmak’ / ‘tavsiye etmek’', 'Türkçede ‘tavsiye vermek’ yerine ‘tavsiyede bulunmak’ veya ‘tavsiye etmek’ kullanılır (Dil Yâresi).', ('tavsiyede bulunmak', 'tavsiye etmek')),
    ('dy_tdk_billboard', 'turkish_word', 'billboard[a-zçğıöşü]*', '"billboard" yerine "bilbord" veya "afiş" kullanın', 'İngilizce "billboard" sözcüğü yabancı imlasıyla yazılmamalı; Türkçe yazımı olan "bilbord" veya Türkçe karşılığı "afiş" tercih edilmelidir.', ('bilbord', 'afiş')),
    ('dy_gr_korutmak', 'grammar', 'korut(?:m[ae]|t[uü]|uyor|ur|acak|acağ|muş|up|arak|an|ul)[a-zçğıöşü]*', 'Uydurma fiil: korutmak', 'Türkçede "korutmak" diye bir ettirgen fiil yoktur; yerine "korumak", "koruma altına almak" veya "korunmasını sağlamak" kullanılmalıdır.', ('korumak', 'koruma altına almak', 'korunmasını sağlamak')),
    ('dy_gr_dakikcilik', 'grammar', 'dakikçili(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]+)', 'Doğrusu: dakiklik', '"Dakik" sıfatından türetilen isim "dakikçilik" değil, "dakiklik"tir.', ('dakiklik',)),
    ('dy_tdk_ex_sevgili', 'turkish_word', 'ex(?=[\\s-]+(?:sevgili|eş|koca|karı|aşk|patron|başkan|bakan|manita|arkadaş|nişanlı|ortak)[a-zçğıöşü]*)', '"ex" yerine "eski" kullanın', 'Latince "ex" önekiyle "ex sevgili" gibi melez ifadeler kurulmamalı, yerine Türkçe "eski" sözcüğü kullanılmalıdır.', ('eski',)),
    ('dy_typo_ataki', 'grammar', 'atakı(?:n[aı]|nda[n]?|yla)?', 'Ünsüz yumuşaması: atağı', '"Atak" sözcüğü ünlüyle başlayan ek aldığında ünsüz yumuşamasına uğrar; "atakı" değil "atağı" yazılır.', ('atağı',)),
    ('dy_typo_oligopolis', 'grammar', 'oligopolis[a-zçğıöşü]*', 'Doğru yazım: oligopol', 'Terimin Türkçedeki doğru yazımı İngilizceden etkilenmiş "oligopolis" değil, "oligopol"dür (ek aldığında "oligopolü").', ('oligopol', 'oligopolü')),
    ('dy_colloc_esarete_teslim', 'style', 'esarete\\s+teslim\\s+ol[a-zçğıöşü]*', 'Doğrusu: esarete mahkûm olmak', '"Esaret" sözcüğüyle "teslim olmak" değil, "mahkûm olmak" (veya "mahkûm etmek") fiili kullanılır.', ('esarete mahkûm olmak',)),
    ('dy_gr_tezatlik', 'grammar', 'tezatlı(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]+)', 'Doğrusu: tezat / karşıtlık', '"Tezat" zaten "karşıtlık" anlamında bir isim olduğundan "-lık" eki getirilerek "tezatlık" türetilemez; "tezat" veya "karşıtlık" kullanılmalıdır.', ('tezat', 'karşıtlık')),
    ('dy_tdk_polemisist', 'turkish_word', 'polemisi(?:st[a-zçğıöşü]*|zm[a-zçğıöşü]*)', 'Doğrusu: polemikçi', 'Sözlüklerde bulunmayan uydurma "polemisist/polemisizm" yerine Türkçede yerleşik "polemikçi" (ve "polemikçilik") kullanılmalıdır.', ('polemikçi', 'polemikçilik')),
    ('dy_tdk_peryot', 'turkish_word', 'peryo(?:t[a-zçğıöşü]*|d[a-zçğıöşü]+)', '"peryot" yerine "dönem / süre" (veya "periyot") kullanın', '"Peryot" yerine Türkçe "dönem" veya "süre" karşılıkları (ya da doğru yazımıyla "periyot") kullanılmalıdır ("detay" zaten tdk_detay kuralında kapsanmaktadır).', ('dönem', 'süre', 'periyot')),
    ('dy_typo_hakkari', 'grammar', 'hakkari', 'Doğru yazım: Hakkâri', 'TDK Yazım Kılavuzu\'na göre il adı ince ve uzun "a"yı göstermek üzere düzeltme işaretiyle "Hakkâri" şeklinde yazılır ("erkan" ise yaygın erkek adı "Erkan"la çakışacağından yalnızca "Hakkari" denetlenmektedir).', ('Hakkâri',)),
    ('dy_typo_tacir_edilmek', 'turkish_word', 'tacir\\s+(?:ed(?:il|iy|ec[ae][kğ]|er|en|ip|erek|ebil)|et(?:m[ae]|t[iı]|miş|sin))[a-zçğıöşü]*', 'Doğrusu: taciz edilmek / etmek', '"Taciz" yerine ses benzerliğiyle "tacir edilmek/etmek" biçiminde sözcük oyunu veya yazım hatası yapılmamalıdır; doğrusu "taciz edilmek/etmek"tir.', ('taciz edilmek', 'taciz etmek')),
    ('dy_idiom_ucun_biri', 'style', 'üçün\\s+biri(?:ni)?', 'Kaba argo deyim; "hiçbir şey" kullanın', '"Üçün biri" deyimi argoda kaba bir anlam taşır; "hiçbir şey yok" anlamında kullanılmamalıdır.', ('hiçbir şey', 'elde avuçta bir şey')),
    ('dy_typo_carcaloz', 'turkish_word', 'carcaloz[a-zçğıöşü]*', 'Doğrusu: cavalacoz', '"Değersiz, uyduruk" anlamındaki sözcüğün ölçünlü yazımdaki biçimi "carcaloz" değil, "cavalacoz"dur.', ('cavalacoz',)),
    ('dy_idiom_zulfikara_dokun', 'style', "zülfik[aâ]r'?a(?=\\s+dokun)", 'Doğrusu: zülfiyâre dokunmak', 'Güçlü birini veya makamı gücendirecek söz söyleme anlamındaki deyim "zülfikâra dokunmak" değil, "zülfiyâre dokunmak"tır.', ('zülfiyâre',)),
    ('dy_typo_adet_circumflex', 'grammar', 'adet(?=\\s+(?:sancısı|ağrısı|kanaması|dönemi|düzensizliği|gecikmesi|görme[a-zçğıöşü]*|gör[a-zçğıöşü]*|edin[a-zçğıöşü]*|h[aâ]line|merak[ıi]))', 'Bu anlamda düzeltme işaretiyle: âdet', '"Sayı" anlamındaki "adet" düzeltme işaretsiz, "alışkanlık, töre" ve "ay hali/regl" anlamındaki "âdet" ise düzeltme işaretiyle yazılır.', ('âdet',)),
    ('dy_tdk_enstrumantal', 'turkish_word', 'enstrüm[ae]ntal[a-zçğıöşü]*', "'enstrümantal' → 'çalgı' / 'saz'", "Yabancı kökenli 'enstrümantal' yerine Türkçe 'çalgı', 'saz' veya 'çalgısal' kullanılması önerilir.", ('çalgı', 'saz', 'çalgısal')),
    ('dy_typo_exper', 'grammar', 'exper(?:i(?:n[a-zçğıöşü]*)?|li(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]+)|ler[a-zçğıöşü]*)', '"x" harfi yerine "ks" ile yazın: eksper', 'Türk alfabesinde "x" harfi bulunmadığından "experi/experlik" biçiminde değil, "eksperi/eksperlik" (veya "uzmanı") biçiminde yazılmalıdır.', ('eksperi', 'eksperlik', 'uzmanı')),
    ('dy_typo_daphane', 'grammar', 'daphane', 'Doğru yazım: Darphane', 'Sözcüğün ve kurum adının doğru yazımı "Daphane" değil, "Darphane"dir.', ('Darphane',)),
    ('dy_gr_tedavul_para', 'grammar', 'tedavül(?=\\s+(?:para|banknot))', 'Doğrusu: tedavüldeki para', '"Tedavül" bir durum adı olduğundan doğrudan sıfat gibi "tedavül para" tamlaması kurulamaz; doğrusu "tedavüldeki para"dır.', ('tedavüldeki',)),
    ('dy_gr_ince_l_uyumu', 'grammar', "(?:radikal|general|lokal|metal|pastoral|total)(?:'?(?:da(?:ki)?|dan|lar[a-zçğıöşü]*|ın|ı(?:n[aı]|nda[n]?|yla)?|a))", 'İnce "l" sonrası ince ünlülü ek gelmelidir (-de/-deki/-e/-i/-ler)', 'Sonunda ince "l" sesi bulunan "radikal, general, lokal, metal, pastoral, total" gibi sözcüklere gelen ekler ince ünlülü olur ("Radikal\'daki" değil "Radikal\'deki").', ()),
    ('dy_idiom_umuru_olmamak', 'style', 'umur(?:um|un|u|umuz|unuz|ları)(?:\\s+(?:bile|dahi))?\\s+(?:ol(?:ma[a-zçğıöşü]*|du|muş|ur|acak|sa)|değil[a-zçğıöşü]*)', 'Doğrusu: umurunda olmamak / umurunda değil', '"Kimsenin umuru olmadı" biçiminde kullanılmaz; deyimin doğru kalıbı "umurunda olmamak / umurunda değil" veya "umur etmemek"tir.', ('umurunda olmamak', 'umurunda değil')),
    ('dy_typo_yabanci_ad_kaynastirma', 'grammar', "(?:[a-zçğiöşüa-zçğıöşü]+ie|monsieur)'(?:i|e|in|ı|a|ın|ü|ün)", 'Okunuşa göre kaynaştırma harfi "y" kullanın (\'yi/\'ye/\'yü)', 'Yabancı özel adlara Türkçe ek getirilirken yazılışı değil okunuşu esas alınır; ünlü sesle biten "Alliot-Marie" veya "Monsieur" gibi adlara ünlüyle başlayan ek getirilirken araya "y" kaynaştırma ünsüzü konur ("Monsieur\'yü", "Alliot-Marie\'yi").', ()),
    ('dy_tdk_seyrfilmenam', 'turkish_word', 'seyr[\\s-]*fi[\\s-]*l[\\s-]*men[aâ]m[a-zçğıöşü]*|seyr[\\s-]*filmen[aâ]m[a-zçğıöşü]*', '"seyrfilmenam" yerine "uyurgezerlik" kullanın', 'Karşılığı yerleşmiş eskimiş "seyr-fi-l-menâm / seyrfilmenam" yerine Türkçe "uyurgezerlik" sözcüğü kullanılmalıdır.', ('uyurgezerlik',)),
    ('dy_sp_siyga', 'grammar', 'sîga(?:y[aı]|s[ıi](?:n[aı])?|da|dan)?|siga(?:ya|y[ıi]|s[ıi](?:n[aı])?|da|dan)', "'siga/sîga' yerine 'sıyga' yazın", "Sözcüğün günümüz Türkçesindeki doğru yazımı 'siga' veya 'sîga' değil, 'sıyga'dır.", ('sıyga',)),
    ('dy_gr_muzevirci', 'grammar', 'müzevirci(?:ler[a-zçğıöşü]*|ye|yi|de|den|nin|si[a-zçğıöşü]*|m|n|dir)?', "'müzevirci' yerine 'müzevir' veya 'ispiyoncu' kullanın", "Zaten kişi bildiren 'müzevir' sözcüğüne '-ci' eki getirilerek 'müzevirci' türetilmesi yanlıştır.", ('müzevir', 'ispiyoncu')),
    ('dy_sp_parekende', 'grammar', 'parekende[a-zçğıöşü]*', "'parekende' → 'perakende'", "'Parekende' yazımı yanlıştır; doğrusunun 'perakende' biçiminde yazılması gerekir.", ('perakende',)),
    ('dy_sp_debbah', 'grammar', 'debbah[a-zçğıöşü]*', "'debbah' → 'debbağ' / 'tabak'", "'Debbah' yazımı yanlıştır; doğrusu 'debbağ' veya 'tabak'tır.", ('debbağ', 'tabak')),
    ('dy_st_erkek_bayan', 'style', '(?:erkek(?:ler)?(?:\\s+(?:ve|veya|ile)\\s+|\\s*[,/]\\s*)bayan(?:lar)?|bayan(?:lar)?(?:\\s+(?:ve|veya|ile)\\s+|\\s*[,/]\\s*)erkek(?:ler)?)', "'erkek ve bayan' yerine 'erkek ve kadın' veya 'bay ve bayan' kullanın", "Cinsiyet eşleştirmesinde 'erkek' ile birlikte 'bayan' değil 'kadın' (veya 'bay ve bayan') kullanılmalıdır.", ('erkek ve kadın', 'bay ve bayan')),
    ('dy_st_aza_kanaat_getirmek', 'style', '(?:aza|azıyla)\\s+kanaat\\s+getir[a-zçğıöşü]*', "'aza kanaat getirmek' → 'aza kanaat etmek'", "'Yetinmek' anlamında 'kanaat getirmek' değil 'kanaat etmek' deyimi kullanılır.", ('aza kanaat etmek', 'azıyla kanaat etmek')),
    ('dy_gr_olmak_cekap_tahliye', 'grammar', '(?:(?:check-up|çekap)\\s+(?:ol(?:mak|ma[a-zçğıöşü]*|un[a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|uyor[a-zçğıöşü]*|ur[a-zçğıöşü]*|an|ıp)|ed(?:il[a-zçğıöşü]*|en))|tahliye\\s+ol(?:mak|ma[a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|uyor[a-zçğıöşü]*|ur[a-zçğıöşü]*|an|ıp))', "Yanlış 'olmak' yardımcı fiili kullanımı", "'Çekap olmak/edilmek' yerine 'çekap yaptırmak/çekaptan geçmek'; 'tahliye olmak' yerine 'tahliye edilmek' kullanılmalıdır.", ('çekap yaptırmak', 'çekaptan geçmek', 'tahliye edilmek')),
    ('dy_tdk_check_up_bypass', 'turkish_word', "(?:check-up|by-pass)(?:['’][a-zçğıöşü]+)?", "'check-up' / 'by-pass' → 'çekap' / 'baypas'", "Dile yerleşmiş yabancı sözcükler özgün imlalarıyla değil, Türkçe yazım kurallarına göre ('çekap', 'baypas') yazılmalıdır.", ('çekap', 'baypas')),
    ('dy_st_bismillah_getirmek', 'style', '(?:bismillah|besmele)\\s+getir[a-zçğıöşü]*', "'bismillah/besmele getirmek' → 'bismillah demek / besmele çekmek'", "'Bismillah' ve 'besmele' sözcükleri 'getirmek' ile değil, 'demek' veya 'çekmek' fiilleriyle kullanılır.", ('bismillah demek', 'besmele çekmek')),
    ('dy_attariye', 'grammar', '(?:attariye|aktariyeci)[a-zçğıöşü]*', '‘aktar’ / ‘aktariye’', 'TDK’ye göre doğru biçimleri ‘aktar’ ve ‘aktariye’dir (‘attariye’ değil).', ('aktar', 'aktariye')),
    ('dy_sp_faniyyet', 'grammar', 'f[aâ]niyyet[a-zçğıöşü]*', "'faniyyet' → 'fanilik'", "Sözlüklerde yer almayan 'faniyyet' yerine Türkçe 'fanilik' sözcüğü kullanılmalıdır.", ('fanilik',)),
    ('dy_st_kazanc_almak', 'style', 'kazanç\\s+al(?:mak|ma[a-zçğıöşü]*|dı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|ır[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıp|arak)', "'kazanç almak' → 'kazanç elde etmek' / 'kazanç sağlamak'", "'Kazanç' için 'almak' fiili kullanılmaz; 'kazanç elde etmek' veya 'kazanç sağlamak' denmelidir.", ('kazanç elde etmek', 'kazanç sağlamak')),
    ('dy_st_edi_budu', 'style', 'edi\\s+budu', "'edi budu' → 'eti ne, budu ne'", "Deyimin doğrusu 'edi budu' değil, 'eti ne, budu ne'dir.", ('eti ne, budu ne',)),
    ('dy_tdk_sponsor', 'turkish_word', 'sponsor[a-zçğıöşü]*', "'sponsor' → 'destekçi' / 'destekçilik'", "Yabancı kökenli 'sponsor' sözcüğü yerine Türkçe 'destekçi' veya 'destekçilik' önerilir.", ('destekçi', 'destekçilik')),
    ('dy_st_mucize_cikarmak', 'style', 'mucize(?:ler[ia]?)?\\s+çıkar(?:mak|ma[a-zçğıöşü]+|dı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|ır[a-zçğıöşü]*|mış[a-zçğıöşü]*|an|ıp|arak|t[a-zçğıöşü]*)', "'mucize çıkarmak' → 'mucize göstermek' / 'mucize yaratmak'", "Türkçede 'mucize çıkarmak' deyimi yoktur; doğrusu 'mucize göstermek' veya 'mucize yaratmak'tır.", ('mucize göstermek', 'mucize yaratmak')),
    ('dy_st_muteakip_kereler', 'style', 'müteakip\\s+(?:kereler[a-zçğıöşü]*|defalar[a-zçğıöşü]*)', "'müteakip kereler' → 'müteaddit kereler' / 'defalarca'", "'Birçok kez' anlamında 'müteakip kereler/defalar' denmez; doğrusu 'müteaddit kereler', 'kaç kere' veya 'defalarca'dır.", ('müteaddit kereler', 'kaç kere', 'defalarca')),
    ('dy_gr_ayiye', 'grammar', 'ayıye[a-zçğıöşü]*', "'ayıye' → 'dişi ayı'", "Türkçe 'ayı' sözcüğüne Arapça dişilik eki '-e' getirilerek 'ayıye' türetilemez; doğrusu 'dişi ayı'dır.", ('dişi ayı',)),
    ('dy_sp_pur_i_pak', 'grammar', 'pur-?i\\s*pak[a-zçğıöşü]*', "'pur-i pak' → 'pirüpak'", "'Pur-i pak' yazımı yanlıştır; bileşik sıfatın doğru yazımı 'pirüpak'tır.", ('pirüpak',)),
    ('dy_tdk_turbulans', 'turkish_word', 'türbülans[a-zçğıöşü]*', "'türbülans' → 'burgaç'", "Yabancı kökenli 'türbülans' yerine Türkçe 'burgaç' sözcüğünün kullanılması tercih edilmelidir.", ('burgaç',)),
    ('dy_st_sayi_puanli', 'style', '\\d+\\s+puanlı', "'puanlı' → 'puanlık'", "Değer ve ölçü bildiren tamlamalarda '-lı' yerine '-lık' eki ('20 puanlık') tercih edilmelidir.", ('puanlık',)),
    ('dy_sp_psikopos_piskolog', 'grammar', '(?:psikopos[a-zçğıöşü]*|piskolo[gğ][a-zçğıöşü]*)', "'psikopos/piskolog' → 'piskopos/psikolog'", "Ses göçüşmesi sonucu oluşan 'psikopos' ve 'piskolog' yazımları yanlıştır; doğruları 'piskopos' ve 'psikolog'dur.", ('piskopos', 'psikolog')),
    ('dy_sp_alay_i_vala', 'grammar', '(?:[aâ]l[aâ]yuv[aâ]l[aâ]|(?:âl[aâ]y|alây)-?ı\\s*v[aâ]l[aâ])', "'âlâyuvâlâ/âlây-ı vâlâ' → 'alay-ı vâlâ'", "Deyimin doğru yazımı 'âlâyuvâlâ' veya 'âlây-ı vâlâ' değil, 'alay-ı vâlâ'dır.", ('alay-ı vâlâ',)),
    ('dy_gr_icraatlar', 'grammar', 'icraatlar[a-zçğıöşü]*', "'icraatlar' → 'icraat'", "'İcraat' zaten çoğul bir sözcük olduğundan 'icraatlar' biçiminde yeniden çoğullaştırılması yanlıştır.", ('icraat',)),
    ('dy_tesrif_etmek_hali', 'grammar', "(?:[a-zçğıöşü]+(?:[ıiuü]m[ıiuü]?z|l[ae]r[ıi]n)[ae]|[a-zçğıöşü]+['’]y?[ae]|buraya|oraya|şuraya|nereye|bize|size)\\s+teşrif\\s+(?:et|ed)[a-zçğıöşü]*", '‘teşrif etmek’ -i hâliyle kullanılır', '‘Teşrif etmek’ (onurlandırmak) geçişli olduğundan -i hâliyle kurulur (örn. ‘şehrimizi teşrif etti’, ‘evimizi teşrif edin’).', ('…i teşrif etmek',)),
    ('dy_st_dedigi_dedik_otturdugu', 'style', 'dediği\\s+dedik[,\\s]+öttürdüğü\\s+düdük', "'dediği dedik, öttürdüğü düdük' → 'dediği dedik, çaldığı düdük'", "Deyimin kalıbı 'dediği dedik, çaldığı düdük'tür; 'öttürdüğü düdük' biçiminde değiştirilmemelidir.", ('dediği dedik, çaldığı düdük',)),
    ('dy_st_aclik_bastirdi', 'style', '(?:açlık\\s+bastır(?:dı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|ır[a-zçğıöşü]*|acak[a-zçğıöşü]*|acağ[a-zçğıöşü]*|mış[a-zçğıöşü]*|ınca|ıp|sa[a-zçğıöşü]*)|açlığın\\s+bastır(?:ması[a-zçğıöşü]*|dığı[a-zçğıöşü]*))', "'açlık bastırdı' yerine 'açlığı bastırmak' yapısını kullanın", "Açlık beklenmedik dış etken gibi 'bastırmaz'; doğrusu 'açlığı/açlığını bastırmak'tır.", ('açlığını bastırmak', 'açlığımızı bastırırız')),
    ('dy_yemek_yenildi', 'grammar', '(?:yeme[kğ][a-zçğıöşü]*|kahvaltı(?:lar)?|pasta(?:lar)?|ekmek(?:ler)?|çorba(?:lar)?|pilav|köfte(?:ler)?|börek(?:ler)?|tatlı(?:lar)?)\\s+(?:\\S+\\s+){0,3}yenil(?:di[a-zçğıöşü]*|miş[a-zçğıöşü]*|iyor[a-zçğıöşü]*|ir[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|mesi[a-zçğıöşü]*)', '‘yendi’ (‘yenildi’ mağlup oldu demektir)', '‘Yemek’ fiilinin edilgeni ‘yenmek’tir (yendi); ‘yenilmek’ yarışmada mağlup olmak anlamına gelir.', ('yendi',)),
    ('dy_st_ter_bosaldi', 'style', 'ter(?:ler)?\\s+boşal(?:dı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|mış[a-zçğıöşü]*|ır[a-zçğıöşü]*|acak[a-zçğıöşü]*|ınca|ıp)', "'ter boşaldı' → 'ter boşandı'", "Terin birdenbire ve bolca akması durumunda 'boşaldı' değil 'boşandı' fiili kullanılır.", ('ter boşandı',)),
    ('dy_sp_laakal', 'grammar', 'l[aâ](?:-|\\s+)akal', "'la-akal' → 'laakal'", "'Hiç olmazsa, en azından' anlamındaki 'laakal' sözcüğü bitişik yazılır.", ('laakal',)),
    ('dy_sp_kahkul', 'grammar', 'k[aâ]hkül[a-zçğıöşü]*', "'kahkül/kâhkül' → 'kâkül'", "Sözcüğün doğru yazımı 'kahkül' veya 'kâhkül' değil, h'siz olarak 'kâkül'dür.", ('kâkül', 'kâküllü')),
    ('dy_gr_hicbir_cogul', 'grammar', 'hiçbir\\s+(?!(?:dolar|fular|yular|kiler|keler|solar|bipolar|kapiler|[a-zçğıöşü]*üler)(?:[ıiae]|d[ae]n?|[ıi]n)?\\b)[a-zçğıöşü]{2,}l[ae]r(?:[ıiae]|d[ae]n?|[ıi]n|c[ae]|[ıi]m[ıi]z[a-zçğıöşü]*|[ıi]n[ıi]z[a-zçğıöşü]*)?', "'hiçbir' ile birlikte çoğul eki kullanmayın", "'Hiçbir' belgisiz sıfatıyla kurulan tamlamalarda ad tekil kalır, çoğul eki almaz.", ('ismi tekil kullanın (ör. hiçbir tahmine)',)),
    ('dy_st_tazminat_cezasi', 'style', 'tazminat\\s+ceza(?:sı[a-zçğıöşü]*|ları[a-zçğıöşü]*)', "'tazminat cezası' → 'tazminat' veya 'ceza'", "'Tazminat' ve 'ceza' farklı yaptırımlar olduğundan 'tazminat cezası' biçiminde birlikte kullanılmaları yanlıştır.", ('tazminat', 'ceza')),
    ('dy_id_ilk_ve_tek_defa', 'style', 'ilk\\s+ve\\s+tek\\s+defa', "'ilk ve tek defa' yerine 'ilk ve son defa' kullanın", "Bir olayın bir kez yaşanıp bir daha tekrarlanmadığını anlatan deyimin doğrusu 'ilk ve tek defa' değil, 'ilk ve son defa'dır.", ('ilk ve son defa',)),
    ('dy_sp_maun', 'grammar', 'ma[hğ]un(?:un|u|a|da|dan|la|lar[a-zçğıöşü]*)?', "'mahun/mağun' yerine 'maun' yazın", "Günümüz yazım kılavuzlarında 'mahun' ve 'mağun' biçimleri yerine 'maun' yazımı geçerlidir.", ('maun',)),
    ('dy_sp_antreman', 'grammar', 'antreman[a-zçğıöşü]*', "'antreman' yerine 'antrenman' yazın", "Sözcüğün doğru yazımı 'antreman' değil, 'n' harfiyle 'antrenman'dır.", ('antrenman',)),
    ('dy_col_olum_yildonumu_kutla', 'style', 'ölüm(?:ünün)?\\s+(?:\\d+\\.\\s+)?y[ıi]l\\s*dönüm(?:ü|ünü|leri|lerini)\\s+kutla[a-zçğıöşü]*', "Ölüm yıl dönümü 'kutlanmaz', 'anılır'", "'Kutlamak' fiili mutlu olaylar için kullanılır; ölüm yıl dönümleri kutlanmaz, anılır.", ('ölüm yıl dönümünde anmak',)),
    ('dy_tdk_derive', 'turkish_word', 'derive(?:ler(?:i|ini)?|si(?:ni)?|ye|de|den)?', "'derive' yerine 'türev' kullanın", "Fransızca kökenli 'derive' sözcüğü yerine Türkçe 'türev' karşılığı kullanılmalıdır.", ('türev',)),
    ('dy_col_mevhum_mefhum', 'grammar', '(?:aile|zaman|mek[aâ]n|hukuk|ahl[aâ]k|devlet|adalet|değer|saygı|sorumluluk|para|vatan|millet|özgürlük|eşitlik|namus)\\s+mevhum(?:u|unu|una|unda|undan)?', "Kavram anlamında 'mevhum' değil 'mefhum' kullanın", "'Mevhum' 'kuruntuya dayanan' demektir; 'kavram' anlamındaki sözcük ise 'mefhum'dur.", ('mefhumu',)),
    ('dy_col_irtihal_intihal', 'grammar', '(?:akademik|bilimsel|edeb[iî]|şiir|tez|makale|kitap|fikir|eser)\\s+irtihal[a-zçğıöşü]*|irtihal\\s+(?:yap[a-zçğıöşü]*|suç[a-zçğıöşü]*|skandal[a-zçğıöşü]*|iddia[a-zçğıöşü]*)', "Aşırma anlamında 'irtihal' değil 'intihal' kullanın", "'İrtihal' göçme/ölme demektir; başkasına ait eseri aşırma anlamındaki sözcük 'intihal'dir.", ('intihal',)),
    ('dy_sp_izrayil', 'grammar', "[ii]zrayil(?:['’]?[a-zçğıöşü]+)?", "'İzrayil' yerine 'İsrail' yazın", "Ülke ve halk adının doğru yazılışı 'İzrayil' değil, 'İsrail'dir.", ('İsrail',)),
    ('dy_col_populere_etmek', 'grammar', 'popülere\\s+(?:et|ed|eyle)[a-zçğıöşü]*', "'popülere etmek' yerine 'popülarize etmek' kullanın", "'Halka yaymak, sevdirmek' anlamındaki doğru karşılık 'popülere etmek' değil, 'popülarize etmek'tir.", ('popülarize etmek',)),
    ('dy_col_hakli_rekabet', 'style', 'haklı\\s+rekabet[a-zçğıöşü]*', "'haklı rekabet' yerine bağlama göre 'adil rekabet' veya 'haksız rekabet' kullanın", "Hukuk ve ekonomi dilinde 'haksız rekabet' veya 'adil/meşru rekabet' kullanılır; 'haklı rekabet' ifadesi uygun değildir.", ('adil rekabet', 'haksız rekabet')),
    ('dy_sp_buldog', 'grammar', 'buldog(?:u|un|a|da|dan|lar[a-zçğıöşü]*)?', "'buldog' yerine 'buldok' yazın", "Sözcüğün Türkçedeki doğru yazımı sonu 'k' ile 'buldok'tur.", ('buldok',)),
    ('dy_id_goz_var_izan_var', 'style', 'göz\\s+var[,]?\\s+nizam\\s+var', "'Göz var nizam var' yerine 'Göz var izan var' kullanın", "Deyimin doğrusu 'Göz var nizam var' değil, 'Göz var izan var'dır.", ('göz var izan var',)),
    ('dy_col_hurriyeti_tahdit', 'grammar', 'hürriyet(?:i|ini)\\s+tehdit\\s+(?:suç[a-zçğıöşü]*|dava[a-zçğıöşü]*|ceza[a-zçğıöşü]*|madde[a-zçğıöşü]*|fiil[a-zçğıöşü]*)', "Hukuk terimi olarak 'hürriyeti tehdit' yerine 'hürriyeti tahdit' kullanın", "Hukuk terimi olarak suçun adı 'hürriyeti tehdit' değil, 'sınırlama' anlamındaki 'hürriyeti tahdit'tir.", ('hürriyeti tahdit',)),
    ('dy_col_izhar_emri', 'grammar', 'izhar\\s+(?:emri(?:ni|ne|nde|nden)?|müzekkeresi(?:ni|ne)?|kararı(?:nı|na)?)', "'izhar emri' yerine 'ihzar emri' kullanın", "'Hazır bulundurma' anlamındaki hukuk terimi 'izhar emri' değil, 'ihzar emri'dir.", ('ihzar emri',)),
    ('dy_col_esgal_eskal', 'grammar', '(?:şüpheli|zanlı|fail|saldırgan|hırsız|katil|kişi|şahs|yüz|dış|kılık|robot)[a-zçğıöşü]*\\s+eşgal(?:i|ini|ine|inde)?|eşgal(?:i|ini|ine)?\\s+(?:belirle|tespit|tanım|tarif|ver|çiz|bilgi|uy[a-zçğıöşü]*|benze|kayd|kayıt)[a-zçğıöşü]*', "Dış görünüş anlamında 'eşgal' yerine 'eşkal' kullanın", "'Dış görüntü, kılık, biçim' anlamındaki sözcük 'eşgal' değil, 'eşkal'dir.", ('eşkal',)),
    ('dy_gr_iki_zevat', 'grammar', '(?:iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|birkaç|birçok|pek\\s+çok|\\d+)\\s+zevat[a-zçğıöşü]*|zevatlar[a-zçğıöşü]*', "'zevat' çoğul olduğu için sayı sıfatı veya '-lar' eki almadan kullanılmalıdır", "'Zevat' sözcüğü zaten 'zatlar, kişiler' anlamında çoğul olduğundan sayı sıfatıyla ('iki zevat') veya '-lar' ekiyle ('zevatlar') kullanılmaz.", ('bu zevat', 'kişi')),
    ('dy_sp_illa_nihayet', 'grammar', 'ill[aâ]\\s+nihayet', "'illa nihayet' yerine 'ilanihaye' veya 'ille velakin' kullanın", "'İlla nihayet' diye bir deyiş yoktur; 'sonuna kadar' anlamında 'ilanihaye' veya 'gelgelelim' anlamında 'ille velakin' kullanılır.", ('ilanihaye', 'ille velakin')),
    ('dy_st_ipinde_degil', 'style', '(?:ipimde|ipinde|ipimizde|ipinizde|iplerinde)\\s+(?:bile\\s+)?değil', "'ipinde değil' yerine 'umurunda değil' kullanın", "'İpinde değil' ifadesi kaba argo çağrışımlı bozuk bir kullanımdır; yerine 'umurunda değil' gibi ifadeler tercih edilmelidir.", ('umurunda değil', 'umursamıyor')),
    ('dy_sp_havlet', 'grammar', 'havlet', "'havlet' yerine 'halvet' yazın", "'Başkasını içeri almadan yalnız kalmak' anlamındaki sözcük 'havlet' değil, 'halvet'tir.", ('halvet',)),
    ('dy_tdk_match_edit_etmek', 'turkish_word', '(?:match|edit)\\s+(?:et|ed|eyle)[a-zçğıöşü]*', "'match/edit etmek' yerine Türkçe karşılık kullanın", "İngilizce 'match, edit' fiillerini 'etmek' yardımcı fiiliyle kullanmak yerine Türkçe karşılıklarını ('eşleştirmek, düzenlemek') kullanın.", ('eşleştirmek', 'düzenlemek')),
    ('dy_id_gogsunu_germek', 'style', 'göğsü(?:nü|mü|müzü|nüzü)\\s+ger(?:mek|me[a-zçğıöşü]*|ece[kğ][a-zçğıöşü]*|iyor[a-zçğıöşü]*|en)', "'göğsünü germek' yerine 'göğsünü kabartmak' veya 'göğüs germek' kullanın", "'Göğsünü germek' diye bir deyim yoktur; bağlama göre 'göğsünü kabartmak', 'göğüs germek' veya 'göğsünü gere gere' kullanılır.", ('göğsünü kabartmak', 'göğüs germek')),
    ('dy_id_keyfe_kederlik', 'grammar', 'keyfe\\s*kederl[iı](?:l[iı])?[kğ][a-zçğıöşü]*', "'keyfe kederlik' yerine 'keyfîlik' kullanın", "'Keyfe keder' önemsiz kusur anlamındadır; keyfî davranma anlamında 'keyfe kederlik' değil, 'keyfîlik' kullanılır.", ('keyfîlik',)),
    ('dy_tdk_zapping', 'turkish_word', 'zapping(?:[ea]|i|de|den|le)?', "'zapping' yerine Türkçe karşılık kullanın", "Yabancı kökenli 'zapping' sözcüğü yerine Türkçe 'kanal değiştirme', 'gezinme' veya 'çekirge' ifadelerini kullanın.", ('kanal değiştirme', 'gezinme', 'çekirge')),
    ('dy_gr_gayet_cidden', 'grammar', 'gayet\\s+cidden', "'gayet cidden' zarfları birlikte kullanılmaz", "Azlık-çokluk zarfı 'gayet' ile 'cidden' zarfı anlamca uyumsuz olduğundan art arda kullanılmaz; ikisinden biri tercih edilmelidir.", ('cidden', 'gayet')),
    ('dy_st_hayret_bir_sey', 'style', 'hayret\\s+bir\\s+şey[a-zçğıöşü]*', "'Hayret bir şey' yerine 'hayret edilecek bir şey' kullanın", "'Hayret bir şey' dilin yapısına aykırı bir kullanımdır; yerine 'hayret edilecek bir şey' veya 'hayret doğrusu' denmelidir.", ('hayret edilecek bir şey', 'hayret doğrusu')),
    ('dy_id_sakinilan_goze', 'style', 'sakınan\\s+göze', "'sakınan göze' yerine 'sakınılan göze' kullanın", "Atasözünün doğrusu etken 'sakınan göze' değil, edilgen 'sakınılan göze çöp batar'dır.", ('sakınılan göze',)),
    ('dy_id_sefasini_surmek', 'style', 'sefa(?:s[ıi]n[ıi]|lar[ıi]n[ıi])\\s+çek[a-zçğıöşü]*', "'sefasını çekmek' yerine 'sefasını sürmek' kullanın", "'Cefa çekilir' ama 'sefa sürülür'; deyimin doğrusu 'sefasını çekmek' değil, 'sefasını sürmek'tir.", ('sefasını sürmek',)),
    ('dy_tr_sisko_talih', 'style', 'şişko\\s+talih', 'İngilizce öykünme ("fat chance"); "böyle bir ihtimal yok" kullanın.', 'İngilizce "fat chance" deyiminin birebir çevirisi olan "şişko talih" ifadesi yerine Türkçedeki "böyle bir ihtimal yok" gibi doğal ifadeler kullanılmalıdır.', ('böyle bir ihtimal yok', 'hiç ihtimal yok')),
    ('dy_sp_havalimani', 'grammar', 'hava\\s+liman(?:ı[a-zçğıöşüâîû]*|lar[a-zçğıöşüâîû]*)', '"Havalimanı" bitişik yazılır.', '"Havalimanı" birleşik sözcüğü TDK Yazım Kılavuzu\'na göre ayrı değil, bitişik yazılır.', ('havalimanı',)),
    ('dy_tr_hat_safhada', 'turkish_word', 'hat\\s+safhada', 'Yazım/sözcük hatası: "had safhada" olmalıdır.', '"Sınır, uç derece" anlamındaki sözcük "hat" (çizgi) değil "had" olduğu için doğru kullanım "had safhada"dır.', ('had safhada',)),
    ('dy_tdk_step_by_step', 'style', 'step[\\s-]+by[\\s-]+step', 'Yabancı ifade yerine "adım adım" kullanın.', 'İngilizce "step by step" ifadesi yerine Türkçedeki "adım adım", "yavaş yavaş" veya "aşama aşama" karşılıkları kullanılmalıdır.', ('adım adım', 'yavaş yavaş', 'aşama aşama')),
    ('dy_idiom_gozune_karartmak', 'grammar', 'göz(?:üm|ün|ümüz|ünüz|lerin)?e\\s+karart[a-zçğıöşüâîû]*', 'Deyim karışıklığı: "gözüne kestirmek" veya "gözünü karartmak".', '"Gözü kararmak" ve "gözüne kestirmek" deyimleri karıştırılmamalıdır; "gözüne karartmak" yerine bağlama göre "gözüne kestirmek", "gözünü karartmak" veya "gözü kararmak" kullanılmalıdır.', ('gözüne kestirmek', 'gözünü karartmak', 'gözü kararmak')),
    ('dy_tr_dikenli_konu', 'style', 'dikenli\\s+konu', 'Yabancı öykünme yerine "sorun" veya "çetrefilli konu" kullanın.', 'Yabancı dillerden birebir çeviri olan "dikenli konu" ifadesi yerine Türkçede "sorun", "çetrefilli konu" veya "hassas konu" denmesi daha uygundur.', ('sorun', 'çetrefilli konu', 'hassas konu')),
    ('dy_idiom_cehenneme_giden_yollar', 'style', 'mezarlığ[aı]\\s+giden\\s+yol(?:lar)?\\s+iyi\\s+niyet\\s+taşlar[ıi]yla', 'Özdeyişin doğrusu "Cehenneme giden yollar iyi niyet taşlarıyla"dır.', 'Söz konusu özdeyişin aslı "Mezarlığa giden yollar..." değil, "Cehenneme giden yollar iyi niyet taşlarıyla döşenmiştir" biçimindedir.', ('Cehenneme giden yollar iyi niyet taşlarıyla',)),
    ('dy_gr_kendini_hastaneye_kaldirmak', 'grammar', 'kendi(?:mi|ni|sini|mizi|nizi|lerini)\\s+hastaneye\\s+kaldır[a-zçğıöşüâîû]*', '"Hastaneye gitti" veya "hastaneye kaldırıldı" kullanın.', '"Hastaneye kaldırmak" eylemi başkası tarafından yapılır; kişinin kendi başına gitmesi durumunda "kendini hastaneye kaldırdı" yerine "hastaneye gitti" veya "hastaneye kaldırıldı" denmelidir.', ('hastaneye gitti', 'hastaneye kaldırıldı')),
    ('dy_pl_etkin_faaliyet', 'pleonasm', 'etkin\\s+faaliyet[a-zçğıöşüâîû]*', 'Anlam tekrarı: "etkili faaliyet" kullanın.', '"Etkin" sözcüğü "faal" anlamına geldiğinden "etkin faaliyet" gereksiz anlam tekrarı oluşturur; yerine "etkili faaliyet" kullanılmalıdır.', ('etkili faaliyet',)),
    ('dy_sp_nisantasi_daki', 'grammar', "nişantaşı['’]da(?:ki[a-zçğıöşüâîû]*|n)?", 'Zamir n\'si eksik: "Nişantaşı\'ndaki / Nişantaşı\'nda / Nişantaşı\'ndan".', '"Nişantaşı" özel adına bulunma ve ayrılma ekleri getirilirken zamir n\'si düşürülmez: "Nişantaşı\'nda", "Nişantaşı\'ndaki", "Nişantaşı\'ndan".', ("Nişantaşı'ndaki", "Nişantaşı'nda", "Nişantaşı'ndan")),
    ('dy_tr_kefaret_serbest', 'turkish_word', 'kefaret(?:le|\\s+(?:karşılığı(?:nda)?|bedeliyle))(?=\\s+(?:serbest\\s+bırak|tahliye\\s+ed)[a-zçğıöşüâîû]*)', 'Hukuk terimi olarak "kefaletle / kefalet karşılığında" olmalıdır.', 'Tutuklunun serbest bırakılması için ödenen güvence bedeli anlamındaki hukuk terimi "kefaret" değil "kefalet"tir.', ('kefaletle', 'kefalet karşılığında')),
    ('dy_sp_taamuden', 'grammar', 'taamüden', 'Yazım hatası: "taammüden" (çift m ile) yazılır.', '"Bilerek, önceden tasarlayarak" anlamındaki bu hukuk terimi çift m ile "taammüden" şeklinde yazılır.', ('taammüden',)),
    ('dy_tdk_tolere_etmek', 'style', 'tolere\\s+e(?:t|d)[a-zçğıöşüâîû]*', 'Yabancı kökenli ifade yerine "hoş görmek / müsamaha göstermek" kullanın.', 'Yabancı kökenli "tolere etmek" fiili yerine Türkçede "hoş görmek", "müsamaha göstermek" veya "anlayışla karşılamak" ifadeleri tercih edilmelidir.', ('hoş görmek', 'müsamaha göstermek', 'anlayışla karşılamak')),
    ('dy_gr_infazlatmak', 'grammar', 'infazla(?:t|n|m(?:a|ış)|y|d)[a-zçğıöşüâîû]*', 'Uydurma türetme yerine "infaz etmek / edilmek" kullanın.', '"İnfaz" isminden "-la/-le" ekiyle "infazlatmak, infazlanmak" gibi fiiller türetilmemeli; bunun yerine "infaz etmek", "infaz edilmek" veya "infaz ettirmek" kullanılmalıdır.', ('infaz etmek', 'infaz edilmek', 'infaz ettirmek')),
    ('dy_sp_hala_iyelik', 'grammar', 'hâlâ(?:m[a-zçğıöşüâîû]*|sı[a-zçğıöşüâîû]*|mız[a-zçğıöşüâîû]*|nız[a-zçğıöşüâîû]*|\\s+(?:oğlu|kızı)[a-zçğıöşüâîû]*)', 'Akrabalık anlamında şapkasız "hala" yazılır.', '"Henüz" anlamındaki "hâlâ" zarfı iyelik veya akrabalık tamlaması almaz; babanın kız kardeşi anlamında düzeltme işareti olmadan "hala" yazılmalıdır.', ('halam', 'halası', 'hala oğlu', 'hala kızı')),
    ('dy_idiom_dumanini_attirmak', 'style', 'dumanını(?=\\s+attır[a-zçğıöşüâîû]*)', 'Deyimin doğrusu "duman attırmak"tır.', 'Kalıplaşmış deyimin doğrusu iyelik eki olmadan "duman attırmak"tır.', ('duman',)),
    ('dy_idiom_kili_kimildamak', 'style', 'kıl(?:ım|ın|ı|ımız|ınız|ları)?\\s+kımılda[a-zçğıöşüâîû]*', 'Deyimin aslı "kılı kıpırdamamak"tır.', 'Deyimin aslı "kılı kımıldamak" değil, "kılı kıpırdamamak"tır.', ('kılı kıpırdamamak',)),
    ('dy_tdk_laisist', 'turkish_word', 'laisist[a-zçğıöşüâîû]*', 'Türkçede "laisist" yerine "laik" kullanılır.', 'Türkçede "laisist" sözcüğü yoktur; yönetim ve kişi için de "laik" sözcüğü kullanılır.', ('laik',)),
    ('dy_sp_kurusiki', 'grammar', 'kuru\\s+sıkı', '"Kurusıkı" bitişik yazılır.', 'TDK Yazım Kılavuzu\'na göre "kurusıkı" sözcüğü ayrı değil, bitişik yazılır.', ('kurusıkı',)),
    ('dy_sp_assk', 'grammar', 'aşşk', 'Bozuk imla: "aşk" yazılmalıdır.', 'Dikkat çekmek amacıyla harf tekrarlanarak "aşşk" biçiminde bozuk yazım kullanılmamalı, sözcük doğru imlasıyla "aşk" olarak yazılmalıdır.', ('aşk',)),
    ('dy_seslendirmemezlik', 'grammar', 'seslendirmemezli[kğ][a-zçğıöşüâîû]*', '‘seslendirmezlik’', 'Türkçede olumsuzluk eki üst üste getirilmez; doğrusu ‘seslendirmezlik’tir (‘seslendirmemezlik’ değil).', ('seslendirmezlik',)),
    ('dy_tr_yemek_recetesi', 'turkish_word', 'yemek\\s+reçetesi', 'Yemek için "reçete" değil "yemek tarifi" kullanılır.', 'Türkçede "reçete" hekimlerin yazdığı ilaç kâğıdıdır; yemeklerin hazırlanış biçimi için "yemek tarifi" kullanılır.', ('yemek tarifi',)),
    ('dy_sp_ali_esad', 'grammar', 'ali\\s+esat\\s+göksel', 'Yazarın adı "Ali Esad Göksel" olarak yazılır.', 'Yazar Ali Esad Göksel\'in adı "Ali Esat" değil "Ali Esad" olarak yazılır.', ('Ali Esad Göksel',)),
    ('dy_tr_giden_cenaze', 'style', 'memleketine\\s+giden\\s+cenaze', 'Anlatım hatası: "memleketine götürülen cenaze" kullanın.', 'Naaş kendi başına gidemeyeceğinden "memleketine giden cenaze" yerine "memleketine götürülen cenaze" veya "gönderilen cenaze" denmelidir.', ('memleketine götürülen cenaze', 'memleketine gönderilen cenaze')),
    ('dy_tdk_videophone', 'style', 'videophone', 'Yabancı yazım yerine "videofon" veya "görüntülü telefon" kullanın.', 'Türkçede "-fon" soneki Türkçeleşmiş biçimiyle yazıldığından "videophone" yerine "videofon" veya "görüntülü telefon" kullanılmalıdır.', ('videofon', 'görüntülü telefon')),
    ('dy_gr_ikinci_en', 'grammar', '(?:ikinci|üçüncü|dördüncü|beşinci)\\s+en\\s+(?!(?:sonunda|azından|baştan|boy)\\b)[a-zçğıöşüâîû]+', '"En + sıfat + ikinci/üçüncü" söz dizimini kullanın.', 'Türkçede sıralamalı üstünlük belirtilirken "ikinci en büyük" yerine "en büyük ikinci" biçiminde söz dizimi tercih edilmelidir.', ()),
    ('dy_idiom_kor_gozum_parmagina', 'style', 'kör\\s+göz(?:üm|ün|ü)\\s+parmağ[ıa]na', 'Deyimin doğrusu "kör kör parmağım gözüne"dir.', '"Bunu görmemek için kör olmak lazım" anlamındaki deyimin doğru biçimi "kör kör parmağım gözüne"dir.', ('kör kör parmağım gözüne',)),
    ('dy_wr_gorukmek', 'grammar', 'görük(?:mek|üyor|ür|tü|ecek|se|m[ae]z|müyor|müş|meden|meli|en|üp|erek)[a-zçğıöşü]*', "'Görükmek' yerine 'görünmek' kullanın", "'Görükmek' yerel/hatalı bir söyleyiş biçimidir; standart Türkçede fiil 'görünmek' biçiminde kullanılmalıdır.", ('görünmek',)),
    ('dy_wr_felsefik', 'grammar', 'felsefik', "'Felsefik' yerine 'felsefi' yazın", "'Felsefik' yanlış bir türetmedir; doğru biçim 'felsefi' veya 'felsefî'dir.", ('felsefi', 'felsefî')),
    ('dy_wr_ilgi_saygi_yapmak', 'style', '(?:ilgi|saygı)\\s+yap(?:mak|mıyor(?:um|sun|uz|sunuz|lar)?|ıyor(?:um|sun|uz|sunuz|lar)?|ar(?:ım|sın|ız|sınız|lar)?|t[ıi](?:m|n|k|n[ıi]z|lar)?|acak(?:lar)?|alım|ın(?:ız)?|sın(?:lar)?|ma(?:[zs](?:lar)?|yın(?:ız)?)?|malı(?:yız|sın(?:ız)?)?|mış(?:tır|lar)?|arak|ıp|ınca)', "'Yapmak' yerine 'göstermek' kullanın", "Türkçede 'ilgi' ve 'saygı' adları 'yapmak' yardımcı fiiliyle değil, 'göstermek' fiiliyle ('ilgi göstermek', 'saygı göstermek') kullanılır.", ('ilgi göstermek', 'saygı göstermek')),
    ('dy_sp_bade_harabul_basra', 'grammar', "ba['’]?de\\s+har[aâ]b[-'’\\s]*[uü]l[-\\s]*basra", "Tamlama '-ül' değil '-il-' ile yazılır", "Arapça tamlamada 'ba'de' edatından sonraki 'harab' sözcüğü esreli okunduğundan '-ül' değil '-il-' ('ba'de harab-il-Basra' / 'Ba'deharabilbasra') biçiminde yazılır.", ("ba'de harab-il-Basra", "Ba'deharabilbasra")),
    ('dy_idiom_ne_arapin_sami', 'style', "ne\\s+ara[bp]['’]?ın\\s+şam['’]?[ıi]", 'Deyimi doğru biçimiyle kullanın', "Deyimin doğru biçimi 'Ne Şam'ın şekeri, ne Arab'ın yüzü'dür; 'Ne Arap'ın Şam'ı' biçiminde bozulmamalıdır.", ("Ne Şam'ın şekeri, ne Arab'ın yüzü",)),
    ('dy_wr_fuzuli_sakul', 'style', 'fuzul[iî]\\s+şak[uü]l[a-zçğıöşü]*', "'Fuzuli şakul' yerine 'fuzuli şagil' kullanın", "Bir taşınmazı izinsiz işgal eden kişi anlamındaki hukuk terimi 'fuzuli şakul' değil 'fuzuli şagil'dir ('şakul' çekül demektir).", ('fuzuli şagil', 'fuzuli şagilleri')),
    ('dy_sp_vakti_keraat', 'grammar', "(?:vakt[-'’\\s]*i\\s+keraat|keraat\\s+vakti[a-zçğıöşü]*)", "'Keraat' değil 'kerahet' yazılır", "Tamlama 'keraat' değil 'h' harfiyle 'vakt-i kerahet' veya 'kerahet vakti' biçiminde yazılır.", ('vakt-i kerahet', 'kerahet vakti')),
    ('dy_tdk_britis', 'turkish_word', "britiş(?:'[a-zçğıöşü]+|[a-zçğıöşü]*)", "'Britiş' yerine 'İngiliz' veya 'Britanyalı' kullanın", "Türkçe metinde İngilizce 'British' sözcüğünün okunuşu olan 'Britiş' yerine 'İngiliz' veya 'Britanyalı' sözcükleri kullanılmalıdır.", ('İngiliz', 'Britanyalı')),
    ('dy_idiom_sulu_goturur', 'style', 'sulu\\s+götür[a-zçğıöşü]*[\\s,;]+susuz\\s+getir[a-zçğıöşü]*', "'Suya götürüp susuz getirmek' biçiminde kullanın", "Deyimin doğru biçimi 'suya götürüp susuz getirmek'tir; 'sulu götürmek' biçiminde değiştirilmemelidir.", ('suya götürüp susuz getirir',)),
    ('dy_idiom_akli_hafizasi', 'style', 'ak(?:l[ıi](?:m|n)?|ılları)\\s+hafıza(?:m|n|sı|ları)\\s+al(?:m[aı]d[ıi]|m[ıi]yor|maz|mayacak|m[ıi]ş|masa|mamak)[a-zçğıöşü]*', "'Aklı hafızası' değil 'aklı havsalası' kullanın", "Kavrayamamak anlamındaki deyimin doğru biçimi 'aklı havsalası almamak'tır; 'hafızası' sözcüğüyle değiştirilmemelidir.", ('aklı havsalası almıyor', 'aklı havsalası almamak')),
    ('dy_sp_silahsor', 'grammar', 'silahşör[a-zçğıöşü]*', "'Silahşör' değil 'silahşor' yazılır", "Sözcüğün TDK yazım kılavuzuna göre doğru yazımı 'silahşör' değil 'silahşor'dur.", ('silahşor', 'Üç Silahşorlar')),
    ('dy_sp_magruriyet', 'grammar', '(?:ma[gğ]r[uû]riyyet|magr[uû]riyet)[a-zçğıöşü]*', "'Mağruriyet' veya 'mağrurluk' biçiminde yazın", "Günümüz Türkçesinde 'magrûriyyet' yerine 'mağruriyet' veya 'mağrurluk' yazımı kullanılmalıdır.", ('mağruriyet', 'mağrurluk')),
    ('dy_idiom_kafasina_kakmak', 'style', 'kafa(?:m[ae]?|na|s[ıi]na|m[ıi]za|n[ıi]za|larına)\\s+kak[a-zçğıöşü]*', "'Kafasına kakmak' değil 'başına kakmak' kullanın", "Yapılan bir iyiliği veya kusuru başa vurmak anlamındaki deyimin doğru biçimi 'başına kakmak / başa kakmak'tır; 'kafasına kakmak' biçimi yanlıştır.", ('başına kakmak', 'başa kakmak')),
    ('dy_wr_igreti_etmek', 'style', '[ie]ğreti\\s+(?:et(?:mek|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|se[a-zçğıöşü]*|me[a-zçğıöşü]*)|ed(?:iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|er[a-zçğıöşü]*|ip|erek|en|il[a-zçğıöşü]*))', "'İğreti etmek' yerine 'tedirgin etmek' kullanın", "Türkçede 'iğreti etmek' diye bir deyim yoktur; bağlama göre 'tedirgin etmek' veya 'rahatsız etmek' kullanılmalıdır.", ('tedirgin etmek', 'rahatsız etmek')),
    ('dy_wr_olabilite', 'turkish_word', 'olabilite[a-zçğıöşü]*', "'Olabilite' yerine 'olabilirlik' veya 'olasılık' kullanın", "'Olabilite' Türkçe köke yabancı '-ite' eki getirilerek türetilmiş yanlış bir sözcüktür; yerine 'olabilirlik', 'olasılık' veya 'ihtimal' kullanılmalıdır.", ('olabilirlik', 'olasılık', 'ihtimal')),
    ('dy_wr_takriri_muzakere', 'style', "takrir[-'’\\s]*i\\s+müzakere[a-zçğıöşü]*", "'Takrir-i müzakere' değil 'tekrir-i müzakere' kullanın", "'Yeniden görüşme' anlamındaki tamlama 'takrir-i müzakere' değil 'tekrir-i müzakere'dir.", ('tekrir-i müzakere', 'yeniden görüşme')),
    ('dy_idiom_fosur_fosur_uyumak', 'style', 'fosur\\s+fosur\\s+uyu[a-zçğıöşü]*', "'Fosur fosur uyumak' yerine 'mışıl mışıl' veya 'horul horul' kullanın", "'Fosur fosur' ikilemesi sigara içmek için kullanılır; uyumayı nitelemek için 'horul horul' veya 'mışıl mışıl' deyimleri kullanılmalıdır.", ('horul horul uyumak', 'mışıl mışıl uyumak')),
    ('dy_sp_hazirun', 'grammar', 'haz[iî]run[a-zçğıöşü]*', "'Hazirun' yerine 'hazırun' yazın", "'Hazır bulunanlar' anlamındaki sözcüğün doğru yazımı 'hazirun' değil 'hazırun'dur.", ('hazırun',)),
    ('dy_wr_refahli', 'grammar', 'refahlı[a-zçğıöşü]*', "'Refahlı' yerine 'müreffeh' veya 'gönençli' kullanın", "'Refah' adından '-lı' ekiyle 'refahlı' sözcüğü türetilmez; yerine 'müreffeh', 'gönençli' veya 'varlıklı' kullanılmalıdır.", ('müreffeh', 'gönençli', 'varlıklı')),
    ('dy_sp_kalama_vermek', 'grammar', 'kalama\\s+(?:ver|bırak)[a-zçğıöşü]*', "'Kalama' değil 'kaloma' yazılır", "Demir atarken zinciri uzun tutma anlamındaki denizcilik terimi 'kalama' değil 'kaloma'dır.", ('kaloma vermek', 'kaloma bırakmak')),
    ('dy_idiom_cincik_boncuk', 'style', '(?:cincik|ıncık)\\s+boncu(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]*)', "'İncik boncuk' biçiminde kullanın", "Deyimin standart doğru biçimi 'incik boncuk'tur (sözlükte 'cıncık boncuk' da yer alır); 'cincik boncuk' veya 'ıncık boncuk' yanlıştır.", ('incik boncuk', 'cıncık boncuk')),
    ('dy_tdk_bay_bay_cao', 'turkish_word', '(?:bay[- ]?bay|bye[- ]?bye|byebye|çao|ciao)', 'Yabancı vedalaşma sözü yerine Türkçe karşılık kullanın', "Vedalaşmalarda 'bay-bay', 'bye-bye', 'çao' gibi yabancı sözler yerine 'hoşça kalın', 'güle güle', 'sağlıcakla kalın' gibi Türkçe ifadeler kullanılmalıdır.", ('hoşça kalın', 'güle güle', 'sağlıcakla kalın', 'Allahaısmarladık')),
    ('dy_tdk_tshirt_ingilizce', 'turkish_word', "(?:t-?shirt(?:'[a-zçğıöşü]+|ler[a-zçğıöşü]*|[iüe]|t[ae]n?)?|tank[- ]top[a-zçğıöşü]*|extra\\s+small|free\\s+weekend)", 'İngilizce ifade yerine Türkçe karşılık kullanın', "Türkçe metinlerde 't-shirt', 'tank-top', 'extra small', 'free weekend' gibi İngilizce ifadeler yerine 'tişört', 'atlet', 'çok küçük beden' gibi Türkçe karşılıklar kullanılmalıdır.", ('tişört', 'atlet', 'çok küçük beden')),
    ('dy_style_muspet_suc', 'style', 'müspet\\s+suç[a-zçğıöşü]*', "'Müspet suç' yerine 'müsned suç / isnat edilen suç' kullanın.", "'Müspet' olumlu/ispatlanmış demektir; sanığa yüklenen/isnat edilen suç anlamında 'müsned suç' veya 'isnat edilen suç' kullanılmalıdır.", ('müsned suç', 'isnat edilen suç', 'yüklenen suç')),
    ('dy_style_leb_demeden', 'style', 'leb\\s+demeden', "'Leb demeden' yerine 'lep demeden' yazılmalıdır.", "Deyimin sözlüklerde yerleşmiş doğru biçimi 'lep demeden leblebiyi anlamak' şeklindedir.", ('lep demeden',)),
    ('dy_style_gitgel_konyaalti', 'style', 'git[- ]?gel\\s+konya\\s+altı\\s+saat', "'Git-gel Konya altı saat' yerine 'Git-gel Konyaaltı-Saat' kullanın.", "Deyişin özgün biçimi 'Git-gel Konyaaltı-Saat'tir.", ('Git-gel Konyaaltı-Saat',)),
    ('dy_style_akliselim_davranmak', 'style', 'aklıselim\\s+davran[a-zçğıöşü]*', "'Aklıselim davranmak' yerine 'sağduyulu davranmak' kullanın.", "'Aklıselim' bir isimdir, zarf gibi 'aklıselim davranmak' biçiminde kullanılmaz; 'sağduyulu davranmak' denmelidir.", ('sağduyulu davranmak', 'sağduyulu davranılmalı')),
    ('dy_typo_hattine', 'grammar', 'hattin[ei]', "'Hattine/hattini' yerine 'haddine/haddini' yazılmalıdır.", "'Had' sözcüğü ünlüyle başlayan ek aldığında sertleşmez; 'hattine/hattini' değil 'haddine/haddini' yazılır.", ('haddine', 'haddini')),
    ('dy_typo_amfi_tiyatro', 'grammar', "amfi\\s+tiyatro(?:['’][a-zçğıöşü]+|[a-zçğıöşü]+)?", "'Amfi tiyatro' bitişik yazılmalıdır: 'amfitiyatro'.", "'Amfitiyatro' sözcüğü ayrı değil bitişik yazılır.", ('amfitiyatro',)),
    ('dy_style_soke_olmak', 'style', 'şoke\\s+ol(?:mak|ma[a-zçğıöşü]*|uyor[a-zçğıöşü]*|du[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|sa[a-zçğıöşü]*)', "'Şoke olmak' yerine 'şok geçirmek / şoka uğramak' kullanın.", "'Şoke olmak' yerine Türkçede 'şok geçirmek' veya 'şoka uğramak' ifadeleri tercih edilmelidir.", ('şok geçirmek', 'şoka uğramak')),
    ('dy_typo_aksesuvar', 'grammar', 'aksesuvar[a-zçğıöşü]*', "'Aksesuvar' yerine 'aksesuar' yazılmalıdır.", "TDK Yazım Kılavuzu'na göre kelimenin doğru yazılışı 'v' harfi olmadan 'aksesuar'dır.", ('aksesuar',)),
    ('dy_gram_cumle_etmek', 'grammar', 'cümle\\s+(?:et(?:mek|me[a-zçğıöşü]*|ti[a-zçğıöşü]*|miş[a-zçğıöşü]*|se[a-zçğıöşü]*)|ed(?:er[a-zçğıöşü]*|iyor[a-zçğıöşü]*|ecek[a-zçğıöşü]*|ip|en|il[a-zçğıöşü]*))', "'Cümle etmek' yerine 'söz etmek / cümle kurmak' kullanın.", "'Cümle' kelimesi 'etmek' yardımcı fiiliyle kullanılmaz; 'söz etmek' veya 'cümle kurmak' denmelidir.", ('söz etmek', 'cümle kurmak')),
    ('dy_typo_seri_imla', 'grammar', "(?:şer[-'’]i|şeri\\s+(?:hukuk|hük[üu]m|mahkeme|kural|kanun|şerif|yasa|ceza|delil|müeyyide)[a-zçğıöşü]*)", "'Şer'î' biçiminde yazılmalıdır.", "Bu sözcüğün doğru yazılışı kesme ve düzeltme işaretiyle 'şer'î' biçimindedir.", ("şer'î",)),
    ('dy_typo_metazori', 'grammar', '(?:me\\s*to|meto|meta)\\s+zori', "'Metazori' bitişik yazılmalıdır.", "'Zorla, zoraki' anlamındaki sözcük ayrı değil, 'metazori' biçiminde bitişik yazılır.", ('metazori',)),
    ('dy_style_laubaliyet', 'style', 'laubaliyet[a-zçğıöşü]*', "'Laubaliyet' yerine 'laubalilik' kullanın.", "Türkçede 'laubaliyet' diye bir sözcük yoktur; doğrusu 'laubalilik'tir.", ('laubalilik',)),
    ('dy_style_enerjik_mesrubat', 'style', 'enerjik\\s+meşrubat[a-zçğıöşü]*', "'Enerjik meşrubat' yerine 'enerji içeceği' kullanın.", "İçecekleri nitelemek için 'enerjik meşrubatlar' yerine yerleşik 'enerji içecekleri' ifadesi kullanılmalıdır.", ('enerji içecekleri', 'enerji içeceği')),
    ('dy_style_toz_bulut_olmak', 'style', 'toz\\s+bulut\\s+ol(?:unca|du[a-zçğıöşü]*|uyor[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|ur[a-zçğıöşü]*|sa[a-zçğıöşü]*|mak|ma[a-zçğıöşü]*)', "'Toz bulut olmak' yerine 'toz duman olmak' kullanın.", "Deyimin yerleşik biçimi 'ortalık toz bulut olmak' değil, 'toz duman olmak' veya 'tozu dumana katmak'tır.", ('toz duman olmak', 'tozu dumana katmak')),
    ('dy_tdk_regl', 'turkish_word', 'regl[a-zçğıöşü]*', "'Regl' yerine 'aybaşı / âdet' kullanabilirsiniz.", "Yabancı kökenli 'regl' sözcüğü yerine Türkçede 'aybaşı (hali)' veya 'âdet görme' ifadeleri kullanılabilir.", ('aybaşı hali', 'âdet görme')),
    ('dy_style_isi_derece', 'style', '(?:ısı|ısısı|ısıyı)\\s*(?:=|:)?\\s*(?:-?\\d+(?:[.,]\\d+)?|kaç)\\s*(?:°\\s*[cf]|derece|santigrat|c)', "Derece ile ölçülen kavram 'ısı' değil 'sıcaklık'tır.", "Derece (°C/°F) ile ölçülen değer 'ısı' değil 'sıcaklık'tır ('hava sıcaklığı 23 °C').", ('sıcaklık', 'sıcaklığı')),
    ('dy_typo_herkez', 'grammar', 'herkez[a-zçğıöşü]*', "'Herkez' yerine 'herkes' yazılmalıdır.", "Sözcüğün sonu 'z' ile değil 's' ile yazılır: 'herkes'.", ('herkes',)),
    ('dy_style_tinsel_odence', 'style', 'tinsel\\s+ödence[a-zçğıöşü]*', "'Tinsel ödence' yerine 'manevî tazminat' kullanın.", "Hukuk dilindeki yerleşik 'manevî tazminat' terimi yerine 'tinsel ödence' kullanılmamalıdır.", ('manevî tazminat',)),
    ('dy_style_insan_gasp_edilmez', 'style', '(?:insan|kişi)(?:lar)?\\s+gasp\\s+ed(?:il|iyor|ecek|er|en|ip)[a-zçğıöşü]*', "Kişiler 'gasp edilmez'; 'kaçırılmak / alıkonulmak' kullanın.", "'Gasp etmek' mal veya hak için kullanılır; kişiler için 'kaçırılmak' veya 'alıkonulmak' denmelidir.", ('kaçırılmak', 'alıkonulmak')),
    ('dy_style_temlik_koymak', 'style', 'temlik\\s+koy(?:mak|ma[a-zçğıöşü]*|du[a-zçğıöşü]*|uyor[a-zçğıöşü]*|muş[a-zçğıöşü]*|acak[a-zçğıöşü]*|ar[a-zçğıöşü]*|up|an|ul[a-zçğıöşü]*)', "'Temlik koymak' yerine 'temlik etmek' kullanın.", "'Temlik' kelimesi 'koymak' ile değil 'etmek' yardımcı fiiliyle ('temlik etmek') kullanılır.", ('temlik etmek', 'haciz koymak')),
    ('dy_style_birduze', 'style', 'birdüze[a-zçğıöşü]*', "'Birdüze' yerine 'tekdüze' kullanın.", "'Yeknesak' karşılığı olarak 'birdüze' sözcüğü yoktur; doğrusu 'tekdüze'dir.", ('tekdüze', 'yeknesak')),
    ('dy_style_yakinen_izlemek', 'style', 'yak[iî]nen\\s+(?:izl(?:e[a-zçğıöşü]*|iyor[a-zçğıöşü]*)|takip\\s+(?:et|ed)[a-zçğıöşü]*|gözle[a-zçğıöşü]*|incel[a-zçğıöşü]*)', "'Yakinen izlemek/takip etmek' yerine 'yakından' kullanın.", "'Yakînen' 'kesin olarak' demektir; izlemek/takip etmek/incelemek fiilleriyle 'yakından' zarfı kullanılmalıdır.", ('yakından',)),
    ('dy_typo_seraze', 'grammar', 'şeraze[a-zçğıöşü]*', "'Şeraze' yerine 'şiraze' yazılmalıdır.", "Kelimenin doğru yazımı 'şeraze' değil 'şiraze'dir.", ('şiraze',)),
    ('dy_typo_kah_sapka', 'grammar', '(?<!kah\\s)(?<!kah-)kah(?!\\s*[-–]?\\s*kah)', "'Kah' yerine düzeltme işaretiyle 'kâh' yazılmalıdır.", "İnce okunan 'a' sesini göstermek için 'kâh' kelimesinde düzeltme işareti kullanılmalıdır.", ('kâh',)),
    ('dy_style_toplu_tasim', 'style', '(?:toplu\\s+)?taşım\\s+araç[a-zçğıöşü]*|toplu\\s+taşım(?:da|dan|ı|lar[a-zçğıöşü]*)?', "'Toplu taşım' yerine 'toplu taşıma' kullanın.", "'Taşım' kaynama sırasındaki taşmayı anlatır; doğrusu 'toplu taşıma (araçları)' veya 'taşıt'tır.", ('toplu taşıma araçları', 'toplu taşıma', 'taşıt')),
    ('dy_tdk_veteran_doyen', 'turkish_word', '(?:veteran|doyen)[a-zçğıöşü]*', "'Veteran/doyen' yerine 'emektar, kıdemli, deneyimli' kullanın.", "'Veteran' ve 'doyen' gibi yabancı sözcükler yerine 'emektar, kıdemli, deneyimli, önde gelen' sözcükleri kullanılabilir.", ('emektar', 'kıdemli', 'deneyimli', 'önde gelen')),
    ('dy_style_yasini_almis', 'style', 'yaşını\\s+almış[a-zçğıöşü]*', "'Yaşını almış' yerine 'yaşını başını almış' kullanın.", "Deyimin doğru biçimi 'yaşını almış' değil, 'yaşını başını almış' veya 'yaşlı başlı'dır.", ('yaşını başını almış', 'yaşlı başlı')),
    ('dy_style_isimlerin_resimleri', 'style', 'isimlerin\\s+(?:resim|fotoğraf)[a-zçğıöşü]*', "'İsimlerin resimleri' yerine 'kişilerin resimleri' kullanın.", "'İsim' insan yerine kullanılmamalıdır; 'isimlerin resimleri' yerine 'kişilerin resimleri/fotoğrafları' denmelidir.", ('kişilerin resimleri', 'kişilerin fotoğrafları')),
    ('dy_tdk_snobe_snobizm', 'turkish_word', 'snobe\\s+(?:et|ed)[a-zçğıöşü]*|snobizm[a-zçğıöşü]*|snobinar[a-zçğıöşü]*', "'Snobe etmek/snobizm' yerine 'snopluk (etmek), snopça' kullanın.", "'Snop' sözcüğünden yabancı eklerle uydurma biçimler ('snobe etmek, snobizm, snobinar') türetilmemeli; 'snopluk (etmek), snopça davranmak' kullanılmalıdır.", ('snopluk', 'snopluk etmek', 'snopça davranmak')),
    ('dy_typo_supriz', 'grammar', 'süpr[ii]z[a-zçğıöşüâîû]*', 'Yazım yanlışı: "sürpriz" biçiminde yazılmalıdır.', 'Sözcüğün ilk hecesindeki "r" harfi düşürülmeden "sürpriz" biçiminde yazılması gerekir.', ('sürpriz',)),
    ('dy_typo_dayre', 'grammar', 'dayre[a-zçğıöşüâîû]*', 'Yazım yanlışı: "daire" biçiminde yazılmalıdır.', 'Sözcüğün doğru yazımı "y" ile "dayre" değil, "i" ile "daire"dir.', ('daire',)),
    ('dy_typo_sandowic', 'grammar', 'sandow[ii]ç[a-zçğıöşüâîû]*', 'Yazım yanlışı: "sandviç" biçiminde yazılmalıdır.', 'Türkçeye geçmiş sözcüğün doğru yazımı "w" ve "o" ile "sandowiç" değil, "sandviç"tir.', ('sandviç',)),
    ('dy_typo_hazzetmek', 'grammar', 'h[aâ]z(?:ı(?:n[aı]|ndan?)?|\\s*e(?:t(?:m|t|s)|d[ei])[a-zçğıöşüâîû]*)', '"z" ünsüzü ikizleşmelidir: "hazzetmek" / "hazzı".', '"Haz" sözcüğü "etmek" fiiliyle birleştiğinde ve ünlüyle başlayan ek aldığında "z" ünsüzü ikizleşir: "hazzetmek", "hazzı".', ('hazzetmek', 'hazzı')),
    ('dy_tw_sapka_eldiven_giymek', 'turkish_word', '(?:şapka|eldiven|fes)(?:[ıiuü]?y[ıiuü]|lar[ıi]?[nı]?|n[ıi]?)?\\s+tak(?:m[ae][a-zçğıöşüâîû]*|tı[a-zçğıöşüâîû]*|[ıi]yor[a-zçğıöşüâîû]*|ar[a-zçğıöşüâîû]*|[ıi]p|arak|m[ıi]ş[a-zçğıöşüâîû]*|acak[a-zçğıöşüâîû]*|an)', 'Şapka, eldiven, fes için "takmak" yerine "giymek" tercih edilir.', 'Bedenin bir bölümünü örten şapka, eldiven, fes gibi giyim eşyaları için "takmak" değil "giymek" fiili kullanılır.', ('giymek',)),
    ('dy_gr_bakir_erkek', 'grammar', 'bakire\\s+(?:bir\\s+)?erkek[a-zçğıöşüâîû]*', '"bakire erkek" yerine "bakir erkek" denmelidir.', 'Erkekler için dişil biçim olan "bakire" değil, eril biçim olan "bakir" sözcüğü kullanılır.', ('bakir erkek',)),
    ('dy_tw_bedhah_bedbaht', 'turkish_word', 'd[aâ]hil[iî]\\s+ve\\s+h[aâ]ric[iî]\\s+bedbaht[a-zçğıöşüâîû]*', 'Gençliğe Hitabe\'de "bedbaht" yerine "bedhah" geçer.', 'Atatürk\'ün Gençliğe Hitabesi\'nde geçen sözcük "mutsuz" anlamındaki "bedbaht" değil, "kötülük isteyen" anlamındaki "bedhah"tır.', ('dahili ve harici bedhahların', 'dahili ve harici bedhahlar')),
    ('dy_typo_resmigecit', 'grammar', 'resm[iî]\\s+geçi(?:t|d)[a-zçğıöşüâîû]*', 'Bitişik yazılmalıdır: "resmigeçit".', 'Tören geçişi anlamındaki birleşik sözcük ayrı değil, bitişik olarak "resmigeçit" yazılır.', ('resmigeçit',)),
    ('dy_typo_motorsiklet', 'grammar', 'motorsiklet[a-zçğıöşüâîû]*', 'Yazım yanlışı: "motosiklet" biçiminde yazılmalıdır.', 'Taşıt adının doğru yazılışı "motorsiklet" değil, "motosiklet"tir.', ('motosiklet',)),
    ('dy_typo_muzarafat', 'grammar', 'muzarafat[a-zçğıöşüâîû]*', 'Yazım yanlışı: "müzahrefat" biçiminde yazılmalıdır.', 'Sözcüğün doğru yazımı "muzarafat" değil, "müzahrefat"tır.', ('müzahrefat',)),
    ('dy_hijyen_hijyenik', 'grammar', 'hijyen\\s+(?:bir\\s+[a-zçğıöşüâîû]+|ortam(?:d[ae]n?)?|değil(?:dir)?|olmayan|olduğ[a-zçğıöşüâîû]*)', '‘hijyenik’ (sıfat)', '‘Hijyen’ addır; sıfat olarak ‘hijyenik’ veya ‘sağlıklı’ kullanılır (örn. ‘hijyenik ortam’).', ('hijyenik', 'sağlıklı')),
    ('dy_tw_yemek_tadicisi', 'turkish_word', 'yemek\\s+tadıcı(?:sı[a-zçğıöşüâîû]*|lar[a-zçğıöşüâîû]*)?', '"yemek tadıcısı" yerine "çeşnici" kullanılması önerilir.', 'Sözlüklerde yer almayan "yemek tadıcısı" yerine yerleşik karşılık olan "çeşnici" kullanılması önerilir.', ('çeşnici',)),
    ('dy_gr_yuzlerce_cogul_eki', 'grammar', '(?:yüzlerce|binlerce|milyonlarca|milyarlarca)\\s+(?!dolar(?!lar)|solar\\b|polar\\b|çalar\\b|kiler\\b|güler\\b|molar\\b|yular\\b)[a-zçğıöşüâîû]{2,}l[ae]r(?:[ıiuü]|[ae]|d[ae]n?|y[ae]|n[ıiuü]n?)?', 'Çokluk sıfatından sonra "-lar/-ler" çoğul eki getirilmez.', '"Yüzlerce, binlerce, milyonlarca" gibi çokluk bildiren sözcüklerden sonra gelen adlara ayrıca "-lar/-ler" çoğul eki getirilmez.', ('-lar/-ler ekini kaldırın',)),
    ('dy_tw_omurga_omur_arasi', 'turkish_word', 'omurgalar(?:[ıi](?:n[ıi]n)?)?\\s+aras[ıi][a-zçğıöşüâîû]*', '"omurgalar(ı) arası" yerine "omurlar(ın) arası" kullanın.', 'Canlıların tek bir omurgası vardır ve bu omurga "omur" denen kemiklerden oluşur; bu nedenle "omurgalar arası" değil "omurlar arası" denmelidir.', ('omurların arasına', 'omurlar arası')),
    ('dy_subut', 'grammar', 'subut(?!ay)[a-zçğıöşü]*', '‘sübut’', 'TDK’ye göre doğrusu ‘sübut’tur (‘subut’ değil).', ('sübut',)),
    ('dy_tw_empatik', 'turkish_word', 'empatik[a-zçğıöşüâîû]*', '"empatik" TDK sözlüğünde yoktur; "empati" veya "sempatik" kullanın.', 'TDK sözlüğünde "empati" yer almakta olup "empatik" diye bir sözcük bulunmamaktadır; bağlama göre "empati" veya "sempatik" kullanılmalıdır.', ('empati', 'sempatik')),
    ('dy_typo_sahtekar', 'grammar', 'sahtekar[a-zçğıöşüâîû]*', 'Düzeltme işareti eksik: "sahtekâr" yazılmalıdır.', '"Sahtekâr" sözcüğünde ince okunan "k" ünsüzünden sonraki "a" düzeltme işaretiyle yazılır.', ('sahtekâr',)),
    ('dy_typo_hakim', 'grammar', 'hakim(?=\\s+(?:ol(?:m[ae][a-zçğıöşüâîû]*|du[a-zçğıöşüâîû]*|uyor[a-zçğıöşüâîû]*|ur[a-zçğıöşüâîû]*|abil[a-zçğıöşüâîû]*|am[ae][a-zçğıöşüâîû]*|[ıi]p|arak)|karşıs[ıi][a-zçğıöşüâîû]*|görüş|unsur|güç|konum))', '"Yargıç/egemen" anlamında "hâkim" yazılmalıdır.', '"Yargıç" veya "egemen" anlamındaki "hâkim" sözcüğünde "h"den sonraki uzun "a" düzeltme işaretiyle yazılır.', ('hâkim',)),
    ('dy_tw_kadidi_cikti', 'turkish_word', 'kakit[iı](?:n[aı])?\\s+çık[a-zçğıöşüâîû]*', 'Deyim yanlışı: "kadidi çıktı" biçiminde kullanılır.', '"Bir deri bir kemik kaldı" anlamındaki deyim "kakiti çıktı" değil, "kadit" sözcüğüyle kurulan "kadidi çıktı"dır.', ('kadidi çıktı',)),
    ('dy_tw_yan_almak', 'turkish_word', 'yan\\s+al(?:m[ae][a-zçğıöşüâîû]*|dı[a-zçğıöşüâîû]*|[ıi]yor[a-zçğıöşüâîû]*|[ıi]r(?:[ıi]?m|s[ıi]n|lar)?|[ıi]p|arak|m[ıi]ş[a-zçğıöşüâîû]*|acak[a-zçğıöşüâîû]*)', '"yan almak" yerine "yan tutmak" veya "taraf tutmak" kullanın.', '"Taraf olmak" anlamındaki deyim "yan almak" değil, "yan tutmak" veya "taraf tutmak"tır.', ('yan tutmak', 'taraf tutmak')),
    ('dy_gr_yla_ylan_ynan', 'grammar', '[a-zçğıöşüâîû]+[ıi]y(?:lan|len|nan|nen)|[a-zçğıöşüâîû]+[uü]yn[ae]n|[a-zçğıöşüâîû]{2,}[smnğ][uü]y(?:lan|len)', '"-ylan/-ynan/-ylen/-ynen" yerine "-yla/-yle" kullanılmalıdır.', '"İle" edatı ünlüyle biten sözcüklere "-yla/-yle" biçiminde eklenir; "-ylan/-ynan/-ylen/-ynen" biçimleri konuşma dili bozulmasıdır.', ('-yla/-yle biçiminde düzeltin',)),
    ('dy_tw_ailecek_ailece', 'turkish_word', 'ailecek', '"ailecek" yerine "ailece" kullanılmalıdır.', '"Bütün aile bireyleri birlikte" anlamında "ailecek" değil, "ailece" sözcüğü kullanılır.', ('ailece',)),
    ('dy_tw_simdicek', 'turkish_word', 'şimdicek', '"şimdicek" yerine "hemen şimdi" veya "şimdilik" kullanın.', '"Şimdicek" bozuk bir kullanımdır; kastedilen anlama göre "hemen şimdi" veya "şimdilik" denmelidir.', ('hemen şimdi', 'şimdilik')),
    ('dy_tw_yakin_yakinim', 'turkish_word', 'yakîni(?:m|n|miz|niz)(?:d[ae]n?|y[ae]|d[iı]r)?|yakînler[a-zçğıöşüâîû]*', 'Akraba/tanıdık anlamında "yakînim" değil "yakınım" yazılır.', '"Yakın" (akraba/mesafe) ile "yakîn" (sağlam/kesin bilgi) farklı sözcüklerdir; akraba veya komşu anlamında "yakînim" değil "yakınım" yazılır.', ('yakınım', 'yakınları')),
    ('dy_typo_manipulatris', 'grammar', 'manipülatriss[a-zçğıöşüâîû]*', 'Yazım yanlışı: Tek "s" ile "manipülatris" yazılmalıdır.', '"Manipülatris" sözcüğünün sonunda çift "s" bulunmaz; doğru yazımı "manipülatris"tir.', ('manipülatris',)),
    ('dy_tw_duhul_etmek', 'turkish_word', 'd[uü]h[uû]l\\s+(?:et(?:m|t|s)|ed(?:[ei]|ip|ecek|en))[a-zçğıöşüâîû]*', 'Eskimiş ifade: "dühul etmek" yerine "girmek" kullanın.', 'Eskimiş ve gereksiz bir ifade olan "dühul (duhul) etmek" yerine doğrudan "girmek" fiili kullanılmalıdır.', ('girmek',)),
    ('dy_tw_taseronize', 'turkish_word', 'taşeronize[a-zçğıöşüâîû]*', '"taşeronize" yerine "taşeronlaştırılmış" / "taşerona verilmiş" kullanın.', 'Yabancı "-ize" ekiyle türetilmiş yapay bir kelime olan "taşeronize" yerine "taşeronlaştırılmış" veya "taşerona verilmiş" gibi Türkçe ifadeler kullanılmalıdır.', ('taşeronlaştırılmış', 'taşerona verilmiş')),
    ('dy_tw_tayming', 'turkish_word', 'tayming[a-zçğıöşüâîû]*', 'Yabancı sözcük yerine "zamanlama" kullanın.', 'Türkçede "zamanlama" karşılığı varken İngilizce "timing" sözcüğünü "tayming" biçiminde kullanmak gereksiz ve yanlıştır.', ('zamanlama',)),
    ('dy_kesme_dil_adlari', 'punctuation', "(?:türkçe|ingilizce|fransızca|almanca|italyanca|ispanyolca|rusça|arapça|farsça|japonca|çince|osmanlıca|yunanca|latince|portekizce|felemenkçe|korece|ermenic[ae]|kürtc[ae]|gürcüce)['’](?:y[aeiu]|n[ıiuü]n?|d[ae]n?|t[ae]n?|l[ae]|m(?:[ıiuü]z)?|n(?:[ıiuü]z)?|ki[a-zçğıöşü]*|[aeıiuü])", 'Dil adlarına gelen ekler kesmeyle ayrılmaz', 'Özel adlardan yapım ekiyle türetilen dil adlarına gelen çekim ekleri kesme işaretiyle ayrılmaz (örn. ‘Türkçede’, ‘İngilizceyi’) (TDK / Dil Yâresi).', ('Türkçede', 'Türkçeyi', 'İngilizceye')),
    ('dy_kesme_ozel_yapim', 'punctuation', "(?:ankara|istanbul|izmir|konya|sivas|bursa|adana|antalya|trabzon|erzurum|diyarbakır|eskişehir|kayseri|samsun|gaziantep|türkiye|atatürk|türk)['’](?:l[ıiuü][a-zçğıöşü]*|ç[uü][a-zçğıöşü]*|c[uü][a-zçğıöşü]*|l[ıiuü]k[a-zçğıöşü]*|lüğ[a-zçğıöşü]*)", 'Özel addan türeyen sözcüklerde kesme kullanılmaz', 'Özel adlara getirilen yapım ekleri ve bunlardan sonra gelen ekler kesme işaretiyle ayrılmaz (örn. ‘Ankaralı’, ‘Atatürkçü’, ‘Türklük’) (TDK / Dil Yâresi).', ('Ankaralı', 'Atatürkçü', 'Türklük')),
    ('dy_milli_takimimiz_kesme', 'punctuation', "(?:mill[iî]\\s+takım|fenerbahçe|galatasaray|beşiktaş|trabzonspor|türkiye)['’]?(?:[ıiuü]?m[ıiuü]z)['’](?:[ıiuü]n|[ıiuü]|a|e|da|de|dan|den)", 'Kesme işareti iyelik ekinden sonra konmaz', 'TDK’ye göre özel ada gelen iyelik ekinden sonraki durum ekleri kesmeyle ayrılmaz (‘Millî Takımımızın’ veya ‘Millî Takım’ımızın’).', ('Millî Takımımızın', 'Türkiye’mizin')),
    ('dy_pl_geriye_iade', 'pleonasm', 'geriye\\s+iade', 'Gereksiz sözcük: ‘geriye iade’', '‘İade’ zaten geri vermek anlamını taşır; ‘geriye’ sözcüğü gereksizdir.', ('iade',)),
    ('dy_pl_yemek_monusu', 'pleonasm', 'yemek\\s+m[öe]nü(?:sü[a-zçğıöşü]*|ler[a-zçğıöşü]*)?', 'Gereksiz sözcük: ‘yemek mönüsü’', '‘Mönü/menü’ zaten yemek listesi demektir; ‘yemek’ sözcüğü gereksizdir.', ('mönü', 'menü')),
    ('dy_pl_acayip_surpriz', 'pleonasm', 'acayip\\s+(?:bir\\s+)?sürpriz', 'Anlamsal yineleme: ‘acayip sürpriz’', 'Sürpriz zaten beklenmedik ve şaşırtıcı olandır; ‘acayip’ nitelemesi gereksizdir (Dil Yâresi).', ('sürpriz',)),
    ('dy_pl_mesire_yeri', 'pleonasm', '(?:mesire\\s+(?:yer(?:i(?:ne|ni|nde|nden)?|ler(?:i(?:ne|ni|nde|nden)?)?)|alan(?:ı(?:na|nı|nda|ndan)?|lar[a-zçğıöşü]*))|mesireg[aâ]h[a-zçğıöşü]*)', 'Gereksiz sözcük: ‘mesire yeri’', '‘Mesire’ zaten ‘gezinti yeri’ anlamına geldiğinden ‘yeri/alanı/-gâh’ eklemek gereksiz tekrardır (Dil Yâresi).', ('mesire', 'piknik yeri')),
    ('dy_pl_gecici_sureligine', 'pleonasm', 'geçici\\s+(?:bir\\s+)?süreliğine|sürelik', 'Gereksiz sözcük: ‘geçici bir süreliğine’', '‘Bir süreliğine’ zaten geçicilik bildirir; ayrıca ‘sürelik’ biçiminde sıfat türetilmez (Dil Yâresi).', ('bir süreliğine', 'kısa bir süre')),
    ('dy_pl_mehteranlar', 'pleonasm', 'mehteranlar[a-zçğıöşü]*', 'Çift çoğul: ‘Mehteranlar’', '‘Mehteran’ zaten ‘mehterler’ anlamında çoğuldur; ayrıca ‘-lar’ eki almaz.', ('Mehteran', 'mehterler')),
    ('dy_pl_manevi_kutsallik', 'pleonasm', 'manev[iî]\\s+kutsallı[kğ][a-zçğıöşü]*', 'Gereksiz sözcük: ‘manevî kutsallık’', 'Kutsallık zaten manevî bir niteliktir; ‘manevî’ sıfatı gereksizdir.', ('kutsallık',)),
    ('dy_pl_resmigecit_toreni', 'pleonasm', '(?:resmigeçit|resm[iî]\\s+geçit)\\s+tören[a-zçğıöşü]*', 'Gereksiz sözcük: ‘resmigeçit töreni’', '‘Resim’ sözcüğü zaten ‘tören’ anlamına geldiğinden ‘resmigeçit töreni’ gereksiz tekrardır (Dil Yâresi).', ('resmigeçit', 'geçit töreni')),
    ('dy_pl_maddi_hasar', 'pleonasm', 'madd[iî]\\s+hasar[a-zçğıöşü]*', 'Gereksiz sözcük: ‘maddî hasar’', 'Hasarın manevîsi olmaz; ‘maddî zarar’ veya yalnızca ‘hasar’ denir (Dil Yâresi).', ('hasar', 'maddî zarar')),
    ('dy_pl_garanti_guvencesi', 'pleonasm', 'garanti\\s+güvence(?:si[a-zçğıöşü]*)?', 'Gereksiz sözcük: ‘garanti güvencesi’', '‘Garanti’ zaten ‘güvence’ demektir; ikisi bir arada kullanılmaz.', ('garanti', 'güvence')),
    ('dy_pl_kadinlar_haremi', 'pleonasm', 'kadınlar\\s+harem[a-zçğıöşü]*', 'Gereksiz sözcük: ‘kadınlar haremi’', '‘Harem’ zaten kadınlara ayrılan bölümdür; ‘kadınlar’ sözcüğü gereksizdir.', ('harem',)),
    ('dy_pl_kendine_ozguven', 'pleonasm', 'kendine\\s+(?:olan\\s+)?özgüven[a-zçğıöşü]*', 'Gereksiz sözcük: ‘kendine özgüven’', '‘Özgüven’ zaten ‘kendine güven’ demektir; başına ‘kendine’ eklenmez.', ('özgüven',)),
    ('dy_pl_iftar_acmak', 'pleonasm', 'iftar(?:[ıi]n[ıi])?\\s+aç(?:mak|ma[a-zçğıöşü]*|tı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|alım|ıp|arken)', '‘oruç açmak’ (‘iftar’ zaten oruç açmadır)', '‘İftar’ zaten oruç açma anlamına geldiğinden ‘iftar açmak’ değil ‘oruç açmak’ veya ‘iftar etmek’ denir.', ('oruç açmak', 'iftar etmek')),
    ('dy_pl_canli_atlatmak', 'pleonasm', 'canlı\\s+atlat[a-zçğıöşü]*', 'Gereksiz sözcük: ‘canlı atlatmak’', '‘Atlatmak’ zaten hayatta kalmayı içerir; ‘canlı’ sözcüğü gereksizdir.', ('atlatmak',)),
    ('dy_pl_tesettur_giyim', 'pleonasm', 'tesettür\\s+giyim[a-zçğıöşü]*', 'Gereksiz sözcük: ‘tesettür giyim’', '‘Tesettür’ zaten örtünme anlamını taşır; ‘tesettür giyim’ anlatım tekrarıdır.', ('tesettür',)),
    ('dy_pl_kapali_spor_salonu', 'pleonasm', 'kapalı\\s+spor\\s+salon[a-zçğıöşü]*', 'Gereksiz sözcük: ‘kapalı spor salonu’', 'Salon zaten kapalı bir mekândır; ‘kapalı’ sıfatı gereksizdir.', ('spor salonu',)),
    ('dy_pl_zihniyet_anlayisi', 'pleonasm', 'zihniyet\\s+anlayış[a-zçğıöşü]*', 'Gereksiz sözcük: ‘zihniyet anlayışı’', '‘Zihniyet’ ve ‘anlayış’ aynı anlamı taşır; yalnız biri yeterlidir.', ('zihniyet', 'anlayış')),
    ('dy_pl_nidalar_haykirmak', 'pleonasm', 'nid[aâ]lar[ıi]?\\s+haykır[a-zçğıöşü]*', 'Gereksiz tekrar: ‘nidaları haykırmak’', '‘Nida’ zaten haykırış/bağırma demektir; ‘haykırmak’ ile yinelenmez.', ('haykırmak',)),
    ('dy_pl_muhtemel_ihtimal', 'pleonasm', '(?:olabilir\\s+bir\\s+olasılık|muhtemel\\s+bir\\s+ihtimal)', 'Gereksiz tekrar', '‘Olabilir bir olasılık’ ve ‘muhtemel bir ihtimal’ aynı anlamın yinelenmesidir.', ('olasılık', 'ihtimal')),
    ('dy_pl_bu_yuzden_dolayi', 'pleonasm', 'bu\\s+yüzden\\s+dolayı', 'Anlatım bozukluğu: ‘bu yüzden dolayı’', '‘Bu yüzden’ ve ‘bundan dolayı’ yapıları birbirine karıştırılmaz; yalnızca biri kullanılır.', ('bu yüzden', 'bundan dolayı')),
    ('dy_pl_yaklasik_kadar', 'pleonasm', 'yaklaşık\\s+(?:\\d+|[a-zçğıöşü]+)\\s+[a-zçğıöşü]+\\s+kadar', 'Gereksiz tekrar: ‘yaklaşık … kadar’', '‘Yaklaşık’ ve ‘kadar’ birlikte kullanılmaz; yalnızca biri yeterlidir.', ('yaklaşık …', '… kadar')),
    ('dy_pl_daha_mukemmel', 'pleonasm', '(?:daha\\s+mükemmel|fevkaladenin\\s+fevkinde|en\\s+hakik[iî])', 'Üstünlük derecesi zaten en üstündür', '‘Mükemmel’, ‘fevkalade’ ve ‘hakiki’ gibi sözcükler derecelendirme almaz.', ('mükemmel', 'fevkalade', 'hakikî')),
    ('dy_pl_farkli_versiyon', 'pleonasm', '(?:farklı|değişik)\\s+versiyon[a-zçğıöşü]*', 'Gereksiz sözcük: ‘farklı versiyon’', '‘Versiyon’ zaten farklı biçim/sürüm demektir; ‘farklı/değişik’ sıfatı gereksizdir.', ('versiyon', 'sürüm')),
    ('dy_pl_olarak_addetmek', 'pleonasm', 'olarak\\s+(?:addet|added)[a-zçğıöşü]*', 'Gereksiz ‘olarak’: ‘addetmek’', '‘Addetmek’ zaten ‘… olarak saymak/kabul etmek’ demektir; ‘olarak’ sözcüğü fazladır.', ('addetmek',)),
    ('dy_pl_arapca_cift_cogul', 'pleonasm', '(?:izahat|tahkirat|hatırat|hurufat|tedbirat)lar[a-zçğıöşü]*', 'Çift çoğul eki', 'Arapçada zaten çoğul olan ‘izahat, tahkirat, hatırat, hurufat’ sözcüklerine tekrar ‘-lar’ çoğul eki getirilmez.', ('izahat', 'hatırat', 'hurufat')),
    ('dy_pl_tum_cumle_alem', 'pleonasm', 'tüm\\s+cümle\\s+[aâ]lem', 'Gereksiz sözcük: ‘tüm cümle âlem’', '‘Cümle âlem’ zaten ‘bütün herkes’ demektir; ‘tüm’ sözcüğü fazladır.', ('cümle âlem',)),
    ('dy_pl_ticari_taksi', 'pleonasm', 'ticar[iî]\\s+taksi[a-zçğıöşü]*', 'Gereksiz sözcük: ‘ticari taksi’', 'Taksi zaten ücretle yolcu taşıyan ticari araçtır; yalnızca ‘taksi’ denir (Dil Yâresi).', ('taksi',)),
    ('dy_pl_taammuden_tasarlayarak', 'pleonasm', 'taammüden\\s+tasarla[a-zçğıöşü]*', 'Gereksiz tekrar: ‘taammüden tasarlayarak’', '‘Taammüden’ zaten ‘tasarlayarak’ anlamını taşır; ikisi birlikte kullanılmaz.', ('taammüden', 'tasarlayarak')),
    ('dy_pl_sel_basti', 'pleonasm', 'sel\\s+bas(?:tı[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|acak[a-zçğıöşü]*|mak|ması[a-zçğıöşü]*)', '‘su bastı’ / ‘su baskını’', '‘Sel’ zaten taşkın su demektir; deyimin doğrusu ‘su basmak’ veya ‘su baskını’dır (Dil Yâresi).', ('su bastı', 'su baskını')),
    ('dy_pl_donus_yapmak', 'style', '(?:dönüş|giriş|geçiş|çıkış)\\s+yap(?:mak|ma[a-zçğıöşü]*|tı[a-zçğıöşü]*|ıyor[a-zçğıöşü]*|aca[kğ][a-zçğıöşü]*|ar[a-zçğıöşü]*|mış[a-zçğıöşü]*|ıp|an|ın|alım)', 'Daha yalın fiil: ‘dönmek / girmek / geçmek / çıkmak’', 'Doğrudan ‘dönmek, girmek, geçmek, çıkmak’ fiilleri varken ‘yapmak’ yardımcı fiiliyle uzatmak anlatımı ağırlaştırır (Dil Yâresi).', ('dönmek', 'girmek', 'geçmek', 'çıkmak')),
    ('dy_pl_servis_hizmeti', 'pleonasm', 'servis\\s+hizmet[a-zçğıöşü]*', 'Gereksiz tekrar: ‘servis hizmeti’', '‘Servis’ zaten hizmet demektir; yerine ‘taşıma hizmeti’ veya yalnızca ‘servis’ kullanılır.', ('taşıma hizmeti', 'servis')),
    ('dy_pl_disariya_ihrac', 'pleonasm', 'dışarıya\\s+ihra[cç][a-zçğıöşü]*', 'Gereksiz sözcük: ‘dışarıya ihraç’', '‘İhraç’ zaten dışarıya satma/çıkarma anlamındadır; ‘dışarıya’ sözcüğü gereksizdir.', ('ihraç',)),
    ('dy_pl_calisma_ofisi', 'pleonasm', 'çalışma\\s+(?:ofis|büro)[a-zçğıöşü]*', 'Gereksiz sözcük: ‘çalışma ofisi/bürosu’', '‘Ofis’ ve ‘büro’ zaten çalışma yeri demektir; ‘çalışma odası’ veya yalnızca ‘ofis/büro’ denir.', ('ofis', 'büro', 'çalışma odası')),
    ('dy_pl_geri_istifa', 'pleonasm', 'geri\\s+istifa[a-zçğıöşü]*', 'Anlamsız yineleme: ‘geri istifa’', 'İstifanın ilerisi gerisi olmaz; yalnızca ‘istifa’ denir.', ('istifa',)),
    ('dy_pl_ayaklari_yalinayak', 'pleonasm', 'ayaklar[ıi]\\s+yalınayak', 'Anlatım bozukluğu: ‘ayakları yalınayak’', '‘Yalınayak’ zaten ‘ayakları çıplak’ demektir; ‘kız yalınayak’ veya ‘ayakları çıplak’ denir.', ('yalınayak', 'ayakları çıplak')),
    ('dy_pl_kamuoyu_tepkisi', 'style', 'kamuoyunun\\s+tepki[a-zçğıöşü]*', 'Daha yalın ifade: ‘kamunun/halkın tepkisi’', '‘Kamuoyu’ kamunun görüş ve tepkisini ifade eder; ‘kamunun tepkisi’ veya ‘halkın tepkisi’ daha durudur (Dil Yâresi).', ('kamunun tepkisi', 'halkın tepkisi')),
    ('dy_pl_dil_adi_dili', 'pleonasm', '(?:fransızca|ingilizce|ispanyolca|almanca|italyanca|rusça|arapça|farsça|japonca|çince|türkçe)\\s+dil(?:i(?:n[aei]|nd[ae]n?)?|ler(?:i(?:n[aei]|nd[ae]n?)?)?)', '‘-ca/-ce’ zaten dil adı kurar', '‘İngilizce, Fransızca’ gibi adlar zaten dil bildirir; ‘İngiliz dili’ veya yalnızca ‘İngilizce’ denir (Dil Yâresi).', ('İngilizce', 'Fransızca')),
    ('dy_pl_kisaltma_tekrar', 'pleonasm', '(?:tem\\s+otoyol[a-zçğıöşü]*|gap\\s+proje[a-zçğıöşü]*|(?:ötv|kdv|mtv)\\s+vergi[a-zçğıöşü]*)', 'Kısaltma içindeki sözcük yinelenmiş', 'ÖTV (Özel Tüketim Vergisi), KDV, GAP (Güneydoğu Anadolu Projesi), TEM zaten son sözcüğü içerir; tekrarlanmaz (Dil Yâresi).', ('ÖTV', 'KDV', 'GAP', 'TEM')),
    ('dy_pl_buldok_kopegi', 'pleonasm', '(?:buldok|kaniş|seter|puanter|doberman|rottweiler|pitbull)\\s+köpeğ[a-zçğıöşü]*', 'Gereksiz sözcük: cins adı zaten köpektir', '‘Buldok, kaniş, seter’ gibi köpek cins adlarının yanına ayrıca ‘köpeği’ getirilmez.', ('buldok', 'kaniş')),
    ('dy_pl_zorla_tecavuz', 'pleonasm', 'zorla\\s+tecavüz', 'Gereksiz sözcük: ‘zorla tecavüz’', 'Tecavüz zaten rıza dışında gerçekleşir; ‘zorla’ sözcüğü gereksizdir.', ('tecavüz',)),
    ('dy_pl_arka_fon', 'pleonasm', 'arka\\s+fon(?:u|da|dan|una)?', 'Gereksiz sözcük: ‘arka fon’', '‘Fon’ zaten arka plan demektir; ‘arka fon’ gereksiz yinelemedir (Dil Yâresi).', ('fon',)),
    ('dy_pl_tasit_araci', 'pleonasm', 'taşıt\\s+arac[ıi][a-zçğıöşü]*', '‘taşıma aracı’ / ‘taşıt’', '‘Taşıt’ zaten ‘taşıma aracı’ anlamına geldiğinden ‘taşıt aracı’ gereksiz tekrardır (Dil Yâresi).', ('taşıma aracı', 'taşıt')),
    ('dy_pl_uzun_maraton', 'pleonasm', '(?:uzun|kısa)\\s+(?:bir\\s+)?maraton[a-zçğıöşü]*', 'Gereksiz sıfat: ‘uzun/kısa maraton’', 'Maratonun mesafesi sabit ve uzundur; ‘uzun maraton’ veya ‘kısa maraton’ denmez (Dil Yâresi).', ('maraton',)),
    ('dy_pl_ilk_once', 'style', 'ilk\\s+önce', 'Daha yalın ifade: ‘önce’', '‘Önce’ zaten ilk sırayı bildirir; ‘ilk’ sözcüğü çıkarıldığında anlatım sadeleşir (Dil Yâresi).', ('önce',)),
    ('dy_sp_makine', 'grammar', 'makina(?:lar(?:[ıa]|d[ae]n?|[ıi]n)?|s(?:[ıi]|ın(?:d[ae]n?|a|ı)?)?|y[ıa]|d[ae]n?|n[ıi]n)?', 'Yazım yanlışı: makine', 'Güncel Türkçede ve TDK Yazım Kılavuzu\'nda sözcüğün doğru yazımı "makina" değil "makine"dir.', ('makine',)),
    ('dy_sp_dakka', 'grammar', 'dakka(?:ya|da|dan|m|n|sı|sında|lar[a-zçğıöşü]*)?', "'dakka' yerine 'dakika' yazılmalıdır.", "'Dakika' sözcüğünün orta hecesi düşürülerek 'dakka' biçiminde yazılması yanlıştır. (Büyük harfle başlayan 'Dakka' şehir adıyla karışmaması için yalnızca küçük harfli kullanımlar denetlenir.)", ('dakika',)),
)


AKSOY_RULES = (
    ('oa_gr_ebilinmek', 'grammar', '[a-zçğıöşü]{2,}[ae]bilin(?:ir|iyor|ecek|eceğ|di|miş|se|sin|mesi|me|en|erek|ip)[a-zçğıöşü]*', "Yeterlik eyleminde edilgenlik eki '-bil-' eylemine değil, ana eyl…", "Yeterlik eyleminde edilgenlik eki '-bil-' eylemine değil, ana eyleme eklenir (örn. 'verilebilir', 'alınabiliyor', 'görülebilir'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_gr_ebilmemek', 'grammar', '[a-zçğıöşü]{2,}(?:[ae]bilem[ae]z[a-zçğıöşü]*|[ae]bilm(?:ez|az|eme|ama|edi|adı|emiş|amış|iyor|ıyor|eyecek|ayacak|eyeceğ|ayacağ)[a-zçğıöşü]*)', "Türkiye Türkçesinde yeterlik eyleminin olumsuzu '-ebilme-' ile de…", "Türkiye Türkçesinde yeterlik eyleminin olumsuzu '-ebilme-' ile değil '-eme-/-ama-' ile yapılır (örn. 'geçemez', 'olamamaları', 'geliştirememiş'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_gr_kactirmak', 'grammar', 'kaçtır(?:mak|ma|dı|mış|ıyor|acak|acağ|ır|ıl|ın|ıp|arak|an|sa|sın)[a-zçğıöşü]*', "'Kaçmak' eyleminin ettirgeni 'kaçtırmak' değil, 'kaçırmak'tır", "'Kaçmak' eyleminin ettirgeni 'kaçtırmak' değil, 'kaçırmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kaçırmak',)),
    ('oa_gr_yiyilmek', 'grammar', 'yiyil(?:mek|me|di|miş|iyor|ecek|eceğ|ir|ip|erek|en|se|sin)[a-zçğıöşü]*', "'Yemek' eyleminin edilgeni 'yiyilmek' değil, 'yenilmek'tir", "'Yemek' eyleminin edilgeni 'yiyilmek' değil, 'yenilmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yenilmek',)),
    ('oa_gr_aritlanmak', 'grammar', 'arıtlan(?:mak|ma|dı|mış|ıyor|acak|acağ|ır|ıp|arak|an|sa|sın)[a-zçğıöşü]*', "'Arıtmak' eyleminin edilgeni 'arıtlanmak' değil, 'arıtılmak'tır", "'Arıtmak' eyleminin edilgeni 'arıtlanmak' değil, 'arıtılmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('arıtılmak',)),
    ('oa_gr_erdemlik', 'grammar', 'erdemli(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]*)', "'Erdemlik' yerine 'erdem' veya 'erdemlilik' kullanılmalıdır", "'Erdemlik' yerine 'erdem' veya 'erdemlilik' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('erdem', 'erdemlilik')),
    ('oa_gr_guvencelik', 'grammar', 'güvenceli(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]*)', "'Güvencelik' yanlış türetmedir", "'Güvencelik' yanlış türetmedir; yerine 'güvence' veya 'güvenlik' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('güvence', 'güvenlik')),
    ('oa_gr_kokturmak', 'grammar', 'koktur(?:mak|ma|du|muş|uyor|acak|acağ|ur|ul|up|arak|an|sa|sun)[a-zçğıöşü]*', "'Kokmak' eyleminin ettirgeni 'kokturmak' değil, 'kokutmak'tır", "'Kokmak' eyleminin ettirgeni 'kokturmak' değil, 'kokutmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kokutmak',)),
    ('oa_gr_alikoyulmak', 'grammar', 'alıkoyul(?:mak|ma|du|muş|uyor|acak|acağ|ur|up|arak|an|sa|sun)[a-zçğıöşü]*', "'Alıkoymak' eyleminin edilgeni 'alıkoyulmak' değil, 'alıkonulmak'tır", "'Alıkoymak' eyleminin edilgeni 'alıkoyulmak' değil, 'alıkonulmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('alıkonulmak',)),
    ('oa_gr_koyuluvermek', 'grammar', 'koyuluver(?:mek|me|di|miş|iyor|ecek|eceğ|ir|ip|erek|en|se|sin)[a-zçğıöşü]*', "'Koyuvermek' eyleminin edilgeni 'koyuluvermek' değil, 'koyuverilm…", "'Koyuvermek' eyleminin edilgeni 'koyuluvermek' değil, 'koyuverilmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('koyuverilmek',)),
    ('oa_gr_kendinden_gectirilmek', 'grammar', 'kendinden\\s+geçtiril(?:mek|me|di|miş|iyor|ecek|eceğ|ir|ip|erek|en|se|sin)[a-zçğıöşü]*', "'Kendinden geçmek' deyiminin ettirgen-edilgeni 'kendinden geçtiri…", "'Kendinden geçmek' deyiminin ettirgen-edilgeni 'kendinden geçtirilmek' değil, 'kendinden geçirilmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('kendinden geçirilmek',)),
    ('oa_gr_hosgoruluk', 'grammar', 'hoşgörülü(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]*)', "'Hoşgörülük' yanlış türetmedir", "'Hoşgörülük' yanlış türetmedir; 'hoşgörü' veya 'hoşgörülülük' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('hoşgörü', 'hoşgörülülük')),
    ('oa_gr_pahalilatmak', 'grammar', 'pahalılat(?:mak|ma|tı|mış|ıyor|acak|acağ|ır|ıl|ıp|arak|an|sa|sın)[a-zçğıöşü]*', "'Pahalılatmak' yanlış türetmedir", "'Pahalılatmak' yanlış türetmedir; doğrusu 'pahalılaştırmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('pahalılaştırmak',)),
    ('oa_gr_cirkinletmek', 'grammar', 'çirkinlet(?:mek|me|ti|miş|iyor|ecek|eceğ|ir|il|ip|erek|en|se|sin)[a-zçğıöşü]*', "'Çirkinletmek' yanlış türetmedir", "'Çirkinletmek' yanlış türetmedir; doğrusu 'çirkinleştirmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('çirkinleştirmek',)),
    ('oa_gr_arinlamak', 'grammar', 'arınl(?:a(?:mak|ma|dı|mış|yacak|yacağ|r|n|yıp|yarak|yan)|ıyor)[a-zçğıöşü]*', "'Arınlamak' yanlış türetmedir", "'Arınlamak' yanlış türetmedir; 'arıtmak' veya 'arılaştırmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('arıtmak', 'arılaştırmak')),
    ('oa_gr_onemiyyet', 'grammar', 'önem+[iy]+et[a-zçğıöşü]*', "'Önemiyyet' ('ehemmiyet'e benzetilerek yapılmış) yanlış bir sözcü…", "'Önemiyyet' ('ehemmiyet'e benzetilerek yapılmış) yanlış bir sözcüktür; doğrusu 'önem'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('önem',)),
    ('oa_gr_okunulmak', 'grammar', 'okunul(?:mak|ma|du|muş|uyor|acak|acağ|ur|up|arak|an|sa|sun)[a-zçğıöşü]*', "'Okunulmak' çift edilgen yapılıdır", "'Okunulmak' çift edilgen yapılıdır; doğrusu 'okunmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('okunmak',)),
    ('oa_sp_yesyeni', 'grammar', 'yesyeni', "'Yeni' sözcüğünün pekiştirilmiş biçimi 'yesyeni' değil, 'yepyeni'dir", "'Yeni' sözcüğünün pekiştirilmiş biçimi 'yesyeni' değil, 'yepyeni'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yepyeni',)),
    ('oa_gr_bolgevi', 'grammar', 'bölgev[iî]', "Türkçe köke Arapça '-vi' eki getirilmez", "Türkçe köke Arapça '-vi' eki getirilmez; 'bölgevi' yerine 'bölgesel' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('bölgesel',)),
    ('oa_ww_ivecenlige_getirmek', 'style', 'ivecenliğe\\s+getir[a-zçğıöşü]*', "'İvecen' aceleci kişi demektir", "'İvecen' aceleci kişi demektir; iş için 'ivecenliğe getirmek' değil 'ivediliğe (aceleye) getirmek' denir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ivediliğe getirmek', 'aceleye getirmek')),
    ('oa_ww_kendini_tanistirmak', 'style', 'kendi(?:ni|sini|mi|mizi)\\s+tanıştır[a-zçğıöşü]*', "Kişinin kendini başkasının tanımasını sağlaması 'tanıştırmak' değ…", "Kişinin kendini başkasının tanımasını sağlaması 'tanıştırmak' değil 'tanıtmak'tır (örn. 'kendini tanıttı'). (Ömer Asım Aksoy – Dil Yanlışları)", ('tanıtmak',)),
    ('oa_ww_ogretim_gormek', 'style', 'öğretim\\s+gör(?:mek|me|dü|müş|üyor|ecek|eceğ|ür|üp|erek|en|se)[a-zçğıöşü]*', "'Öğretim' bilgi verme, 'öğrenim' bilgi edinme işidir", "'Öğretim' bilgi verme, 'öğrenim' bilgi edinme işidir; öğrenci için 'öğretim görmek' değil 'öğrenim görmek' denir. (Ömer Asım Aksoy – Dil Yanlışları)", ('öğrenim görmek',)),
    ('oa_ww_oyle_goruluyor_ki', 'style', 'öyle\\s+görülüyor\\s+ki', "Kendini o biçimde göstermek anlamında edilgen 'görülüyor' değil,…", "Kendini o biçimde göstermek anlamında edilgen 'görülüyor' değil, dönüşlü 'görünüyor' ('öyle görünüyor ki') kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('öyle görünüyor ki',)),
    ('oa_ww_olumlu_tepki', 'style', '(?:olumlu|müspet)\\s+tepki[a-zçğıöşü]*', "'Tepki' ters/olumsuz karşı davranıştır", "'Tepki' ters/olumsuz karşı davranıştır; olumlu durumlar için 'olumlu karşılık' veya 'olumlu etki' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('olumlu karşılık', 'olumlu etki')),
    ('oa_ww_sakinilmaz', 'style', 'sakınılmaz[a-zçğıöşü]*', "'Önüne geçilemez' anlamında 'sakınılmaz' değil, 'kaçınılmaz' kull…", "'Önüne geçilemez' anlamında 'sakınılmaz' değil, 'kaçınılmaz' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kaçınılmaz',)),
    ('oa_ww_tarihi_carptirmak', 'style', '(?:tarihi|tarihin|gerçeği|gerçeğin|gerçekleri|gerçeklerin|sözü|sözleri|olayı|olayları)\\s+(?:bu\\s+kadar\\s+)?çarptır[a-zçğıöşü]*', "'Gerçeğe aykırı hâle getirmek' anlamında 'çarptırmak' değil, 'çar…", "'Gerçeğe aykırı hâle getirmek' anlamında 'çarptırmak' değil, 'çarpıtmak' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('çarpıtmak',)),
    ('oa_ww_somurgesi_altinda', 'style', 'sömürgesi\\s+altında', "'Sömürge' sömürülen ülke, 'sömürü' sömürme eylemidir", "'Sömürge' sömürülen ülke, 'sömürü' sömürme eylemidir; 'sömürgesi altında' yerine 'sömürüsü altında' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('sömürüsü altında',)),
    ('oa_ww_onanmaz_yara', 'grammar', 'onanmaz\\s+yara[a-zçğıöşü]*', "'İyileşmez' anlamındaki sözcük 'onanmaz' değil, 'onulmaz'dır", "'İyileşmez' anlamındaki sözcük 'onanmaz' değil, 'onulmaz'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('onulmaz yara',)),
    ('oa_ww_altindan_kalkinamaz', 'grammar', 'altından\\s+kalkınamaz[a-zçğıöşü]*', "'Kalkınmak' ekonomik gelişme anlamındadır", "'Kalkınmak' ekonomik gelişme anlamındadır; deyimin doğrusu 'altından kalkılamaz'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('altından kalkılamaz',)),
    ('oa_ww_ne_dek_o_dek', 'grammar', '(?:ne|o|bu)\\s+(?:dek|değin)', "'Dek/değin' yalnız '-e' yönelme durumuyla kullanılır", "'Dek/değin' yalnız '-e' yönelme durumuyla kullanılır; ölçü/derece için 'ne/o/bu denli' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ne denli', 'o denli', 'bu denli')),
    ('oa_ww_ta_ki_kadar', 'grammar', 'ta\\s+ki\\s+[^.!?;,\\n]{2,65}\\b(?:kadar|değin|dek)\\b', "'Ta ki' amaç bildirir ve istek/emir kipiyle kullanılır", "'Ta ki' amaç bildirir ve istek/emir kipiyle kullanılır; '-e kadar / -e değin' ile birlikte 'ta ki' değil 'ta' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_ww_maya_zorunlu', 'grammar', '[a-zçğıöşü]{2,}(?:maya|meye)\\s+zorunlu(?:\\s+ol[a-zçğıöşü]*)?', "'Zorunlu' (mecburi) sıfattır", "'Zorunlu' (mecburi) sıfattır; 'mecbur' anlamında '-maya/-meye zorunlu' değil, '-mak/-mek zorunda' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_ww_isik_yankilanmak', 'style', '(?:ışığı|ışıkları|ışık)\\s+yankılan[a-zçğıöşü]*', "Ses yankılanır, ışık ise 'yansır'", "Ses yankılanır, ışık ise 'yansır'. (Ömer Asım Aksoy – Dil Yanlışları)", ('yansımak',)),
    ('oa_ww_arik_dil', 'grammar', 'arık\\s+(?:bir\\s+)?dil[a-zçğıöşü]*', "'Arık' zayıf/cılız demektir", "'Arık' zayıf/cılız demektir; 'temiz, öz' anlamında 'arı dil' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('arı dil',)),
    ('oa_sp_hudud', 'grammar', 'hudud(?:lar[a-zçğıöşü]*|da|dan|ta|tan|suz|lu)?', "Arapça kökenli 'hudut' sözcüğü ünsüzle başlayan ek aldığında veya…", "Arapça kökenli 'hudut' sözcüğü ünsüzle başlayan ek aldığında veya yalın hâlde 't' ile yazılır ('hudut', 'hudutlar'). (Ömer Asım Aksoy – Dil Yanlışları)", ('hudut',)),
    ('oa_sp_andlasma', 'grammar', 'andlaşma[a-zçğıöşü]*', "TDK'ye göre 'andlaşma' değil, 'antlaşma' yazılır", "TDK'ye göre 'andlaşma' değil, 'antlaşma' yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('antlaşma',)),
    ('oa_sp_andda', 'grammar', 'andd(?:a|an)', "Ünsüz benzeşmesi kuralına göre 'andda/anddan' değil, 'antta/antta…", "Ünsüz benzeşmesi kuralına göre 'andda/anddan' değil, 'antta/anttan' yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('antta', 'anttan')),
    ('oa_sp_takibeden', 'grammar', 'taki[bp]ed[a-zçğıöşü]*|taki[bp]et[a-zçğıöşü]*', "Ses olayı bulunmadığından 'takip etmek' ayrı yazılır", "Ses olayı bulunmadığından 'takip etmek' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('takip etmek',)),
    ('oa_sp_sahibolmak', 'grammar', 'sahibol[a-zçğıöşü]*', "Ses olayı bulunmadığından 'sahip olmak' ayrı yazılır", "Ses olayı bulunmadığından 'sahip olmak' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('sahip olmak',)),
    ('oa_sp_isnadolunmak', 'grammar', 'isna[dt]olun[a-zçğıöşü]*', "Ses olayı bulunmadığından 'isnat olunmak' ayrı yazılır", "Ses olayı bulunmadığından 'isnat olunmak' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('isnat olunmak',)),
    ('oa_sp_yeralmak', 'grammar', 'yeral(?:mak|ma|an|ıyor|dı|mış|acak|acağ|ır|ıp|arak|sa|sın)[a-zçğıöşü]*', "'Yer almak' ayrı yazılır", "'Yer almak' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('yer almak',)),
    ('oa_sp_yanyana', 'grammar', 'yanyana', "İkilemeler ayrı yazılır: 'yan yana'", "İkilemeler ayrı yazılır: 'yan yana'. (Ömer Asım Aksoy – Dil Yanlışları)", ('yan yana',)),
    ('oa_sp_sozetmek', 'grammar', 'sözet(?:mek|me|ti|miş|iyor|ecek|eceğ|er|ip|erek|en|se|sin|tiği|tiğ)[a-zçğıöşü]*', "Ses olayı bulunmadığından 'söz etmek' ayrı yazılır", "Ses olayı bulunmadığından 'söz etmek' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('söz etmek',)),
    ('oa_sp_hergun', 'grammar', 'hergün', "'Her gün' ayrı yazılır", "'Her gün' ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('her gün',)),
    ('oa_sp_yolacmak', 'grammar', 'yolaç(?:mak|ma|tı|mış|ıyor|acak|acağ|ar|ıp|arak|an|sa|sın|tığı|tığ)[a-zçğıöşü]*', "'Yol açmak' deyimi ayrı yazılır", "'Yol açmak' deyimi ayrı yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('yol açmak',)),
    ('oa_sp_on_gormek', 'grammar', 'ön\\s+gör(?:mek|me|mü|dü|müş|üyor|ecek|eceğ|ür|üp|erek|en|se|sün|düğü|düğ|ül)[a-zçğıöşü]*', "'Öngörmek' bitişik yazılır", "'Öngörmek' bitişik yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('öngörmek',)),
    ('oa_sp_baglac_ki_bitisik', 'grammar', 'yeterki|belliki|diyelimki', "Bağlaç olan 'ki' ayrı yazılır ('yeter ki', 'belli ki', 'diyelim ki')", "Bağlaç olan 'ki' ayrı yazılır ('yeter ki', 'belli ki', 'diyelim ki'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_sp_hemde_simdide', 'grammar', 'hemde|şimdide', "Bağlaç olan 'de' ayrı yazılır ('hem de', 'şimdi de')", "Bağlaç olan 'de' ayrı yazılır ('hem de', 'şimdi de'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_sp_azda_olsa', 'grammar', 'azda\\s+olsa', "Bağlaç olan 'da' ayrı yazılır: 'az da olsa'", "Bağlaç olan 'da' ayrı yazılır: 'az da olsa'. (Ömer Asım Aksoy – Dil Yanlışları)", ('az da olsa',)),
    ('oa_sp_unsuz_benzesmesi', 'grammar', 'herkesce|basdı[a-zçğıöşü]*|açdı[a-zçğıöşü]*|ruhdur', 'Sert ünsüzle biten sözcüklere gelen ekler ünsüz benzeşmesine uğra…', "Sert ünsüzle biten sözcüklere gelen ekler ünsüz benzeşmesine uğrar ('herkesçe', 'bastı', 'açtı', 'ruhtur'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_sp_tekzib', 'grammar', 'tekzib', "Sözcük sonunda 'b' bulunmaz", "Sözcük sonunda 'b' bulunmaz; doğrusu 'tekzip'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tekzip',)),
    ('oa_sp_red_karari', 'grammar', 'red\\s+(?:karar[a-zçğıöşü]*|oy[a-zçğıöşü]*)', "Yalın hâlde 'red' değil, 'ret' yazılır ('ret kararı', 'ret oyu')", "Yalın hâlde 'red' değil, 'ret' yazılır ('ret kararı', 'ret oyu'). (Ömer Asım Aksoy – Dil Yanlışları)", ('ret kararı', 'ret oyu')),
    ('oa_sp_migde', 'grammar', 'miğde[a-zçğıöşü]*', "TDK'ye göre 'miğde' değil, 'mide' yazılır", "TDK'ye göre 'miğde' değil, 'mide' yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('mide',)),
    ('oa_sp_nakte', 'grammar', 'nakte', "'Nakit' sözcüğü yönelme eki aldığında yumuşar: 'nakde'", "'Nakit' sözcüğü yönelme eki aldığında yumuşar: 'nakde'. (Ömer Asım Aksoy – Dil Yanlışları)", ('nakde',)),
    ('oa_sp_sira_sayi_eki', 'grammar', "(?:[0-9]*[158]['’]?\\s*nc[ıiuü]|[0-9]*[34]['’]?\\s*nc[uü]|[0-9]*9['’]?\\s*nc[ıu]|[0-9]*[27]['’]?\\s*inci|[0-9]*6['’]?\\s*ıncı)[a-zçğıöşü]*", "Sıra sayı eki rakamın okunuşuna göre yazılır (ünsüzle bitenlere '…", "Sıra sayı eki rakamın okunuşuna göre yazılır (ünsüzle bitenlere '-inci/-ıncı/-uncu/-üncü', ünlüyle bitenlere '-nci/-ncı'; örn. 8'inci, 2'nci, 6'ncı, 7'nci). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_pl_mevcut_bulunmamak', 'pleonasm', 'mevcut\\s+bulun(?:mamak|muyor|maz|madı|mamış|mamaktadır)[a-zçğıöşü]*', "'Mevcut bulunmamak' gereksiz yinelemedir", "'Mevcut bulunmamak' gereksiz yinelemedir; yalnızca 'bulunmamak' veya 'yok olmak' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('bulunmamak',)),
    ('oa_pl_daki_mevcut', 'pleonasm', '[a-zçğıöşü]{3,}(?:daki|deki|taki|teki)\\s+mevcut', "'-daki/-deki' eki 'bulunan, mevcut' anlamını taşıdığından 'mevcut…", "'-daki/-deki' eki 'bulunan, mevcut' anlamını taşıdığından 'mevcut' sözcüğü gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_pl_madut_sayilmak', 'pleonasm', 'madut\\s+sayıl[a-zçğıöşü]*', "'Madut' zaten 'sayılmış' demektir", "'Madut' zaten 'sayılmış' demektir; 'madut sayılmak' gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('sayılmak',)),
    ('oa_pl_saat_muddetle', 'pleonasm', '(?:saat|dakika|gün|hafta|ay|yıl)\\s+(?:müddetle|süre\\s*yle|süre\\s+ile)', "Zaman birimi zaten süre belirttiğinden 'müddetle' veya 'süre ile'…", "Zaman birimi zaten süre belirttiğinden 'müddetle' veya 'süre ile' sözü gereksizdir (örn. 'iki saat konuştular'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_pl_su_kadar_miktarda', 'pleonasm', '(?:şu|bu|o|ne)\\s+kadar\\s+miktarda', "'Kadar' ve 'miktarda' aynı anlamı taşır", "'Kadar' ve 'miktarda' aynı anlamı taşır; ikisinden biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('şu kadar', 'şu miktarda')),
    ('oa_pl_demek_anlamini_tasir', 'pleonasm', 'demek\\s+anlamın[ıa]\\s+(?:taşır|gelir)', "'Demek' ve 'anlamını taşır' birlikte kullanılmaz", "'Demek' ve 'anlamını taşır' birlikte kullanılmaz; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('anlamını taşır', 'demektir')),
    ('oa_pl_halen_yururlukte', 'pleonasm', 'h[aâ]len\\s+yürürlükte\\s+(?:bulunan|olan)', "'Yürürlükte bulunan' zaten şimdiki zamanı içerir", "'Yürürlükte bulunan' zaten şimdiki zamanı içerir; 'hâlen' sözcüğü gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yürürlükte olan', 'yürürlükteki')),
    ('oa_pl_tefsir_ile_yorumlama', 'pleonasm', 'tefsir\\s+(?:ile|ve)\\s+yorumla[a-zçğıöşü]*', "'Tefsir' zaten 'yorumlama' demektir", "'Tefsir' zaten 'yorumlama' demektir; ikisinin birlikte kullanılması gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yorumlama',)),
    ('oa_pl_cicegi_burnunda_taze', 'pleonasm', 'çiçeği\\s+burnunda\\s+taze', "'Çiçeği burnunda' zaten 'çok taze' demektir", "'Çiçeği burnunda' zaten 'çok taze' demektir; 'taze' sözcüğü gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('çiçeği burnunda', 'taze')),
    ('oa_pl_fakat_buna_ragmen', 'pleonasm', '(?:fakat|ama|ancak|lakin)\\s+buna\\s+(?:rağmen|karşın)', "'Fakat/ama/ancak' ile 'buna rağmen/karşın' aynı karşıtlık işlevin…", "'Fakat/ama/ancak' ile 'buna rağmen/karşın' aynı karşıtlık işlevini görür; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('buna rağmen', 'buna karşın', 'ancak')),
    ('oa_pl_ve_hem_de', 'pleonasm', 've\\s+hem\\s+de(?:\\s+aynı\\s+zamanda)?', "'Ve hem de' ifadesinde 've' gereksizdir", "'Ve hem de' ifadesinde 've' gereksizdir; yalnızca 'hem de' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('hem de',)),
    ('oa_pl_bundan_boyle_artik', 'pleonasm', 'bundan\\s+böyle\\s+artık', "'Bundan böyle' ve 'artık' aynı anlamı taşır", "'Bundan böyle' ve 'artık' aynı anlamı taşır; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('bundan böyle', 'artık')),
    ('oa_pl_itibaren_basla', 'pleonasm', "[a-zçğıöşü0-9.']+(?:dan|den|tan|ten)\\s+itibaren\\s+başl(?:a|ıyor|adı|amış|ar|ayacak)[a-zçğıöşü]*", "'-dan itibaren' zaten '-dan başlayarak' demektir", "'-dan itibaren' zaten '-dan başlayarak' demektir; 'başlamak' eylemiyle birlikte 'itibaren' gereksizdir (örn. '86. sayıdan başlıyor'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_pl_devre_donemi', 'pleonasm', 'devre\\s+dönem[a-zçğıöşü]*', "'Devre' ve 'dönem' eş anlamlıdır", "'Devre' ve 'dönem' eş anlamlıdır; 'devre dönemi' yerine yalnızca 'dönem' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('dönem',)),
    ('oa_pl_yayin_ve_nesriyat', 'pleonasm', 'yayın\\s+ve\\s+neşriyat[a-zçğıöşü]*', "'Yayın' ve 'neşriyat' eş anlamlıdır", "'Yayın' ve 'neşriyat' eş anlamlıdır; birlikte kullanılması gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yayın',)),
    ('oa_pl_tesekkur_ve_sukran', 'pleonasm', 'teşekkür\\s+ve\\s+şükran[a-zçğıöşü]*', "'Teşekkür' ve 'şükran' aynı anlamı taşır", "'Teşekkür' ve 'şükran' aynı anlamı taşır; ikisinin birlikte kullanılması gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('teşekkür', 'şükran')),
    ('oa_pl_kosul_ve_sart', 'pleonasm', 'koşul\\s+ve\\s+şart[a-zçğıöşü]*|şart\\s+ve\\s+koşul[a-zçğıöşü]*', "'Koşul' ve 'şart' eş anlamlıdır", "'Koşul' ve 'şart' eş anlamlıdır; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('koşul', 'şart')),
    ('oa_pl_zorunlu_mecburiyet', 'pleonasm', 'zorunlu\\s+mecburiyet[a-zçğıöşü]*', "'Zorunlu mecburiyet' eş anlamlı sözcük yinelemesidir", "'Zorunlu mecburiyet' eş anlamlı sözcük yinelemesidir; 'zorunluluk' veya 'mecburiyet' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('zorunluluk', 'mecburiyet')),
    ('oa_pl_elverisli_ve_musait', 'pleonasm', 'elverişli\\s+ve\\s+müsait[a-zçğıöşü]*', "'Elverişli' ve 'müsait' eş anlamlıdır", "'Elverişli' ve 'müsait' eş anlamlıdır; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('elverişli',)),
    ('oa_pl_tahliye_saliveril', 'pleonasm', 'tahliye\\s+edil(?:erek|ip)\\s+salıveril[a-zçğıöşü]*', "'Tahliye edilmek' zaten 'salıverilmek' demektir", "'Tahliye edilmek' zaten 'salıverilmek' demektir; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('salıverilmek', 'tahliye edilmek')),
    ('oa_pl_ama_ne_var_ki', 'pleonasm', '(?:ama|yalnız|ancak|fakat)\\s+(?:ne\\s+var\\s+ki|şu\\s+kadar\\s+var\\s+ki|şu\\s+da\\s+var\\s+ki)', "'Ama/yalnız/ancak/fakat' ile 'ne var ki / şu da var ki' aynı işle…", "'Ama/yalnız/ancak/fakat' ile 'ne var ki / şu da var ki' aynı işlevi görür; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ne var ki', 'ancak')),
    ('oa_pl_cetin_ve_zor', 'pleonasm', 'çetin\\s+ve\\s+zor|zor\\s+ve\\s+çetin|güç\\s+ve\\s+müşkül', 'Eş anlamlı sözcüklerin birlikte kullanılması gereksiz yinelemedir', 'Eş anlamlı sözcüklerin birlikte kullanılması gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)', ('çetin', 'zor', 'güç')),
    ('oa_pl_saygi_ve_hurmet', 'pleonasm', 'saygı\\s+(?:ve|ile)\\s+hürmet[a-zçğıöşü]*', "'Saygı' ve 'hürmet' eş anlamlıdır", "'Saygı' ve 'hürmet' eş anlamlıdır; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('saygı',)),
    ('oa_pl_durak_yeri', 'pleonasm', 'durak\\s+yer(?:i|ine|inde|inden|leri|lerine|lerinde)', "'Durak' zaten 'durulan yer' demektir", "'Durak' zaten 'durulan yer' demektir; 'durak yeri' yerine yalnızca 'durak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('durak',)),
    ('oa_pl_bu_sebepten_dolayi', 'pleonasm', 'bu\\s+(?:sebepten|nedenden)\\s+(?:dolayı|ötürü)', "'Bu sebepten/nedenden' ve 'dolayı/ötürü' aynı nedenlik anlamını y…", "'Bu sebepten/nedenden' ve 'dolayı/ötürü' aynı nedenlik anlamını yineler; 'bu nedenle' veya 'bundan dolayı' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('bu sebeple', 'bu nedenle', 'bundan dolayı')),
    ('oa_pl_guzergah_uzerinde', 'pleonasm', 'güzerg[aâ]h(?:ı|ın)?\\s+üzerinde', "'Güzergâh' zaten 'yol üzeri' demektir", "'Güzergâh' zaten 'yol üzeri' demektir; 'güzergâhı üzerinde' yerine 'güzergâhında' veya 'yol üzerinde' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('güzergâhında', 'yol üzerinde')),
    ('oa_pl_daha_henuz', 'pleonasm', 'daha\\s+henüz', "'Daha' ve 'henüz' aynı anlamı taşır", "'Daha' ve 'henüz' aynı anlamı taşır; ikisi birlikte kullanılmaz. (Ömer Asım Aksoy – Dil Yanlışları)", ('daha', 'henüz')),
    ('oa_pl_yoksul_ve_fakir', 'pleonasm', 'yoksul\\s+ve\\s+fakir[a-zçğıöşü]*|fakir\\s+ve\\s+yoksul[a-zçğıöşü]*', "'Yoksul' ve 'fakir' eş anlamlıdır", "'Yoksul' ve 'fakir' eş anlamlıdır; biri gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yoksul',)),
    ('oa_pl_halihazirdaki_durum', 'pleonasm', 'h[aâ]l[- ]?i\\s*hazırda(?:ki)?\\s+durum[a-zçğıöşü]*', "'Hâlihazırda' zaten 'şimdiki durumda' demektir", "'Hâlihazırda' zaten 'şimdiki durumda' demektir; ayrıca 'durum' sözcüğüne gerek yoktur. (Ömer Asım Aksoy – Dil Yanlışları)", ('hâlihazırda', 'şimdiki durum')),
    ('oa_pl_az_daha_eyaz', 'pleonasm', 'az\\s+daha\\s+[a-zçğıöşü]{2,}[ae]yaz[a-zçğıöşü]*', "Yaklaşma eylemi ('-eyaz-') zaten 'az daha' anlamını taşır", "Yaklaşma eylemi ('-eyaz-') zaten 'az daha' anlamını taşır; 'az daha' sözü gereksizdir. (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_pl_tahrip_ve_yik', 'pleonasm', 'tahrip\\s+ve\\s+yık[a-zçğıöşü]*|terk\\s+ve\\s+bırak[a-zçğıöşü]*', 'Eş anlamlı iki eylemin birlikte kullanılması gereksiz yinelemedir…', "Eş anlamlı iki eylemin birlikte kullanılması gereksiz yinelemedir ('yıkmak' / 'bırakmak' yeterlidir). (Ömer Asım Aksoy – Dil Yanlışları)", ('yıkmak', 'bırakmak')),
    ('oa_pl_kisaltilarak_hulasa', 'pleonasm', 'kısaltılarak\\s+h[uü]lasa\\s+edil[a-zçğıöşü]*', "'Kısaltılmak' ve 'hülasa edilmek' aynı anlamı taşır", "'Kısaltılmak' ve 'hülasa edilmek' aynı anlamı taşır; yalnızca 'kısaltılmak' veya 'özetlenmek' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('kısaltılmak', 'özetlenmek')),
    ('oa_pl_infazin_yerine_getirilmesi', 'pleonasm', 'infaz(?:ının|ı)\\s+yerine\\s+getiril[a-zçğıöşü]*', "'İnfaz' zaten 'yerine getirme' demektir", "'İnfaz' zaten 'yerine getirme' demektir; 'infazının yerine getirilmesi' gereksiz yinelemedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('infaz edilmek', 'yerine getirilmek')),
    ('oa_st_kusku_etmek', 'style', 'kuşku\\s+e[dt][a-zçğıöşü]*', "'Kuşku etmek' yerine tek sözcükle 'kuşkulanmak' kullanılmalıdır", "'Kuşku etmek' yerine tek sözcükle 'kuşkulanmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kuşkulanmak',)),
    ('oa_st_isteginde_bulunmak', 'style', 'isteğinde\\s+bulun[a-zçğıöşü]*', 'Gereksiz yardımcı eylem kullanılmıştır', "Gereksiz yardımcı eylem kullanılmıştır; 'isteğinde bulunmak' yerine 'istemek' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('istemek',)),
    ('oa_st_basvuruda_bulunmak', 'style', 'başvuruda\\s+bulun[a-zçğıöşü]*|başvuru(?:lar)?\\s+yap[a-zçğıöşü]*', 'Gereksiz yardımcı eylem kullanılmıştır', "Gereksiz yardımcı eylem kullanılmıştır; 'başvuruda bulunmak / başvuru yapmak' yerine 'başvurmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('başvurmak',)),
    ('oa_st_duyurma_yapmak', 'style', 'duyurma(?:lar)?\\s+yap[a-zçğıöşü]*', "'Duyurma yapmak' yerine 'duyurmak' kullanılmalıdır", "'Duyurma yapmak' yerine 'duyurmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('duyurmak',)),
    ('oa_tr_son_denli', 'style', 'son\\s+denli', "'Son denli', 'son derece'nin yanlış çevirisidir", "'Son denli', 'son derece'nin yanlış çevirisidir; 'son derece' veya 'aşırı ölçüde' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('son derece', 'aşırı ölçüde')),
    ('oa_tr_uyruk_tutulmak', 'style', 'uyruk\\s+tutul[a-zçğıöşü]*', "'Tabi'nin 'uyruk' karşılığı yalnız yurttaşlık anlamındadır", "'Tabi'nin 'uyruk' karşılığı yalnız yurttaşlık anlamındadır; 'uyruk tutulmak' yerine 'tabi tutulmak' (veya 'altında bulundurulmak') kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('tabi tutulmak',)),
    ('oa_tr_yillar_var_ki', 'style', '(?:çok|yıllar|aylar|günler)\\s+var\\s+ki', "'Yıllar var ki / çok var ki' çeviri kokan bir yapıdır", "'Yıllar var ki / çok var ki' çeviri kokan bir yapıdır; yerine 'yıllardır / çoktandır' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('çoktandır', 'yıllardır', 'aylardır', 'günlerdir')),
    ('oa_st_dedikodusal', 'style', 'dedikodusal', "'Dedikodusal' özentili bir türetmedir", "'Dedikodusal' özentili bir türetmedir; yerine 'dedikodulu' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('dedikodulu',)),
    ('oa_st_zaman_boyutunda', 'style', 'zaman\\s+boyutunda', "'Zaman boyutunda' özentili bir anlatımdır", "'Zaman boyutunda' özentili bir anlatımdır; 'süre içinde' veya 'sürede' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('süre içinde', 'sürede')),
    ('oa_st_kaygi_uretmek', 'style', 'kaygı\\s+üret[a-zçğıöşü]*', "'Kaygı üretmek' özentili bir kullanımdır", "'Kaygı üretmek' özentili bir kullanımdır; 'kaygı vermek' veya 'kaygılandırmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kaygı vermek', 'kaygılandırmak')),
    ('oa_st_brifing_vermek', 'turkish_word', 'brifing\\s+ver[a-zçğıöşü]*', "'Brifing vermek' yerine Türkçe 'bilgi vermek' veya 'özet bilgi su…", "'Brifing vermek' yerine Türkçe 'bilgi vermek' veya 'özet bilgi sunmak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('bilgi vermek', 'özet bilgi sunmak')),
    ('oa_id_agac_daliyla_gurler', 'style', 'ağaç\\s+dalıyla\\s+gürler', "Atasözünün doğrusu 'ağaç yaprağıyla gürler'dir", "Atasözünün doğrusu 'ağaç yaprağıyla gürler'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ağaç yaprağıyla gürler',)),
    ('oa_id_acma_kutuyu', 'style', 'açma\\s+kutuyu,?\\s+söyletirsin\\s+kötüyü', "Atasözünün doğrusu 'açtırma kutuyu, söyletme kötüyü'dür", "Atasözünün doğrusu 'açtırma kutuyu, söyletme kötüyü'dür. (Ömer Asım Aksoy – Dil Yanlışları)", ('açtırma kutuyu, söyletme kötüyü',)),
    ('oa_id_boruda_pesrev', 'style', 'boruda\\s+peşrev\\s+olmaz', "Atasözünün doğrusu 'zurnada peşrev olmaz'dır", "Atasözünün doğrusu 'zurnada peşrev olmaz'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('zurnada peşrev olmaz',)),
    ('oa_id_it_urur_kervan_gocer', 'style', 'it\\s+ürür,?\\s+kervan\\s+göçer', "Atasözünün doğrusu 'it ürür, kervan yürür'dür", "Atasözünün doğrusu 'it ürür, kervan yürür'dür. (Ömer Asım Aksoy – Dil Yanlışları)", ('it ürür, kervan yürür',)),
    ('oa_id_iti_oldurene_surdur', 'style', 'iti\\s+öldürene\\s+sürdür[a-zçğıöşü]*', "Atasözünün doğrusu 'iti öldürene sürütürler'dir", "Atasözünün doğrusu 'iti öldürene sürütürler'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('iti öldürene sürütürler',)),
    ('oa_id_suyu_devirmis_kedi', 'style', 'suyu\\s+devirmiş\\s+kedi[a-zçğıöşü]*', "Deyimin doğrusu 'süt dökmüş kediye dönmek'tir", "Deyimin doğrusu 'süt dökmüş kediye dönmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('süt dökmüş kedi',)),
    ('oa_id_sirtinda_boza_pisirmek', 'style', '(?:sırtında|tepesinde|sırtımızda|tepemizde)\\s+boza\\s+pişir[a-zçğıöşü]*', "Deyimin doğrusu 'ensesinde boza pişirmek'tir", "Deyimin doğrusu 'ensesinde boza pişirmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ensesinde boza pişirmek',)),
    ('oa_id_kulah_sallamak', 'style', 'külah\\s+sall(?:a|ıyor)[a-zçğıöşü]*', "Deyimin doğrusu 'kavuk sallamak'tır", "Deyimin doğrusu 'kavuk sallamak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kavuk sallamak',)),
    ('oa_id_agzina_bir_kasik_bal', 'style', 'ağzına\\s+bir\\s+kaşık\\s+bal\\s+çal[a-zçğıöşü]*', "Deyimin doğrusu 'ağzına bir parmak bal çalmak'tır", "Deyimin doğrusu 'ağzına bir parmak bal çalmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('ağzına bir parmak bal çalmak',)),
    ('oa_id_yan_oturup_dogru', 'style', 'yan\\s+oturup\\s+doğru\\s+konuş[a-zçğıöşü]*', "Deyimin doğrusu 'eğri oturup doğru konuşmak'tır", "Deyimin doğrusu 'eğri oturup doğru konuşmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('eğri oturup doğru konuşmak',)),
    ('oa_id_yuzunden_dokulen', 'style', 'yüzünden\\s+dökülen\\s+(?:bin|yüz)\\s+parça[a-zçğıöşü]*', "Deyim 'yüzünden dökülen' değil, 'yüzünden düşen' biçimindedir", "Deyim 'yüzünden dökülen' değil, 'yüzünden düşen' biçimindedir. (Ömer Asım Aksoy – Dil Yanlışları)", ('yüzünden düşen bin parça',)),
    ('oa_id_kokune_kibrit_ekmek', 'style', 'köküne\\s+kibrit(?:\\s+suyu)?\\s+ek[a-zçğıöşü]*', "Deyimin doğrusu 'köküne kibrit suyu dökmek'tir", "Deyimin doğrusu 'köküne kibrit suyu dökmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('köküne kibrit suyu dökmek',)),
    ('oa_id_yarim_yanlis', 'style', 'yarım\\s+yanlış', "İkilemenin doğrusu 'yalan yanlış' veya 'yarım yamalak'tır", "İkilemenin doğrusu 'yalan yanlış' veya 'yarım yamalak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('yalan yanlış', 'yarım yamalak')),
    ('oa_id_iliklerine_sinmek', 'style', '(?:iliğine|iliklerine|iliklerime|iliklerimize)\\s+sin[a-zçğıöşü]*', "Deyimin doğrusu 'iliğine işlemek'tir ('içine sinmek' başka anlamd…", "Deyimin doğrusu 'iliğine işlemek'tir ('içine sinmek' başka anlamdadır). (Ömer Asım Aksoy – Dil Yanlışları)", ('iliğine işlemek',)),
    ('oa_id_bastan_tirnaga', 'style', 'baştan\\s+tırnağa', "Deyimin doğrusu 'tepeden tırnağa' veya 'baştan ayağa'dır", "Deyimin doğrusu 'tepeden tırnağa' veya 'baştan ayağa'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('tepeden tırnağa', 'baştan ayağa')),
    ('oa_id_icine_bit_dustu', 'style', 'içine\\s+(?:bir\\s+)?bit\\s+düş[a-zçğıöşü]*', "Deyimin doğrusu 'içine kurt düşmek'tir", "Deyimin doğrusu 'içine kurt düşmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('içine kurt düşmek',)),
    ('oa_id_mide_karistirici', 'style', 'mide\\s+karıştırıcı', "Deyimin doğrusu 'mide bulandırıcı'dır", "Deyimin doğrusu 'mide bulandırıcı'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('mide bulandırıcı',)),
    ('oa_id_saclari_diken_diken', 'style', 'saçlar(?:ı|ım|ımız|ın)\\s+diken\\s+diken', "Deyimin doğrusu 'tüyleri diken diken olmak/etmek'tir", "Deyimin doğrusu 'tüyleri diken diken olmak/etmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tüyleri diken diken',)),
    ('oa_id_eyup_sultan_sabri', 'style', 'eyüp\\s+sultan\\s+sabr[a-zçğıöşü]*', "Deyimin doğrusu 'Eyüp sabrı'dır (Hz", "Deyimin doğrusu 'Eyüp sabrı'dır (Hz. Eyüp'e atıfla). (Ömer Asım Aksoy – Dil Yanlışları)", ('Eyüp sabrı',)),
    ('oa_id_cepte_keklik', 'style', 'cepte\\s+keklik', "Deyimin doğrusu 'çantada keklik'tir", "Deyimin doğrusu 'çantada keklik'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('çantada keklik',)),
    ('oa_id_belini_egmek', 'style', 'belini\\s+(?:daha\\s+da\\s+|biraz\\s+daha\\s+)?eğ(?:en|di|iyor|er|mek|miş)[a-zçğıöşü]*', "Deyimin doğrusu 'belini bükmek'tir", "Deyimin doğrusu 'belini bükmek'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('belini bükmek',)),
    ('oa_id_saman_altinda_su_ara', 'style', 'saman\\s+altında\\s+su\\s+ara[a-zçğıöşü]*', "'Saman altında su aramak' bozuk deyimdir", "'Saman altında su aramak' bozuk deyimdir; 'öküz altında buzağı aramak' veya 'saman altından su yürütmek' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('öküz altında buzağı aramak', 'saman altından su yürütmek')),
    ('oa_id_eline_yuzune_bulastir', 'style', '(?:elimize\\s+yüzümüze|eline\\s+yüzüne|elime\\s+yüzüme|ele\\s+yüze)\\s+bulaştır[a-zçğıöşü]*', "Deyimin doğrusu 'yüzüne gözüne bulaştırmak'tır", "Deyimin doğrusu 'yüzüne gözüne bulaştırmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('yüzüne gözüne bulaştırmak',)),
    ('oa_id_sirt_cikmak', 'style', 'sırt\\s+çık(?:mak|ıyor|tı|mış|ar|an|ıp|arak)[a-zçğıöşü]*', "Deyimin doğrusu 'arka çıkmak'tır ('sırt çevirmek' ayrı deyimdir)", "Deyimin doğrusu 'arka çıkmak'tır ('sırt çevirmek' ayrı deyimdir). (Ömer Asım Aksoy – Dil Yanlışları)", ('arka çıkmak',)),
    ('oa_id_ne_sozcuk', 'style', 'ne\\s+sözcük(?=[,!?.])', "Kalıplaşmış deyim 'ne kelime' veya 'ne demek'tir", "Kalıplaşmış deyim 'ne kelime' veya 'ne demek'tir; 'ne sözcük' biçiminde değiştirilemez. (Ömer Asım Aksoy – Dil Yanlışları)", ('ne kelime', 'ne demek')),
    ('oa_id_yakasi_acilmadik_soru', 'style', 'yakası\\s+açılmadık\\s+(?:bir\\s+sürü\\s+)?(?:soru|sual)[a-zçğıöşü]*', "'Yakası açılmadık' deyimi yalnız açık saçık söz ve küfürler için…", "'Yakası açılmadık' deyimi yalnız açık saçık söz ve küfürler için kullanılır; 'soru' için kullanılmaz. (Ömer Asım Aksoy – Dil Yanlışları)", ('duyulmamış soru',)),
    ('oa_osm_mezbelelik', 'grammar', 'mezbeleli(?:k[a-zçğıöşü]*|ğ[a-zçğıöşü]*)', "'Mezbele' zaten 'çöplük' demektir", "'Mezbele' zaten 'çöplük' demektir; '-lik' ekiyle 'mezbelelik' demek yanlıştır. (Ömer Asım Aksoy – Dil Yanlışları)", ('mezbele', 'çöplük')),
    ('oa_osm_sayfiyelik', 'grammar', 'sayfiyelik[a-zçğıöşü]*', "'Sayfiye' zaten 'yazlık' demektir", "'Sayfiye' zaten 'yazlık' demektir; 'sayfiyelik' yerine 'sayfiye' veya 'yazlık' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('sayfiye', 'yazlık')),
    ('oa_osm_kardesane', 'grammar', 'kardeşane', "Türkçe köke Farsça '-ane' eki getirilmez", "Türkçe köke Farsça '-ane' eki getirilmez; 'kardeşane' yerine 'kardeşçe' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kardeşçe',)),
    ('oa_osm_inzivai', 'grammar', 'inziva(?:ı|ına|ında|ından)', "'İnziva' sözcüğünün iyelik çekimi 'inzivaı' değil, 'inzivası'dır…", "'İnziva' sözcüğünün iyelik çekimi 'inzivaı' değil, 'inzivası'dır ('inzivasına'). (Ömer Asım Aksoy – Dil Yanlışları)", ('inzivası', 'inzivasına')),
    ('oa_osm_serbestiyet', 'grammar', 'serbestiyet[a-zçğıöşü]*', "Farsça 'serbest' sözcüğüne Arapça '-iyet' eki getirilmez", "Farsça 'serbest' sözcüğüne Arapça '-iyet' eki getirilmez; doğrusu 'serbestlik' veya 'serbesti'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('serbestlik', 'serbesti')),
    ('oa_osm_tesneli', 'grammar', 'teşneli', "'Teşne' zaten 'çok istekli' anlamında sıfattır", "'Teşne' zaten 'çok istekli' anlamında sıfattır; ayrıca '-li' eki almaz. (Ömer Asım Aksoy – Dil Yanlışları)", ('teşne', 'istekli')),
    ('oa_osm_leyh', 'grammar', 'leyh(?:ine|inde|inden|e|i|im[a-zçğıöşü]*|in)?', "'Aleyh'in karşıtı 'leyh' değil, 'leh'tir ('lehine', 'lehinde')", "'Aleyh'in karşıtı 'leyh' değil, 'leh'tir ('lehine', 'lehinde'). (Ömer Asım Aksoy – Dil Yanlışları)", ('leh', 'lehine')),
    ('oa_osm_gayri_yabanci', 'grammar', 'gayr[ıi]\\s*(?:pratik|sosyal|rasyonel|güncel|estetik)', "Arapça 'gayri' ön eki Fransızca veya Türkçe sözcüklerle birleştir…", "Arapça 'gayri' ön eki Fransızca veya Türkçe sözcüklerle birleştirilmez (örn. 'uygulanabilir olmayan', 'akıl dışı', 'güncel olmayan'). (Ömer Asım Aksoy – Dil Yanlışları)", ()),
    ('oa_osm_ademi_bilgi', 'grammar', 'adem-?i\\s+bilgi', "Arapça 'adem' ile Türkçe 'bilgi' Farsça tamlama kuramaz", "Arapça 'adem' ile Türkçe 'bilgi' Farsça tamlama kuramaz; 'bilgisizlik' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('bilgisizlik', 'bilgisi bulunmama')),
    ('oa_osm_can_u_bas', 'grammar', 'can\\s+ü\\s+baş|can-?ı\\s+yürekten', "Türkçe sözcükle Farsça 'ü' veya tamlama '-ı' kullanılmaz", "Türkçe sözcükle Farsça 'ü' veya tamlama '-ı' kullanılmaz; 'can ve baş' / 'can ve yürekten' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('can ve baş', 'can ve yürekten', 'candan')),
    ('oa_osm_nam_i_hesabina', 'grammar', 'nam-?ı\\s+hesabına', "'Nam-ı hesabına' yanlıştır", "'Nam-ı hesabına' yanlıştır; doğrusu 'adına ve hesabına' (veya eski biçimiyle 'nam u hesabına')dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('adına ve hesabına', 'nam u hesabına')),
    ('oa_osm_sebeb_i_hikmet', 'grammar', 'sebeb-?i\\s+hikmet[a-zçğıöşü]*', "Tamlama gibi 'sebeb-i hikmet' yazmak yanlıştır", "Tamlama gibi 'sebeb-i hikmet' yazmak yanlıştır; doğrusu 'sebebü hikmet' (Türkçesi 'varlık nedeni')tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('varlık nedeni', 'sebebü hikmet')),
    ('oa_osm_vucud_i_hikmet', 'grammar', 'vücud-?[ıi]\\s+hikmet[a-zçğıöşü]*', 'Kalıp ters söylenmiştir', "Kalıp ters söylenmiştir; doğrusu 'hikmet-i vücut' (Türkçesi 'varlık nedeni')tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('hikmet-i vücut', 'varlık nedeni')),
    ('oa_osm_idame_ettirmek', 'grammar', 'idame\\s+ettir[a-zçğıöşü]*', "'İdame' zaten 'devam ettirmek' demektir", "'İdame' zaten 'devam ettirmek' demektir; 'idame ettirmek' değil 'idame etmek' veya 'sürdürmek' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('idame etmek', 'sürdürmek')),
    ('oa_osm_ihsas_ettirmek', 'grammar', 'ihsas\\s+ettir[a-zçğıöşü]*', "'İhsas' zaten 'hissettirmek, sezdirmek' demektir", "'İhsas' zaten 'hissettirmek, sezdirmek' demektir; 'ihsas ettirmek' değil 'ihsas etmek' veya 'sezdirmek' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ihsas etmek', 'sezdirmek')),
    ('oa_osm_tesekkul_ettirmek', 'grammar', 'teşekkül\\s+ettir[a-zçğıöşü]*', "'Teşekkül' oluşmak demektir", "'Teşekkül' oluşmak demektir; geçişli biçimi 'teşekkül ettirmek' değil 'teşkil etmek' veya 'oluşturmak'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('teşkil etmek', 'oluşturmak')),
    ('oa_osm_tatmin_duymak', 'style', 'tatmin\\s+duy[a-zçğıöşü]*', "'Tatmin duymak' yanlıştır", "'Tatmin duymak' yanlıştır; 'tatmin olmak' veya 'doyum duymak' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('tatmin olmak', 'doyum duymak')),
    ('oa_osm_seb_i_aruz', 'grammar', 'şeb-?i\\s+aruz', "Mevlana'nın anma gecesi 'aruz' (ölçü) değil 'arus' (gelin) sözcüğ…", "Mevlana'nın anma gecesi 'aruz' (ölçü) değil 'arus' (gelin) sözcüğünden gelir: 'Şeb-i Arus'. (Ömer Asım Aksoy – Dil Yanlışları)", ('Şeb-i Arus',)),
    ('oa_osm_isari_rey', 'grammar', "iş['’]ar[iî]\\s+(?:rey|oy)[a-zçğıöşü]*", "El kaldırarak yapılan oylama 'iş'ar'dan (bildirme) değil 'işaret'…", "El kaldırarak yapılan oylama 'iş'ar'dan (bildirme) değil 'işaret'ten gelir: 'işari oy / işari rey'. (Ömer Asım Aksoy – Dil Yanlışları)", ('işari oy', 'işari rey')),
    ('oa_osm_seni_cinayet', 'grammar', "şen['’]i\\s+(?:cinayet|suç|olay|saldırı|fiil)", "'Çok kötü, alçakça' anlamındaki sözcük 'şen'i' değil, 'şeni'dir", "'Çok kötü, alçakça' anlamındaki sözcük 'şen'i' değil, 'şeni'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('şeni',)),
    ('oa_osm_tevkif_kalmak', 'style', 'tevkif\\s+kal[a-zçğıöşü]*', "'Tevkif' tutuklama, 'mevkuf' tutuklu demektir", "'Tevkif' tutuklama, 'mevkuf' tutuklu demektir; 'tevkif kalmak' yerine 'tutuklu kalmak' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tutuklu kalmak', 'mevkuf kalmak')),
    ('oa_osm_zayiine', 'grammar', 'zayiine', "'Zayi' kaybolan, 'ziya' kaybolma demektir", "'Zayi' kaybolan, 'ziya' kaybolma demektir; 'haklarının zayiine' yerine 'haklarının ziyaına' (veya 'yitmesine') denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ziyaına', 'yitmesine')),
    ('oa_osm_mumkunu_var_mi', 'grammar', 'mümkünü\\s+(?:var|yok)|mümkün\\s+nispetinde', "'Mümkün' sıfattır", "'Mümkün' sıfattır; ad gerektiren yerde 'mümkünü var mı / mümkün nispetinde' değil 'imkânı var mı / imkân nispetinde' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('imkânı var', 'imkânı yok', 'imkân nispetinde')),
    ('oa_osm_sayani_hayretle', 'grammar', 'şayan-?ı\\s+hayretle', "'Şayan-ı hayret' (hayrete değer) sözüne '-le' eklenmez", "'Şayan-ı hayret' (hayrete değer) sözüne '-le' eklenmez; 'hayretle' veya 'şaşkınlıkla' denmelidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('hayretle', 'şaşkınlıkla')),
    ('oa_osm_icrayi_faaliyet_gostermek', 'pleonasm', 'icra-?y[ıi]\\s+faaliyet\\s+göster[a-zçğıöşü]*', "'İcrayı faaliyet göstermek' yanlıştır", "'İcrayı faaliyet göstermek' yanlıştır; yalnızca 'faaliyet göstermek' yeterlidir. (Ömer Asım Aksoy – Dil Yanlışları)", ('faaliyet göstermek',)),
    ('oa_osm_tebaasina_gecmek', 'style', 'tebaasına\\s+(?:geç|alın)[a-zçğıöşü]*', "'Tebaa' uyruklar demektir", "'Tebaa' uyruklar demektir; 'yurttaşlık' anlamında 'tebaasına' değil 'tabiiyetine' (veya 'uyruğuna/yurttaşlığına') denir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tabiiyetine geçmek', 'uyruğuna geçmek')),
    ('oa_osm_ceza_mahkemeleri_usulu', 'grammar', 'ceza\\s+mahkemeleri\\s+usulü', "Yasanın doğru adı 'Ceza Mahkemeleri Usulü' değil, 'Ceza Muhakemel…", "Yasanın doğru adı 'Ceza Mahkemeleri Usulü' değil, 'Ceza Muhakemeleri Usulü'dür ('muhakeme' = yargılama). (Ömer Asım Aksoy – Dil Yanlışları)", ('Ceza Muhakemeleri Usulü',)),
    ('oa_osm_hukuk_usulu_muhakemeleri', 'grammar', 'hukuk\\s+usulü\\s+muhakemeleri', "Doğru adlandırma 'Hukuk Muhakemeleri Usulü'dür", "Doğru adlandırma 'Hukuk Muhakemeleri Usulü'dür. (Ömer Asım Aksoy – Dil Yanlışları)", ('Hukuk Muhakemeleri Usulü',)),
    ('oa_osm_mali_portre', 'grammar', 'mali\\s+portre[a-zçğıöşü]*', "'Portre' insan resmidir", "'Portre' insan resmidir; işin kapsamı/boyutu anlamında 'mali portre' değil 'mali porte' (veya 'mali boyut') kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('mali porte', 'mali boyut')),
    ('oa_osm_kayyum', 'grammar', 'kayyum[a-zçğıöşü]*', "TDK'ye göre bir malı yönetmek üzere atanan görevlinin adı 'kayyum…", "TDK'ye göre bir malı yönetmek üzere atanan görevlinin adı 'kayyum' değil, 'kayyım'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('kayyım',)),
    ('oa_osm_hayal_sukutu', 'grammar', 'hayal\\s+sükut[a-zçğıöşü]*', "'Sükût' susma, 'sukut' düşme demektir", "'Sükût' susma, 'sukut' düşme demektir; doğrusu 'hayal kırıklığı' (veya 'hayal sukutu')dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('hayal sukutu', 'hayal kırıklığı')),
    ('oa_osm_hesabiyla', 'grammar', '(?:olması|bulunması|yapması|etmesi)\\s+hesabıyla', "'Dolayısıyla' anlamındaki sözcük 'hesabıyla' değil, 'hasebiyle'dir", "'Dolayısıyla' anlamındaki sözcük 'hesabıyla' değil, 'hasebiyle'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('hasebiyle', 'dolayısıyla')),
    ('oa_osm_cam_muhafaza', 'grammar', '(?:cam|ahşap|demir|metal|koruyucu|özel)\\s+muhafaza\\s+içinde', "'Muhafaza' koruma işi, 'mahfaza' ise koruyucu kap demektir ('cam…", "'Muhafaza' koruma işi, 'mahfaza' ise koruyucu kap demektir ('cam mahfaza içinde'). (Ömer Asım Aksoy – Dil Yanlışları)", ('mahfaza içinde',)),
    ('oa_osm_mumanat', 'grammar', 'm[uü]manat', "Doğru yazımı 'mümanaat'tır (Türkçesi 'engel olma')", "Doğru yazımı 'mümanaat'tır (Türkçesi 'engel olma'). (Ömer Asım Aksoy – Dil Yanlışları)", ('mümanaat', 'engel olma')),
    ('oa_osm_mudana', 'grammar', 'müdana', "'Müdana' yanlış bir söyleyiş/yazımdır", "'Müdana' yanlış bir söyleyiş/yazımdır; 'yüze gülme, hoş görünme' için 'müdara', 'dalkavukluk' için 'müdahene' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('müdara', 'müdahene')),
    ('oa_osm_ankasdan', 'grammar', 'ankasdan', "Doğrusu 'ankasdın' veya 'kasten'dir", "Doğrusu 'ankasdın' veya 'kasten'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('ankasdın', 'kasten')),
    ('oa_osm_ittihaf', 'grammar', 'ittihaf[a-zçğıöşü]*', "'Armağan etme' anlamındaki sözcük 'ittihaf' değil, tek 't' ile 'i…", "'Armağan etme' anlamındaki sözcük 'ittihaf' değil, tek 't' ile 'ithaf'tır. (Ömer Asım Aksoy – Dil Yanlışları)", ('ithaf',)),
    ('oa_osm_zebunkes', 'grammar', 'zebun-?keş[a-zçğıöşü]*', "'Güçsüzü ezen' anlamındaki sözcük 'zebunkeş' değil, 'zebunküş'tür", "'Güçsüzü ezen' anlamındaki sözcük 'zebunkeş' değil, 'zebunküş'tür. (Ömer Asım Aksoy – Dil Yanlışları)", ('zebunküş',)),
    ('oa_osm_yeddi_emin', 'grammar', 'yeddi\\s*emin[a-zçğıöşü]*', "TDK'ye göre 'yeddi emin / yeddiemin' değil, tek 'd' ile bitişik '…", "TDK'ye göre 'yeddi emin / yeddiemin' değil, tek 'd' ile bitişik 'yediemin' yazılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('yediemin',)),
    ('oa_osm_reyulayn', 'grammar', 'reyülayn', "'Kendi gözüyle görerek' anlamındaki sözün doğrusu 'reyülayn' deği…", "'Kendi gözüyle görerek' anlamındaki sözün doğrusu 'reyülayn' değil, 're'yelayn'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ("re'yelayn",)),
    ('oa_osm_bilzarure', 'grammar', 'bilzarure', "Doğru yazımı 'bizzarure'dir (Türkçesi 'zorunlu olarak')", "Doğru yazımı 'bizzarure'dir (Türkçesi 'zorunlu olarak'). (Ömer Asım Aksoy – Dil Yanlışları)", ('bizzarure', 'zorunlu olarak')),
    ('oa_osm_kuvvayi_milliye', 'grammar', 'kuvvayı\\s+milliye', "TDK'ye göre 'kuvvet'in çoğulu tek 'v' ile yazılır: 'Kuvayımilliye'", "TDK'ye göre 'kuvvet'in çoğulu tek 'v' ile yazılır: 'Kuvayımilliye'. (Ömer Asım Aksoy – Dil Yanlışları)", ('Kuvayımilliye',)),
    ('oa_osm_tafzih', 'grammar', 'tafzih[a-zçğıöşü]*', "Doğrusu 'tafzih' değil, 'tavzih' (Türkçesi 'açıklama')dır", "Doğrusu 'tafzih' değil, 'tavzih' (Türkçesi 'açıklama')dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('tavzih', 'açıklama')),
    ('oa_osm_tasviye', 'grammar', 'tasviye[a-zçğıöşü]*', "'Temizleme, ayıklama' anlamındaki sözcük 'tasviye' değil, 'tasfiy…", "'Temizleme, ayıklama' anlamındaki sözcük 'tasviye' değil, 'tasfiye'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tasfiye',)),
    ('oa_osm_musadire', 'grammar', 'müsadire[a-zçğıöşü]*', "'Müsadire' yanlıştır", "'Müsadire' yanlıştır; el koyan kişi için 'müsadir', el koyma işlemi için 'müsadere' kullanılır. (Ömer Asım Aksoy – Dil Yanlışları)", ('müsadir', 'müsadere')),
    ('oa_osm_mutevanip', 'grammar', 'mütevanip', "Doğrusu 'mütevanip' değil, 'mütenavip' (Türkçesi 'seçenekli')dir", "Doğrusu 'mütevanip' değil, 'mütenavip' (Türkçesi 'seçenekli')dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('mütenavip', 'seçenekli')),
    ('oa_osm_hakaret_hamiz', 'grammar', 'hakaret\\s+hamiz', "Doğru yazımı bitişik ve 'h'siz olarak 'hakaretamiz'dir", "Doğru yazımı bitişik ve 'h'siz olarak 'hakaretamiz'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('hakaretamiz',)),
    ('oa_osm_mafiyet_muhafiyet', 'grammar', '(?:mafiyet|muhafiyet)[a-zçğıöşü]*', "Doğru yazımı 'muafiyet'tir (Türkçesi 'bağışıklık')", "Doğru yazımı 'muafiyet'tir (Türkçesi 'bağışıklık'). (Ömer Asım Aksoy – Dil Yanlışları)", ('muafiyet', 'bağışıklık')),
    ('oa_osm_teship', 'grammar', 'teship[a-zçğıöşü]*', "Altınla süsleme sanatının adı 'teship' değil, 'tezhip'tir", "Altınla süsleme sanatının adı 'teship' değil, 'tezhip'tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('tezhip',)),
    ('oa_osm_meczeden', 'grammar', 'mecze[dt][a-zçğıöşü]*', "Doğru yazımı 'meczetmek' değil, 'mezcetmek'tir (Türkçesi 'karıştı…", "Doğru yazımı 'meczetmek' değil, 'mezcetmek'tir (Türkçesi 'karıştırmak, kaynaştırmak'). (Ömer Asım Aksoy – Dil Yanlışları)", ('mezcetmek', 'karıştırmak')),
    ('oa_osm_sim_i_zer', 'grammar', 'sim-?i\\s+zer[a-zçğıöşü]*', "'Gümüş ve altın' anlamındaki kalıp 'sim-i zer' değil, 'sim ü zer'dir", "'Gümüş ve altın' anlamındaki kalıp 'sim-i zer' değil, 'sim ü zer'dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('sim ü zer',)),
    ('oa_osm_taksidi', 'grammar', 'taksid(?:i|in|e)[a-zçğıöşü]*', "TDK'ye göre 'taksit' sözcüğünün sonundaki 't' yumuşamaz: 'taksiti…", "TDK'ye göre 'taksit' sözcüğünün sonundaki 't' yumuşamaz: 'taksiti', 'taksitin', 'taksite'. (Ömer Asım Aksoy – Dil Yanlışları)", ('taksiti', 'taksitin', 'taksite')),
    ('oa_osm_tereddub', 'grammar', 'tereddü[bp][a-zçğıöşü]*', "'Üzerine düşme, gerekme' anlamındaki sözcük 'tereddüp/tereddüb' d…", "'Üzerine düşme, gerekme' anlamındaki sözcük 'tereddüp/tereddüb' değil, 'terettüp'tür ('tereddüt' = duraksama). (Ömer Asım Aksoy – Dil Yanlışları)", ('terettüp',)),
    ('oa_osm_mahfi', 'grammar', 'mahfı(?:na|nı|ndan|nda|yla)?', "'Yok olma' anlamındaki sözcüğün çekimi 'mahfı' değil, 'mahvı'dır", "'Yok olma' anlamındaki sözcüğün çekimi 'mahfı' değil, 'mahvı'dır. (Ömer Asım Aksoy – Dil Yanlışları)", ('mahvı',)),
    ('oa_osm_mukabele_i_bilmisil', 'grammar', 'mukabele-?i\\s+bilmisil[a-zçğıöşü]*', "TDK'ye göre doğrusu 'mukabele-i bilmisil' değil, 'mukabelebilmisi…", "TDK'ye göre doğrusu 'mukabele-i bilmisil' değil, 'mukabelebilmisil' (Türkçesi 'karşılık verme, misilleme')dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('mukabelebilmisil', 'misilleme')),
    ('oa_osm_lazimi_gayri_mufail', 'grammar', 'lazım-?ı\\s+gayr-?[ıi]\\s+m[uü]fail[a-zçğıöşü]*', "Kalıbın doğrusu 'lazım-ı gayr-ı müfarik' (Türkçesi 'ayrılmaz gere…", "Kalıbın doğrusu 'lazım-ı gayr-ı müfarik' (Türkçesi 'ayrılmaz gerek')tir. (Ömer Asım Aksoy – Dil Yanlışları)", ('lazım-ı gayr-ı müfarik', 'ayrılmaz gerek')),
    ('oa_osm_mudure', 'grammar', 'müdüre(?:si|ler|leri|ye|yi|nin|m|miz|\\s+hanım)', "'Müdür' sözcüğüne '-e' dişilik eki getirilerek 'müdüresi/müdüre h…", "'Müdür' sözcüğüne '-e' dişilik eki getirilerek 'müdüresi/müdüre hanım' denmez; doğrusu 'müdür' (veya 'müdire')dir. (Ömer Asım Aksoy – Dil Yanlışları)", ('müdür', 'müdire')),
    ('oa_osm_mudire_hanim', 'pleonasm', 'müdire\\s+hanım[a-zçğıöşü]*', "'Müdire' zaten kadın yönetici demektir", "'Müdire' zaten kadın yönetici demektir; yanında ayrıca 'hanım' kullanmak gereksiz yinelemedir ('müdür hanım' veya 'müdire'). (Ömer Asım Aksoy – Dil Yanlışları)", ('müdür hanım', 'müdire')),
    ('oa_osm_zannedersem', 'style', 'zannedersem', "Koşul anlamı yoksa 'zannedersem' yerine 'zannederim' veya 'sanırı…", "Koşul anlamı yoksa 'zannedersem' yerine 'zannederim' veya 'sanırım' kullanılmalıdır. (Ömer Asım Aksoy – Dil Yanlışları)", ('zannederim', 'sanırım')),
)

COMPILED_DY_CASE_RULES = _compile_static_rules(DIL_YARESI_CASE_RULES)
COMPILED_DY_WORD_RULES = _compile_static_rules(DIL_YARESI_RULES)
COMPILED_AKSOY_RULES = _compile_static_rules(AKSOY_RULES)


# ===========================================================================
# 6. Dynamic, Punctuation & Typography Patterns
# ===========================================================================

# Dynamic '-yor olacağım/olacağız/olacak/...' future-continuous calque detector.
RE_FUTURE_CONT = re.compile(
    WORD_BOUND_L
    + r"((?:(?:takip|kontrol)\s+)?[a-zçğıöşüâîû]+yor)\s+"
    + r"(olacağım|olacağız|olacaksın|olacaksınız|olacaklar|olacak)"
    + WORD_BOUND_R,
    re.UNICODE,
)

# Duplicate word detector (case-insensitive via TR_LOWER_TABLE, Unicode-aware).
RE_DUP_WORD = re.compile(
    WORD_BOUND_L + r"([a-zçğıöşüâîû]{2,})\s+\1" + WORD_BOUND_R,
    re.UNICODE,
)

# --- Turkish -de/-da / de/da / te/ta rules & guards ---
_APOS_CHARS = ("'", "\u2019", "\u2018")
_VOICELESS_STR = "fstkçşhp"

# Whole words and true base noun stems ending in -de/-da/-te/-ta that legitimately take
# locative -de/-da/-te/-ta (so 'caddede', 'maddede', 'odada', 'ortada', 'üniversitede' are safe).
_DEDA_DOUBLE_WHOLE_EXCL = frozenset({
    "dede", "dada", "büyükdede", "karadede", "aydede", "stada", "ötede",
})
_LOC_DEDA_BASE_STEMS = frozenset({
    # -de
    "abide", "akide", "arbede", "belde", "bide", "cadde", "dide", "efende", "elvede",
    "gövde", "güzide", "ifade", "iğde", "irade", "kaide", "kaside", "madde", "mide",
    "müjde", "müsaade", "perde", "pide", "sade", "bade", "vade", "vadede", "zade",
    "alelade", "alelâde",
    # -da
    "ada", "ajanda", "anakonda", "bada", "dava", "dâvâ", "elveda", "fayda", "gıda",
    "iddia", "konda", "moda", "müdafaa", "oda", "sada", "seda", "sevda", "veda",
    # -te
    "acente", "aktivite", "beste", "çete", "çifte", "dekolte", "deste", "gazete",
    "kalite", "kapasite", "komite", "köfte", "liste", "nükte", "otorite", "realite",
    "reçete", "ünite", "üniversite",
    # -ta
    "balata", "balta", "cunta", "çanta", "hafta", "harita", "hasta", "kıta", "kota",
    "lokanta", "nota", "pafta", "pasta", "pata", "posta", "rota", "salata", "sigorta",
    "tahta", "usta", "yumurta", "orta",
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
_MERGED_BAGLAC_COND_EXCL = frozenset({
    "aksede", "bahsede", "hapsede", "hissede", "lisede", "masada", "piyasada",
    "yasada", "kasada", "tasada", "arsada", "bursada", "insanda", "sada", "sanda",
    "sende", "köşede", "kösede", "kasede", "mesada", "büsede", "nefsede",
})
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
RE_KI_CORRELATIVE_BEFORE = re.compile(r"\b(?:öyle\s+(?:bir\s+)?|o\s+kadar\s+|ne\s+kadar\s+)$", re.IGNORECASE)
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
_KI_LOC_AYRI_EXCL = _LOC_DEDA_BASE_STEMS | frozenset({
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
_MERGED_KI_VERB_EXCL = frozenset({"dımışki", "haseki", "imsaki", "mademki", "oysaki", "meğerki"})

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

# --- Nispet eki (-î) vs. belirtme/iyelik (-i) context-aware disambiguation (TDK) ---
_NISPET_DERIVED_RE = re.compile(
    WORD_BOUND_L
    + r"(milli(?:lik|liği|liğ[ei]|leş[a-zçğıöşü]*)|resmi(?:lik|liği|liğ[ei]|leş[a-zçğıöşü]*)|ilmi(?:lik|liği|liğ[ei]))"
    + WORD_BOUND_R,
    re.UNICODE,
)
_NISPET_VE_TAIL = (
    r"|ve[ \t]+(?:özel|teknik|fenn[iî]|din[iî]|mill[iî]|resm[iî]|asker[iî]|edeb[iî]|tarih[iî]|"
    r"fikr[iî]|siyas[iî]|hukuk[iî]|madd[iî]|manev[iî]|ahlak[iî]|sına[iî]|iktisad[iî]|ticar[iî]|"
    r"idar[iî]|kültürel|sosyal|pratik|teorik|bilimsel|felsef[iî]|sivil)"
)
_NISPET_COLLOCATIONS = {
    "resmi": (
        "resmî",
        r"(?:gazete|tatil|kurum|kuruluş|makam|daire|belge|evrak|yazı|açıklama|bilgi|veri|"
        r"rakam|sayı|sonuç|kaynak|dil|ziyaret|tören|görüşme|temas|toplantı|anlaşma|sözleşme|"
        r"karar|işlem|başvuru|kayıt|izin|görev|yetki|sıfat|kıyafet|üniforma|nikâh|nikah|"
        r"web|site|hesap|duyuru|tebligat|bildirim|rapor|bülten|para|kur\b|açılış|temsilci|"
        r"kanal|yayın|mecra|ifade|olarak\b|biçimde\b|şekilde\b|nitelik" + _NISPET_VE_TAIL + r")",
        r"(?:duvardaki|vesikalık|kendi|çocukluk|mezuniyet|aile|kimlik)\s+$",
    ),
    "milli": (
        "millî",
        r"(?:eğitim|savunma|takım|bayram|egemenlik|mücadele|park|piyango|kütüphane|marş|"
        r"gelir|güvenlik|irade|birlik|kimlik|kültür|ekonomi|spor|oyuncu|forma|sınır|servet|"
        r"değer|şuur|bilinç|tarih|marif|meclis|sanayi|dava|hedef|menfaat|çıkar|politika" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "dini": (
        "dinî",
        r"(?:bayram|gün\b|tören|inanç|eğitim|bilgi|kural|vecibe|hüküm|hükümler|metin|kitap|"
        r"eser|değer|yapı|lider|nikâh|nikah|motif|sembol|duygu|müzik|hayat|konu|mesele|"
        r"özgürlük|kaynak|alan|kurum|merkez|faaliyet|görev|sorumluluk|baskı|ayrımcılık|"
        r"kimlik|topluluk|grup|cemaat|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:islam|hristiyanlık|yahudilik|budizm|hinduizm|müslümanlık|semavi|hak)\s+$",
    ),
    "askeri": (
        "askerî",
        r"(?:üs\b|üss|birlik|araç|harekât|harekat|operasyon|okul|lise|akademi|hastane|"
        r"mahkeme|yargı|darbe|yönetim|rejim|bütçe|harcama|güç|yardım|destek|tatbikat|"
        r"disiplin|tören|üniforma|kıyafet|tesis|bölge|alan|güvenlik|istihbarat|strateji|"
        r"teknoloji|sanayi|personel|görev|hizmet|arşiv|kaynak|müdahale|varlık|kuvvet|"
        r"heyet|ataşe|cezaevi|kışla|liman|uçak|gemi|helikopter|mühimmat|teçhizat|lojistik|"
        r"eğitim|faaliyet|iş\s+birliği|işbirliği|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:türk|rus|alman|amerikan|ingiliz|fransız|yunan|iran|çin|israil|devletin|ordunun|düşman)\s+$",
    ),
    "ilmi": (
        "ilmî",
        r"(?:çalışma|araştırma|makale|eser|yayın|dergi|toplantı|kurul|heyet|veri|bilgi|"
        r"yöntem|metot|yaklaşım|düşünce|görüş|kanıt|değer|tartışma|çevre|dernek|faaliyet|"
        r"derece|unvan|ünvan|birikim|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:fizik|kimya|matematik|tıp|hukuk|tarih|edebiyat|sanat|fıkıh|kelam|hadis|tefsir|tasavvuf|yıldız|gök)\s+$",
    ),
    "tarihi": (
        "tarihî",
        r"(?:eser|bina|yapı|alan|kent|şehir|önem|olay|anı\b|değer|dönem|kişilik|kök|"
        r"geçmiş|süreç|anıt|köprü|cami|medrese|han\b|hamam|konak|sur\b|mekân|mekan|yer\b|"
        r"merkez|doku|miras|belge|kayıt|gün\b|an\b|karar|zafer|başarı|rekor|fırsat|dönüm|"
        r"adım|söz\b|konuşma|sefer|şahsiyet|kimlik|özellik|zenginlik|turizm|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:türk|dünya|osmanlı|islam|cumhuriyet|sanat|bilim|edebiyat|müzik|spor|sinema|tiyatro|hukuk|iktisat|siyaset|mimarlık|tıp|doğum|ölüm|başlangıç|bitiş|teslim|yayın|kuruluş|son|son\s+kullanma)\s+$",
    ),
    "fikri": (
        "fikrî",
        r"(?:mülkiyet|hak\b|haklar|eser|ürün|yapı|çalışma|birikim|altyapı|temel|tartışma|"
        r"mücadele|özgürlük|hayat|gelişim|takip|açıdan\b|olarak\b|ve\s+sına[iî])",
        r"(?:iyi\s+bir|kötü\s+bir|yeni\s+bir|böyle\s+bir|kendi|onun|benim|senin)\s+$",
    ),
    "edebi": (
        "edebî",
        r"(?:eser|metin|tür\b|sanat|değer|dil\b|kişilik|akım|dönem|ürün|çevre|hayat|"
        r"miras|anlatım|üslup|nitelik|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "hukuki": (
        "hukukî",
        r"(?:süreç|durum|sonuç|sorun|destek|yardım|danışmanlık|işlem|düzenleme|zemin|"
        r"dayanak|gerekçe|metin|çerçeve|sorumluluk|yükümlülük|hak\b|haklar|yol\b|"
        r"mücadele|nitelik|geçerlilik|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "siyasi": (
        "siyasî",
        r"(?:parti|lider|iktidar|güç|yapı|sistem|rejim|düzen|kriz|gerilim|karar|irade|"
        r"süreç|tarih|hayat|faaliyet|görüş|düşünce|hareket|tutum|destek|baskı|etki|"
        r"sonuç|alan|çevre|aktör|kimlik|coğrafya|amaç|hedef|ortam|iklim|istikrar|"
        r"açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "akli": (
        "aklî",
        r"(?:denge|meleke|sağlık|yeti|durum|güç|yetersizlik|engel|muhasebe|süreç|"
        r"çaba|yöntem|kanıt|delil|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "nakli": (
        "naklî",
        r"(?:ilim|ilimler|delil|bilgi|rivayet|kaynak|yöntem|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:organ|para|hasta\w*|veri\w*|eşya\w*|yolcu|asker|yük|kargo|göçmen)\s+$",
    ),
    "şahsi": (
        "şahsî",
        r"(?:görüş|fikir|hayat|bilgi|veri|çıkar|menfaat|mesele|sorun|eşya|hak\b|"
        r"mal\b|mülk|ilişki|karar|tercih|düşünce|hesap|araç|kimlik|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "asli": (
        "aslî",
        r"(?:görev|unsur|nitelik|kaynak|konu|kural|şart|hak\b|sorumluluk|iş\b|hedef|"
        r"amaç|parça|kısım|üye|kadro|faaliyet|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "zihni": (
        "zihnî",
        r"(?:gelişim|faaliyet|süreç|yorgunluk|engel|yetersizlik|kapasite|yapı|çaba|"
        r"hazırlık|beceri|durum|sağlık|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:onun|benim|senin|bizim|sizin|onların|kendi|insanın|çocuğun|hastanın)\s+$",
    ),
    "bedeni": (
        "bedenî",
        r"(?:gelişim|güç|ceza|çaba|yorgunluk|engel|yetersizlik|sağlık|bakım|ihtiyaç|"
        r"hazırlık|hareket|temas|acı|eğitim|iş\b|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:onun|benim|senin|bizim|sizin|onların|kendi|insanın|çocuğun|hastanın)\s+$",
    ),
    "ferdi": (
        "ferdî",
        r"(?:hak\b|haklar|özgürlük|sorumluluk|başarı|çaba|tercih|gelişim|spor|"
        r"çıkar|menfaat|hayat|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:ailenin|grubun|toplumun|takımın|cemaatin|ülkenin)\s+$",
    ),
    "şeri": (
        "şerî",
        r"(?:hüküm|hükümler|kural|esas|delil|mahkeme|yargı|hukuk|izin|şart|nikâh|nikah|"
        r"ceza|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "örfi": (
        "örfî",
        r"(?:idare|hukuk|kural|uygulama|ceza|yönetim|mahkeme|kanun|âdet|adet|"
        r"açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "ahlaki": (
        "ahlakî",
        r"(?:değer|kural|sorumluluk|ilke|norm|sorun|görev|boyut|yükümlülük|duruş|"
        r"çöküş|yozlaşma|eğitim|ölçü|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "vicdani": (
        "vicdanî",
        r"(?:kanaat|sorumluluk|hesap|rahatlık|azap|red\b|ret\b|duygu|ölçü|boyut|"
        r"görev|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "maddi": (
        "maddî",
        r"(?:hasar|zarar|kaynak|destek|yardım|imkân|imkan|durum|sıkıntı|zorluk|"
        r"kayıp|külfet|yük\b|ceza|tazminat|menfaat|çıkar|değer|varlık|kazanç|getiri|"
        r"katkı|ödül|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "manevi": (
        "manevî",
        r"(?:değer|zarar|tazminat|destek|yardım|miras|huzur|güç|duygu|dünya|hayat|"
        r"gelişim|eğitim|sorumluluk|yükümlülük|tatmin|kazanç|baskı|şiddet|boşluk|"
        r"açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "ticari": (
        "ticarî",
        r"(?:faaliyet|ilişki|anlaşma|sözleşme|işlem|amaç|hedef|kazanç|getiri|kâr|kar\b|"
        r"zarar|risk|başarı|hayat|dünya|merkez|alan|bölge|araç|gemi|uçuş|marka|sır\b|"
        r"unvan|ünvan|defter|kayıt|mahkeme|dava|hukuk|iş\b|ortak|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "idari": (
        "idarî",
        r"(?:işlem|karar|yapı|sistem|düzen|birim|bölüm|merkez|kadro|personel|görev|"
        r"yetki|sorumluluk|süreç|soruşturma|yargı|mahkeme|dava|ceza|yaptırım|izin|"
        r"bina|bölge|sınır|reform|müdahale|kriz|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "iktisadi": (
        "iktisadî",
        r"(?:faaliyet|gelişme|büyüme|kriz|sorun|durum|sistem|düzen|yapı|politika|güç|"
        r"bağımsızlık|ilişki|hayat|tarih|düşünce|teori|model|kalkınma|çıkar|menfaat|"
        r"açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "mali": (
        "malî",
        r"(?:durum|kriz|sorun|destek|yardım|kaynak|yapı|sistem|politika|yıl\b|dönem|"
        r"tablo|rapor|denetim|yükümlülük|sorumluluk|disiplin|istikrar|bağımsızlık|"
        r"güç|imkân|imkan|yük\b|külfet|hak\b|işlem|müşavir|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "sınai": (
        "sınaî",
        r"(?:mülkiyet|hak\b|haklar|tesis|üretim|ürün|gelişme|faaliyet|bölge|alan|"
        r"yatırım|kapasite|güç|yapı|devrim|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "hayati": (
        "hayatî",
        r"(?:önem|mesele|sorun|konu|karar|risk|tehlike|rol\b|fonksiyon|organ|ihtiyaç|"
        r"görev|değer|adım|müdahale|bilgi|veri|kaynak|alan|zorunluluk|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "ciddi": (
        "ciddî",
        r"(?:sorun|tehlike|risk|hata|hasar|zarar|kriz|sıkıntı|sonuç|durum|değişiklik|"
        r"gelişme|çaba|çalışma|katkı|fark\b|artış|düşüş|kayıp|yaralanma|hastalık|etki|"
        r"eleştiri|uyarı|tepki|adım|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "fiili": (
        "fiilî",
        r"(?:durum|uygulama|kontrol|işgal|engel|destek|katılım|katkı|müdahale|ortaklık|"
        r"birliktelik|ayrılık|sınır|güç|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "kanuni": (
        "kanunî",
        r"(?:hak\b|haklar|süre\b|zorunluluk|yükümlülük|sorumluluk|temsilci|mirasçı|"
        r"dayanak|zemin|çerçeve|sınır|şart|düzenleme|işlem|yol\b|yetki|görev|faiz|"
        r"engel|izin|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "külli": (
        "küllî",
        r"(?:irade|zarar|hasar|çözüm|değişim|hata|miktar|sayı|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "kısmi": (
        "kısmî",
        r"(?:çözüm|başarı|uygulama|değişiklik|artış|düşüş|iyileşme|sonuç|kabul|ret\b|"
        r"felç|zamanlı|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "mahalli": (
        "mahallî",
        r"(?:idare|seçim|yönetim|meclis|basın|kültür|âdet|adet|gelenek|halk|özellik|"
        r"birim|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "merkezi": (
        "merkezî",
        r"(?:yönetim|sistem|yapı|hükûmet|hükümet|otorite|karar|planlama|denetim|"
        r"ısıtma|konum|rol\b|yer\b|birim|kurum|idare|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:şehir|ilçe|alışveriş|sağlık|kültür|kriz|veri|çağrı|spor|bilim|araştırma|eğitim|hizmet|kontrol|üretim|yönetim|ticaret|iş)\s+$",
    ),
    "umumi": (
        "umumî",
        r"(?:tuvalet|efkâr|efkar|hayat|ahlak|sağlık|menfaat|kural|durum|görüş|af\b|"
        r"açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "hususi": (
        "hususî",
        r"(?:idare|hayat|iş\b|mesele|konu|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "sıhhi": (
        "sıhhî",
        r"(?:tesisat|yardım|malzeme|durum|şart|koşul|hizmet|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "tıbbi": (
        "tıbbî",
        r"(?:müdahale|destek|yardım|cihaz|malzeme|atık|bilgi|veri|rapor|tetkik|muayene|"
        r"tedavi|hata|ihmal|amaç|gerekçe|neden|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "fiziki": (
        "fizikî",
        r"(?:yapı|durum|şart|koşul|alan|ortam|mekân|mekan|engel|sınır|temas|güç|"
        r"şiddet|zarar|hasar|saldırı|görünüm|özellik|gelişim|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "ruhi": (
        "ruhî",
        r"(?:durum|sıkıntı|bunalım|çöküntü|sağlık|hastalık|sorun|gelişim|denge|yapı|"
        r"bozukluk|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        None,
    ),
    "hissi": (
        "hissî",
        r"(?:bağ\b|yaklaşım|tepki|karar|davranış|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:yalnızlık|suçluluk|güven|korku|üzüntü|sevinç|gurur|aidiyet|sorumluluk|eksiklik)\s+$",
    ),
    "hayali": (
        "hayalî",
        r"(?:dünya|kahraman|karakter|hikâye|hikaye|ihracat|fatura|kişi|varlık|ülke|"
        r"yer\b|arkadaş|düşman|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:onun|benim|senin|bizim|sizin|onların|kendi|çocuğun|en\s+büyük)\s+$",
    ),
    "şekli": (
        "şeklî",
        r"(?:şart|kural|unsur|denetim|inceleme|düzey|çerçeve|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:bunun|yüzünün|cismin|yazının|gövdenin|şeklin|vücudun)\s+$",
    ),
}
_NISPET_COMPILED = [
    (
        word,
        fixed,
        re.compile(WORD_BOUND_L + r"(" + word + r")[ \t]+" + after_re, re.UNICODE),
        re.compile(before_re, re.UNICODE) if before_re else None,
    )
    for word, (fixed, after_re, before_re) in _NISPET_COLLOCATIONS.items()
]
# High-precision reverse check: circumflex nispet 'î' mistakenly placed on possessive/accusative noun.
_NISPET_ILMI_ADJ_AFTER = re.compile(
    r"^[ \t]+(?:çalışma|araştırma|makale|eser|yayın|dergi|toplantı|kurul|heyet|veri|bilgi|"
    r"yöntem|metot|yaklaşım|düşünce|görüş|kanıt|değer|tartışma|çevre|dernek|faaliyet|"
    r"derece|unvan|ünvan|birikim|açıdan\b)",
    re.UNICODE,
)
_NISPET_EXTRA_RULES = [
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])([İi]slam[ \t]+dinî)(?![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])",
            re.UNICODE,
        ),
        None,  # special: whole-phrase suggestion ['İslam dini', 'İslamî']
    ),
    (
        re.compile(
            r"(?:[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]+['\u2019](?:n[ıiuü]n|[ıiuü]n)|[dD]uvardaki|[vV]esikalık|[kK]endi)[ \t]+(resmî)(?=[.,;!?]|\s+(?:çiz|astı|çekti|beğen|paylaş|gördü|sildi|sakla|büyüt|duvarda|albümde|çok\s+|ve\b|var\b|yok\b)|$)",
            re.UNICODE,
        ),
        "resmi",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:Hristiyanlık|Yahudilik|Budizm|Hinduizm|Müslümanlık|[sS]emavi)[ \t]+(dinî)(?=[.,;!?]|\s+(?:inançlı|mensup|yayıl|doğru|yaşa|koru|kabul|hak|bir\s+din|oldu|çok\s+|ve\b|olarak\b|var\b|yok\b)|$)",
            re.UNICODE,
        ),
        "dini",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:Türk|Dünya|Osmanlı|İslam|Cumhuriyet|[sS]anat|[bB]ilim|[eE]debiyat|[dD]oğum|[öÖ]lüm|[sS]on\s+kullanma)[ \t]+(tarihî)(?=[.,;!?]|\s+(?:boyunca|içinde|önemli|yaklaşı|doldu|geçti|belli|yaz|okumak|çalış|anlat|çok\s+|ve\b|olarak\b|var\b|yok\b)|$)",
            re.UNICODE,
        ),
        "tarihi",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:Türk|Rus|Alman|Amerikan|İngiliz|Fransız|Yunan|[dD]üşman)[ \t]+(askerî)(?=[.,;!?]|\s+(?:geldi|gitti|oldu|olarak\b|gördü|bekli|savaş|savun|şehit|esir|yaralan|çok\s+|ve\b|var\b|yok\b)|$)",
            re.UNICODE,
        ),
        "askeri",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[fF]izik|[kK]imya|[mM]atematik|[tT]ıp|[hH]ukuk|[tT]arih|[eE]debiyat|[sS]anat|[fF]ıkıh|[kK]elam|[hH]adis|[tT]efsir|[tT]asavvuf|[bB]ilim|[Oo]nun|[Bb]enim|[Ss]enin|[Bb]izim|[Ss]izin|[Oo]nların|[Kk]endi|[İi]nsanın|[Bb]ilimin|[Aa]limin|[Ââ]limin|[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]+['\u2019](?:n[ıiuü]n|[ıiuü]n))[ \t]+(ilmî)(?=[.,;!?]|\s+(?:çok\s+|önemli|derin|geniş|büyük|yüksek|art|az\b|yeter|yayıl|öğren|çalış|ve\b|ile\b|de\b|da\b|var\b|yok\b|gibi\b|olan\b|olarak\b)|$)",
            re.UNICODE,
        ),
        "ilmi",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Oo]nun|[Bb]enim|[Ss]enin|[Bb]izim|[Ss]izin|[Oo]nların|[Kk]endi|[İi]nsanın|[Çç]ocuğun|[Hh]astanın)[ \t]+(zihnî)(?=[.,;!?]|\s+(?:çok\s+|buland|karış|açık|berrak|yorgun|dolu|dağınık|meşgul|var\b|yok\b|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "zihni",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Oo]nun|[Bb]enim|[Ss]enin|[Bb]izim|[Ss]izin|[Oo]nların|[Kk]endi|[İi]nsanın|[Çç]ocuğun|[Hh]astanın)[ \t]+(bedenî)(?=[.,;!?]|\s+(?:çok\s+|yorgun|güçsüz|sağlam|bulun|yere|toprağ|var\b|yok\b|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "bedeni",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Oo]rgan|[Pp]ara|[Hh]asta(?:nın|ların)?|[Vv]eri(?:nin|lerin)?|[Ee]şya(?:nın|ların)?|[Yy]olcu|[Aa]sker|[Yy]ük|[Kk]argo)[ \t]+(naklî)(?=[.,;!?]|\s+(?:yapıl|gerçekleş|sağlan|başla|tamamlan|sırasında|için\b|edild|oldu|var\b|yok\b)|$)",
            re.UNICODE,
        ),
        "nakli",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Aa]ilenin|[Gg]rubun|[Tt]oplumun|[Tt]akımın|[Cc]emaatin|[Üü]lkenin)[ \t]+(ferdî)(?=[.,;!?]|\s+(?:olarak\b|gibi\b|oldu|olan\b|var\b|yok\b|çok\s+|gibi\b|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "ferdi",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Oo]lay|[Kk]aza|[Ss]uç|[İi]ş|[Tt]oplantı)[ \t]+(mahallî)(?=[.,;!?]|\s+(?:olarak\b|incelen|kapat|güvenlik|belirlen|var\b|yok\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "mahalli",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Şş]ehir|[İi]lçe|[Aa]lışveriş|[Ss]ağlık|[Kk]ültür|[Kk]riz|[Vv]eri|[Çç]ağrı|[Ss]por|[Bb]ilim|[Aa]raştırma|[Ee]ğitim|[Hh]izmet|[Kk]ontrol|[Üü]retim|[Tt]icaret|[İi]ş)[ \t]+(merkezî)(?=[.,;!?]|\s+(?:olarak\b|açıl|kapat|kurul|bulun|inşa|gibi\b|olan\b|oldu|var\b|yok\b|çok\s+|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "merkezi",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Aa]ğır|[Ss]avunma|[Oo]tomotiv|[Tt]ekstil|[Gg]ıda|[İi]laç|[Kk]imya|[Tt]arım|[Tt]urizm|Türk)[ \t]+(sanayî)(?=[.,;!?]|\s+(?:geliş|büyü|üretim|sektör|alan|için\b|olarak\b|var\b|yok\b|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "sanayii",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Oo]nun|[Bb]enim|[Ss]enin|[Bb]izim|[Ss]izin|[Oo]nların|[Kk]endi|[Çç]ocuğun|[Ee]n[ \t]+büyük)[ \t]+(hayalî)(?=[.,;!?]|\s+(?:gerçekleş|gerçek\b|oldu|olan\b|var\b|yok\b|kur|muydu|miydi|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "hayali",
    ),
    (
        re.compile(
            r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])(?:[Bb]unun|[Yy]üzünün|[Cc]ismin|[Yy]azının|[Gg]övdenin|[Vv]ücudun)[ \t]+(şeklî)(?=[.,;!?]|\s+(?:değiş|bozul|güzel|aynı|oldu|olan\b|var\b|yok\b|çok\s+|ve\b|de\b|da\b)|$)",
            re.UNICODE,
        ),
        "şekli",
    ),
]

# Punctuation spacing & ellipsis rules.
RE_SPACE_BEFORE_PUNCT = re.compile(r"(?<=\S)[ \t]+([,.;:!?])")
RE_MISSING_SPACE_AFTER_PUNCT = re.compile(r"([,;:])(?=[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])")
RE_PERCENT_SPACE = re.compile(r"%[ \t]+(\d+)")
RE_PERCENT_AFTER = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9.,%])(\d+(?:[.,]\d+)?)[ \t]*%(?![0-9A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])"
)
# Non-sentence-ending lowercase Turkish prose & unit abbreviations that should not be
# followed by a Title-case word (single-letter unit symbols require a preceding digit so
# middle initials like 'Ahmet M. Kaya' are never flagged).
RE_ABBR_UPPER_AFTER = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])"
    r"(?:([vV][bs]|[vV]d|[öÖ]rn|[yY]y|san|dk|sn|sa|gr|kg|mg|km|cm|mm|lt|ml|cl|dl|kr|tl)|(?<=\d)\s*(m|g|t))"
    r"\.[ \t]+([A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]+)"
    r"(?![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ])"
)
RE_DOUBLE_SPACE = re.compile(r"(?<=\S)[ \t]{2,}(?=\S)")
RE_ELLIPSIS = re.compile(r"(?<!\.)\.\.\.(?!\.)")

# Numeric dates (2026-12-22, 22-12-2026) and phone numbers -> U+2012 figure dash.
RE_PHONE_OR_DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}-\d{2}-\d{4}|0\d{3}-\d{3}-\d{2}-\d{2}|0\d{3}-\d{3}-\d{4})\b"
)
# Year / date ranges (2020-2024 or 2020 - 2024) -> U+2013 en-dash.
RE_YEAR_RANGE = re.compile(r"\b((?:1[0-9]|20)\d{2})\s*-\s*((?:1[0-9]|20)\d{2})\b")

# Decimal numbers written with dot instead of comma in Turkish prose (e.g., %2.51, 1.5 kat, 3.2).
RE_DECIMAL_DOT = re.compile(
    r"(?:(?<=%)|(?<=%\s)|(?<=yüzde\s))(\d+)\.(\d+)\b"
    r"|(?<![.\d])(\d+)\.(\d+)(?![.\d])(?=\s*(?:milyon|milyar|trilyon|kat|yaş|kg|km|cm|mm|gr|gram|litre|derece|puan|oranında|tl|lira|kuruş|dolar|avro|euro)\b)"
    r"|(?<![.\d])(\d+)\.(\d)(?![.\d])",
    re.UNICODE,
)
# Preceding keywords that indicate a version, section, figure, table, score, or enumeration (keep dot).
RE_DECIMAL_ENUM_PREFIX = re.compile(
    r"(?:^\s*|(?:sürüm|versiyon|ver\.|bölüm|madde|kısım|fıkra|bent|başlık|şekil|tablo|"
    r"resim|çizelge|grafik|ek|no\.?|numara|sayfa|s\.|soru|örnek|adım|konu|ünite|"
    r"ders|skor|set|saat|aşama|seviye|düzey|kural|özellik|güncelleme|yama|v)\s*)$",
    re.UNICODE,
)

# Arrows & mathematical relations (ordered longest first).
ARROW_MATH_RULES = [
    ("typo_iff", re.compile(r"<==?>"), "⇔", "Çift yönlü ok: ‘⇔’"),
    ("typo_lr_arrow", re.compile(r"<--+>|<->"), "↔", "Çift yönlü ok: ‘↔’"),
    ("typo_r_double", re.compile(r"==+>"), "⇒", "Çift ok: ‘⇒’"),
    ("typo_l_double", re.compile(r"<==+"), "⇐", "Çift ok: ‘⇐’"),
    ("typo_r_arrow", re.compile(r"--+>|->"), "→", "Ok işareti: ‘→’"),
    ("typo_l_arrow", re.compile(r"<--+|<-"), "←", "Ok işareti: ‘←’"),
    ("typo_r_darrow", re.compile(r"=>"), "⇒", "Çift ok: ‘⇒’"),
    ("typo_le", re.compile(r"<="), "≤", "Matematiksel karşılaştırma: ‘≤’"),
    ("typo_ge", re.compile(r">="), "≥", "Matematiksel karşılaştırma: ‘≥’"),
    ("typo_ne", re.compile(r"!=|<>"), "≠", "Eşit değildir: ‘≠’"),
    ("typo_approx", re.compile(r"~="), "≈", "Yaklaşık eşittir: ‘≈’"),
    ("typo_pm", re.compile(r"\+/-|\+-"), "±", "Artı eksi: ‘±’"),
]

# Common fractions.
FRACTIONS = {"1/2": "½", "1/4": "¼", "3/4": "¾", "1/3": "⅓", "2/3": "⅔"}
RE_FRACTION = re.compile(r"(?<![/\d])(1/2|1/4|3/4|1/3|2/3)(?![/\d])")

# Dimensions & mathematical operators.
RE_DIM = re.compile(r"(?<![0-9A-Za-z])(\d+)\s*[xX]\s*(\d+)(?![0-9A-Za-z])")
RE_MULT_SUFFIX = re.compile(r"(?<![0-9A-Za-z])(\d+)[xX](?![0-9A-Za-z])")
RE_MULT_STAR = re.compile(r"(\d+)\s*\*\s*(\d+)")
RE_DIV_MATH = re.compile(r"(?<![/\d])(\d+)[ \t]*/[ \t]*(\d+)(?![/\d])")
RE_BIN_MINUS = re.compile(r"(\d+)[ \t]+-[ \t]+(\d+)")
RE_UNARY_MINUS = re.compile(r"(?:(?<=^)|(?<=[\s(\[=:,;]))-(\d+(?:[.,]\d+)?)")

# Interjection dashes between words: ' - ' or ' -- ' -> ' — ' (U+2014).
RE_INTERJ_DASH = re.compile(
    r"(?<=[\wçğıöşüÇĞİÖŞÜâîûÂÎÛ.,;:!?])[ \t]+(?:--|-)[ \t]+(?=[\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])"
)

# Legal/symbol ASCII replacements & guillemets.
SYMBOL_RULES = [
    ("typo_copyright", re.compile(r"\([cC]\)"), "©", "Telif hakkı simgesi: ‘©’"),
    ("typo_registered", re.compile(r"\([rR]\)"), "®", "Tescilli marka simgesi: ‘®’"),
    ("typo_tm", re.compile(r"\([tT][mM]\)|\bTM\b"), "™", "Ticari marka simgesi: ‘™’"),
    ("typo_guillemet_pair", re.compile(r"<<([^<>\n]+)>>"), None, "Tırnak işaretleri: ‘«…»’"),
]

# Straight & curly quote / apostrophe patterns (preserves nested-quote checking).
RE_DOUBLE_QUOTE_ANY = re.compile(r'(?<!\w)"([^"\n]+)"(?!\w)|\u201c([^\u201d\n]+)\u201d')
RE_DOUBLE_QUOTE = re.compile(r'(?<![\w=])"([^"\n]+)"(?!\w)')
# Fake double quotes made from two single quotes: ''word'', ‘‘word’’, ’’word’’, ‘’word’’.
RE_DOUBLE_SINGLE_QUOTE = re.compile(
    r"(?:(?<=^)|(?<=[\s(\[“\"«]))(?:''|\u2018\u2018|\u2019\u2019|\u2018\u2019)"
    r"([^\n]+?)"
    r"(?:''|\u2019\u2019|\u2018\u2018|\u2018\u2019)"
    r"(?:(?=$)|(?=[\s.,;:!?)\]”\"»]))"
)
RE_SINGLE_QUOTE_ANY = re.compile(
    r"(?:(?<=^)|(?<=[\s(\[“\"«]))(['\u2018])([^'\u2019\n]+)(['\u2019])(?:(?=$)|(?=[\s.,;:!?)\]”\"»]))"
)
RE_APOSTROPHE = re.compile(r"(?<=[\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])'(?=[\wçğıöşüÇĞİÖŞÜâîûÂÎÛ])")

# Value + unit -> non-breaking space (U+00A0) between number and unit (longest first).
# Only Turkish/SI-localized variants are offered (aligned with KDE KSysGuardFormatter.po;
# '%' is handled separately by RE_PERCENT_SPACE / RE_PERCENT_AFTER).
NBSP = "\u00a0"
UNITS_LIST = (
    "KiB/sn", "MiB/sn", "GiB/sn", "TiB/sn", "PiB/sn",
    "Kib/sn", "Mib/sn", "Gib/sn", "Tib/sn", "Pib/sn",
    "kB/sn", "MB/sn", "GB/sn", "TB/sn", "PB/sn",
    "kb/sn", "Mb/sn", "Gb/sn", "Tb/sn", "Pb/sn",
    "km/sa", "m/sn", "B/sn", "b/sn",
    "kWsa", "MWsa", "GWsa", "TWsa", "PWsa", "sn⁻¹",
    "kcal", "Wsa",
    "KiB", "MiB", "GiB", "TiB", "PiB",
    "kHz", "MHz", "GHz", "THz", "PHz",
    "MPa", "kPa", "hPa",
    "RPM", "dBm",
    "°C", "°F",
    "kB", "MB", "GB", "TB", "PB",
    "Hz", "kV", "MV", "GV", "TV", "PV", "mV",
    "kW", "MW", "GW", "TW", "PW",
    "kA", "MA", "GA", "TA", "PA", "mA",
    "kJ", "MJ", "kN",
    "kg", "mg", "µg", "km", "cm", "mm", "µm", "nm",
    "m²", "m³", "km²", "cm²", "cm³",
    "mL", "ml", "dL", "cL", "lt",
    "ms", "µs", "ns", "sn", "dk", "sa",
    "bit", "dB", "cal", "bar", "Pa",
    "lx", "lm", "mol", "TL",
    "g", "t", "m", "L", "W", "V", "A", "Ω", "J", "N", "B", "K",
)
_UNITS_RE_BODY = "|".join(re.escape(u) for u in UNITS_LIST)
RE_VALUE_UNIT = re.compile(
    r"(?<![A-Za-z0-9.,])(\d+(?:[.,]\d+)?)(?:°[ \t]+([CF])|([ \t]*)("
    + _UNITS_RE_BODY
    + r"))(?![A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ0-9²³⁻¹/])"
)

# Ampersand in Turkish prose (not used in Turkish -> 've').
RE_AMPERSAND = re.compile(r"&")

# URL & email guard for typography/punctuation rules.
RE_URL = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\S+", re.IGNORECASE)


# ===========================================================================
# 7. Context- & Morphology-Aware Suggestion Builders
# ===========================================================================

_SINGLE_NOUN_STEMS = {
    'dy_sp_antreman': ('antreman', ['antrenman']),
    'dy_sp_entellektuel': ('entellektüel', ['entelektüel']),
    'dy_tr_rakkam_rakam': ('rakkam', ['rakam']),
    'dy_sp_kollektif': ('kollektif', ['kolektif']),
    'dy_sp_muhattap': ('muhatta[pb]', ['muhatap']),
    'dy_typo_mekan': ('mekan', ['mekân']),
    'dy_typo_sahtekar': ('sahtekar', ['sahtekâr']),
    'dy_sp_mustehcen': ('müstehçen', ['müstehcen']),
    'dy_sp_cukulata': ('çukulata', ['çikolata']),
    'dy_sp_cubbe': ('cüppe', ['cübbe']),
    'dy_typo_tiras': ('traş', ['tıraş']),
    'dy_yanliz': ('yanlız', ['yalnız']),
    'dy_sp_eskiya': ('eşkiya', ['eşkıya']),
    'dy_typo_herkez': ('herkez', ['herkes']),
    'dy_sp_sezaryan': ('sezaryan', ['sezaryen']),
    'dy_sp_dinazor': ('dinazor', ['dinozor']),
    'dy_typo_sutyen': ('sutyen', ['sütyen']),
    'dy_sp_siluet': ('silüet', ['siluet']),
    'dy_typo_supriz': ('süpr[iı]z', ['sürpriz']),
    'dy_typo_motorsiklet': ('motorsiklet', ['motosiklet']),
    'dy_typo_aksesuvar': ('aksesuvar', ['aksesuar']),
    'dy_sp_kalemsor': ('kalemşör', ['kalemşor']),
    'dy_sp_silahsor': ('silahşör', ['silahşor']),
    'dy_sp_palyanco': ('palyanço', ['palyaço']),
    'dy_sp_parekende': ('parekende', ['perakende']),
    'dy_sp_makine': ('makina', ['makine']),
    'dy_gr_ebatlar': ('ebatlar', ['boyutlar', 'ebat']),
    'dy_gr_icraatlar': ('icraatlar', ['icraat']),
    'dy_pl_arapca_cift_cogul': ('(?:izahat|tahkirat|hatırat|hurufat|tedbirat)lar', ['izahat', 'hatırat', 'hurufat']),
    'dy_ispat': ('ıspat', ['ispat']),
    'dy_suistimal': ('suiistimal', ['suistimal']),
    'dy_attariye': ('attariye', ['aktariye']),
    'dy_sp_mahkum': ('mahk[uü]m', ['mahkûm']),
    'dy_sp_dakka': ('dakka', ['dakika']),
    'dy_sp_restorant': ('restorant', ['restoran']),
    'dy_sp_iddaa': ('iddaa', ['iddia']),
    'dy_sp_mercii': ('mercii', ['merci']),
    'dy_gr_folklorcu': ('folklorcü', ['folklorcu']),
    'dy_sp_gayrimenkul': ('gayrımenkul', ['gayrimenkul']),
    'dy_sp_herhangibir': ('herhangibir', ['herhangi bir']),
    'dy_gr_muzevirci': ('müzevirci', ['müzevir']),
    'dy_sp_kusur': ('küsür', ['küsur']),
    'dy_sp_kilot': ('kilot', ['külot']),
    'dy_sp_gravat': ('gravat', ['kravat']),
    'dy_st_cagcil': ('çağcıl', ['çağdaş']),
    'dy_tdk_jenerasyon': ('jenerasyon', ['nesil', 'kuşak']),
    'dy_tdk_sponsor': ('sponsor', ['destekçi']),
    'oa_gr_erdemlik': ('erdemli[kğ]', ['erdem', 'erdemlilik']),
    'oa_gr_guvencelik': ('güvenceli[kğ]', ['güvence', 'güvenlik']),
    'oa_gr_hosgoruluk': ('hoşgörülü[kğ]', ['hoşgörü', 'hoşgörülülük']),
    'oa_gr_onemiyyet': ('önem+[iy]+et', ['önem']),
    'oa_ww_sakinilmaz': ('sakınılmaz', ['kaçınılmaz']),
    'oa_sp_hudud': ('hudud', ['hudut']),
    'oa_sp_andlasma': ('andlaşma', ['antlaşma']),
    'oa_sp_migde': ('miğde', ['mide']),
    'oa_osm_mezbelelik': ('mezbeleli[kğ]', ['mezbele', 'çöplük']),
    'oa_osm_sayfiyelik': ('sayfiyelik', ['sayfiye', 'yazlık']),
    'oa_osm_serbestiyet': ('serbestiyet', ['serbestlik', 'serbesti']),
    'oa_osm_leyh': ('leyh', ['leh']),
    'oa_osm_kayyum': ('kayyum', ['kayyım']),
    'oa_osm_ittihaf': ('ittihaf', ['ithaf']),
    'oa_osm_yeddi_emin': ('yeddi\\s*emin', ['yediemin']),
    'oa_osm_tafzih': ('tafzih', ['tavzih']),
    'oa_osm_tasviye': ('tasviye', ['tasfiye']),
    'oa_osm_mafiyet_muhafiyet': ('(?:mafiyet|muhafiyet)', ['muafiyet']),
    'oa_osm_teship': ('teship', ['tezhip']),
    'oa_osm_tereddub': ('tereddü[bp]', ['terettüp']),
}

# Dynamic full future reconstruction for colloquial shortened forms (e.g. 'yapcam' -> 'yapacağım').
_SES_DUSMELI_SOFT = {"git": "gid", "et": "ed", "tat": "tad", "güt": "güd", "dit": "did"}
_SES_DUSMELI_RE = re.compile(r"^([a-zçğıöşü]+)c([ae])([mn])([ıiuü]?z?)$")


def _fix_ses_dusmeli(orig):
    ml = tr_lower(orig)
    m = _SES_DUSMELI_RE.match(ml)
    if not m:
        return []
    stem, vow, mn, tail = m.group(1), m.group(2), m.group(3), m.group(4)
    stem_s = _SES_DUSMELI_SOFT.get(stem, stem)
    if mn == "m" and not tail:
        full = f"{stem_s}{vow}c{vow}ğım" if vow == "a" else f"{stem_s}{vow}c{vow}ğim"
    elif mn == "n" and not tail:
        full = f"{stem_s}{vow}c{vow}ksın" if vow == "a" else f"{stem_s}{vow}c{vow}ksin"
    elif mn == "n" and tail in ("ız", "iz", "uz", "üz"):
        full = f"{stem_s}{vow}c{vow}ksınız" if vow == "a" else f"{stem_s}{vow}c{vow}ksiniz"
    else:
        return []
    return [preserve_case(orig, full)]


def _fix_saygi_unvan(orig):
    """Capitalize the honorific title word in 'Ali bey' -> 'Ali Bey'."""
    m = re.match(r"^(\S+\s+)(\S+)$", orig)
    if not m:
        return []
    return [m.group(1) + preserve_case("A", m.group(2))]


def _fix_tarih_ay(orig):
    """Capitalize the month name in '5 ekim' -> '5 Ekim'."""
    m = re.match(r"^(\d+\s+)(\S+)$", orig)
    if not m:
        return []
    return [m.group(1) + preserve_case("A", m.group(2))]


def _fix_arapca_cift_cogul(orig):
    """Strip redundant trailing -lar/-ler from Arabic-origin collective plurals."""
    ml = tr_lower(orig)
    if ml.endswith(("lar", "ler")):
        return [preserve_case(orig, orig[:-3])]
    return []


# Turkish letter pronunciation final vowel for acronym suffixation (TDK letter-by-letter reading).
_ACRONYM_LAST_VOWEL = {
    "A": "a", "B": "e", "C": "e", "Ç": "e", "D": "e", "E": "e", "F": "e",
    "G": "e", "Ğ": "e", "H": "e", "I": "ı", "İ": "i", "J": "e", "K": "e",
    "L": "e", "M": "e", "N": "e", "O": "o", "Ö": "ö", "P": "e", "R": "e",
    "S": "e", "Ş": "e", "T": "e", "U": "u", "Ü": "ü", "V": "e", "Y": "e",
    "Z": "e",
}


def _fix_kisaltma_eki(orig):
    """Compute exact vowel-harmony suffix for uppercase Turkish acronyms where unambiguous."""
    m = re.match(r"^([A-ZÇĞİÖŞÜ]{2,})(['’])([a-zçğıöşü]+)$", orig)
    if not m:
        return []
    acro, _ap, suf = m.group(1), m.group(2), tr_lower(m.group(3))
    lv = _ACRONYM_LAST_VOWEL.get(acro[-1])
    if not lv:
        return []
    v2 = _harm2(lv)
    v4 = _harm4(lv)
    if suf in ("a", "e", "ya", "ye"):
        new_suf = f"y{v2}"
    elif suf in ("ı", "i", "u", "ü", "yı", "yi", "yu", "yü"):
        new_suf = f"y{v4}"
    elif suf in ("ın", "in", "un", "ün", "nın", "nin", "nun", "nün"):
        new_suf = f"n{v4}n"
    elif suf in ("da", "de", "ta", "te", "nda", "nde"):
        new_suf = f"d{v2}"
    elif suf in ("dan", "den", "tan", "ten", "ndan", "nden"):
        new_suf = f"d{v2}n"
    elif suf in ("la", "le", "yla", "yle"):
        new_suf = f"yl{v2}"
    else:
        return []
    return [f"{acro}’{new_suf}"]


def _decimal_in_enum_context(text_lower, start, end):
    """Return True if a matched X.Y dot decimal looks like a version, section, or enumeration."""
    before = text_lower[max(0, start - 24):start]
    if RE_DECIMAL_ENUM_PREFIX.search(before):
        return True
    if end < len(text_lower) and text_lower[end] == ".":
        return True
    return False


def _special_case_suggestions(rule_id, orig, suggs):
    """Dispatch dynamic/case-preserving suggestion builders for DIL_YARESI_CASE_RULES."""
    if rule_id == "dy_gr_ses_dusmeli_cekimeki":
        return _fix_ses_dusmeli(orig)
    if rule_id == "dy_cap_saygi_unvan":
        return _fix_saygi_unvan(orig)
    if rule_id == "dy_cap_tarih_ay":
        return _fix_tarih_ay(orig)
    if rule_id == "dy_kisaltma_eki":
        return _fix_kisaltma_eki(orig)
    if rule_id in ("dy_gr_akli_selim", "dy_gr_zul", "dy_gr_logar"):
        return _format_static_suggestions(orig, suggs)
    return list(suggs)


def _special_oa_suggestions(rule_id, matched_l, suggs, has_inf):
    """Build context- and morphology-aware suggestions for Aksoy rules."""
    if rule_id == "oa_gr_ebilinmek":
        m = re.match(r"^([a-zçğıöşü]{2,})([ae])bilin([a-zçğıöşü]*)$", matched_l)
        if m:
            stem, v, rest = m.group(1), m.group(2), m.group(3)
            if not stem.endswith(("ıl", "il", "ul", "ül", "ın", "in", "un", "ün")):
                stem = _apply_passive(stem)
                v = _harm2(_last_vowel(stem))
            return [stem + v + "bil" + rest]
    if rule_id == "oa_gr_ebilmemek":
        m1 = re.match(r"^([a-zçğıöşü]{2,})([ae])bilem([ae]z[a-zçğıöşü]*)$", matched_l)
        if m1:
            return [m1.group(1) + m1.group(2) + "m" + m1.group(3)]
        m2 = re.match(r"^([a-zçğıöşü]{2,})([ae])bilm([a-zçğıöşü]*)$", matched_l)
        if m2:
            stem, v, rest = m2.group(1), m2.group(2), m2.group(3)
            if v == "a":
                rest = rest.replace("e", "a").replace("i", "ı")
            return [stem + v + "m" + rest]
    if rule_id == "oa_sp_baglac_ki_bitisik":
        return [matched_l[:-2] + " ki"]
    if rule_id == "oa_sp_hemde_simdide":
        return [matched_l[:-2] + " de"]
    if rule_id == "oa_sp_unsuz_benzesmesi":
        if matched_l == "herkesce":
            return ["herkesçe"]
        if matched_l == "ruhdur":
            return ["ruhtur"]
        if matched_l.startswith("basdı"):
            return ["bastı" + matched_l[5:]]
        if matched_l.startswith("açdı"):
            return ["açtı" + matched_l[4:]]
    if rule_id == "oa_sp_sira_sayi_eki":
        m = re.match(r"^([0-9]+)['’]?\s*(?:[ıiuü]?nc[ıiuü])([a-zçğıöşü]*)$", matched_l)
        if m:
            num, tail = m.group(1), m.group(2)
            suf_map = {
                "1": "inci", "2": "nci", "3": "üncü", "4": "üncü",
                "5": "inci", "6": "ncı", "7": "nci", "8": "inci", "9": "uncu",
            }
            if num[-1] in suf_map:
                return [f"{num}’{suf_map[num[-1]]}{tail}"]
    if rule_id == "oa_pl_daki_mevcut":
        return [re.sub(r"\s+mevcut$", "", matched_l)]
    if rule_id == "oa_pl_saat_muddetle":
        return [matched_l.split()[0]]
    if rule_id == "oa_pl_itibaren_basla":
        return [re.sub(r"\s+itibaren\s+", " ", matched_l)]
    if rule_id == "oa_pl_az_daha_eyaz":
        return [re.sub(r"^az\s+daha\s+", "", matched_l)]
    if rule_id == "oa_ww_ne_dek_o_dek":
        return [matched_l.split()[0] + " denli"]
    if rule_id == "oa_osm_taksidi":
        return ["taksit" + matched_l[6:]]
    if rule_id == "oa_tr_yillar_var_ki":
        first = matched_l.split()[0]
        m_map = {"çok": "çoktandır", "yıllar": "yıllardır", "aylar": "aylardır", "günler": "günlerdir"}
        if first in m_map:
            return [m_map[first]]
    return _special_dy_suggestions(rule_id, matched_l, suggs, has_inf)


def _special_dy_suggestions(rule_id, matched_l, suggs, has_inf):
    """Build context- and morphology-aware suggestions for Dil Yâresi rules."""
    if rule_id == "dy_pl_arapca_cift_cogul":
        return _fix_arapca_cift_cogul(matched_l)
    if rule_id == "dy_pl_donus_yapmak":
        first = matched_l.split()[0]
        base_map = {"dönüş": "dönmek", "giriş": "girmek", "geçiş": "geçmek", "çıkış": "çıkmak"}
        return _transfer_verb_suggestions(matched_l, [base_map.get(first, "dönmek")], ("yap",))
    if rule_id == "dy_banyo_dus_almak":
        target = "banyo yapmak" if matched_l.split()[0] == "banyo" else "duş yapmak"
        return _transfer_verb_suggestions(matched_l, [target], ("al",))
    if rule_id == "dy_gr_tasdiklemek":
        if matched_l.startswith("tavsiye"):
            return _transfer_verb_suggestions(matched_l, ["tavsiye etmek"], ("tavsiyele",))
        if matched_l.startswith("tarif"):
            return _transfer_verb_suggestions(matched_l, ["tarif etmek"], ("tarifle",))
        return _transfer_verb_suggestions(matched_l, ["tasdik etmek", "tasdik ettirmek"], ("tasdikle",))
    if rule_id == "dy_wr_ilgi_saygi_yapmak":
        return _transfer_verb_suggestions(matched_l, [f"{matched_l.split()[0]} göstermek"], ("yap",))
    if rule_id == "dy_st_sutun_istigal":
        parsed = _find_verb_features(matched_l, ("et",))
        if parsed is not None:
            _, feat = parsed
            c1 = _conjugate_verb("işgal etmek", feat)
            c2 = _conjugate_verb("meşgul etmek", feat)
            prefix = re.sub(r"(?:abesle\s+)?iştigal\s+(?:et|ed)\w*$", "", matched_l).strip()
            return [f"{prefix} {c1}", f"{prefix} {c2}"] if prefix else [c1, c2]
    if rule_id == "dy_style_insan_gasp_edilmez":
        parsed = _find_verb_features(matched_l, ("et",))
        if parsed is not None:
            _, feat = parsed
            c1 = _conjugate_verb("kaçırılmak", feat)
            c2 = _conjugate_verb("alıkonulmak", feat)
            prefix = re.sub(r"\s+gasp\s+ed\w*$", "", matched_l).strip()
            return [f"{prefix} {c1}", f"{prefix} {c2}"] if prefix else [c1, c2]
    if rule_id == "dy_ikametgah_sapka" and " " not in matched_l:
        for pat, dst in (
            ("ik[aâ]metg[aâ]h", "ikametgâh"),
            ("ikâmet", "ikamet"),
            ("işâret", "işaret"),
            ("gâile", "gaile"),
            ("ikâme", "ikame"),
        ):
            if re.match(r"^" + pat, matched_l):
                return _transfer_noun_suggestions(matched_l, pat, [dst])
    if rule_id == "dy_ogunmek" and matched_l.startswith("türk"):
        return [matched_l.replace("öğün", "övün")]
    if rule_id in _SINGLE_NOUN_STEMS and " " not in matched_l:
        pat, dsts = _SINGLE_NOUN_STEMS[rule_id]
        return _transfer_noun_suggestions(matched_l, pat, dsts)
    if has_inf:
        return _transfer_verb_suggestions(
            matched_l, suggs, preserve_context=(rule_id in _PRESERVE_VERB_CONTEXT_RIDS)
        )
    return list(suggs)


# ===========================================================================
# 8. Main Entry Point
# ===========================================================================


def check_paragraph(text):
    """Analyze a single paragraph and return non-overlapping findings sorted by start offset."""
    if not text or not text.strip():
        return []

    findings = []
    seen_spans = []
    url_spans = [(m.start(), m.end()) for m in RE_URL.finditer(text)]
    text_lower = text.translate(TR_LOWER_TABLE)

    def add(start, end, rule_id, category, short_msg, full_msg, suggestions):
        if _overlaps((start, end), seen_spans):
            return
        seen_spans.append((start, end))
        findings.append({
            "start": start,
            "end": end,
            "rule_id": rule_id,
            "category": category,
            "short_msg": short_msg,
            "full_msg": full_msg,
            "suggestions": suggestions,
        })

    # 1. Future-continuous translationese calque ('yapıyor olacağım' -> 'yapacağım').
    for m in RE_FUTURE_CONT.finditer(text_lower):
        orig = text[m.start():m.end()]
        phrase_l = re.sub(r"\s+", " ", m.group(0))
        sugg = FUTURE_CONT_EXACT.get(phrase_l)
        suggs = [preserve_case(orig, sugg)] if sugg else []
        add(
            m.start(), m.end(),
            "tr_future_continuous", "style",
            "Çeviri kokan zaman: ‘-yor olacağım’",
            "İngilizce ‘will be doing’ kalıbının çevirisidir; doğrudan gelecek zaman eki (-ecek/-acak) Türkçede çok daha doğal ve sadedir.",
            suggs,
        )

    # 2. Core static & morphological rules (matched on 1-to-1 TR_LOWER_TABLE).
    for rule_id, cat, regex, short_msg, full_msg, sugg_fn in COMPILED_WORD_RULES:
        for m in regex.finditer(text_lower):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            orig = text[m.start():m.end()]
            raw_suggs = sugg_fn(m)
            if not raw_suggs and rule_id == "q_gordunmu":
                continue
            suggs = [preserve_case(orig, s) if s and s[0].islower() else s for s in raw_suggs]
            add(m.start(), m.end(), rule_id, cat, short_msg, full_msg, suggs)

    # 2b. Dil Yâresi case-sensitive rules (capitalization, acronyms, proper nouns).
    for rule_id, cat, regex, short_msg, full_msg, suggs, _has_inf in COMPILED_DY_CASE_RULES:
        for m in regex.finditer(text):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            orig = text[m.start():m.end()]
            case_suggs = _special_case_suggestions(rule_id, orig, suggs)
            add(m.start(), m.end(), rule_id, cat, short_msg, full_msg, case_suggs)

    # 2c. Dil Yâresi case-insensitive rules (matched on 1-to-1 TR_LOWER_TABLE).
    for rule_id, cat, regex, short_msg, full_msg, suggs, has_inf in COMPILED_DY_WORD_RULES:
        for m in regex.finditer(text_lower):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            orig = text[m.start():m.end()]
            dy_suggs = _special_dy_suggestions(rule_id, m.group(0), suggs, has_inf)
            add(
                m.start(), m.end(),
                rule_id, cat, short_msg, full_msg,
                _format_static_suggestions(orig, dy_suggs),
            )

    # 2d. Ömer Asım Aksoy (Dil Yanlışları) rules (matched on 1-to-1 TR_LOWER_TABLE).
    for rule_id, cat, regex, short_msg, full_msg, suggs, has_inf in COMPILED_AKSOY_RULES:
        for m in regex.finditer(text_lower):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            orig = text[m.start():m.end()]
            oa_suggs = _special_oa_suggestions(rule_id, m.group(0), suggs, has_inf)
            add(
                m.start(), m.end(),
                rule_id, cat, short_msg, full_msg,
                _format_static_suggestions(orig, oa_suggs),
            )

    # 3. Duplicate words (guarded against valid Turkish ikilemeler & apostrophe suffixes like "Türkiye'de de").
    for m in RE_DUP_WORD.finditer(text_lower):
        if m.group(1) in VALID_REDUPLICATIONS:
            continue
        if m.start() >= 2 and text[m.start() - 1] in _APOS_CHARS and text[m.start() - 2].isalnum():
            continue
        orig_w = text[m.start(1):m.end(1)]
        add(
            m.start(), m.end(),
            "dup_word", "grammar",
            "Yinelenen sözcük",
            f"‘{orig_w}’ sözcüğü art arda iki kez yazılmış.",
            [orig_w],
        )

    # 3b. Turkish -de/-da / de/da / te/ta rules (runs before RE_APOSTROPHE to keep full-word suggestions clean).
    for m in RE_MERGED_DEDA_APOS.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        word = m.group(0)
        # Skip capitalized proper-noun entries without apostrophe (e.g., Alidede, Karadede).
        if text[m.start()].isupper() and m.start() > 0 and text[m.start() - 1] not in ".!?\n\t \"“‘(":
            continue
        if word in _DEDA_DOUBLE_WHOLE_EXCL:
            continue
        loc_stem = word[:-2]
        if loc_stem in _LOC_DEDA_BASE_STEMS or loc_stem.endswith(_LOC_DEDA_STEM_SUFFIX_EXCL):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        add(
            m.start(), m.end(),
            "dy_gr_baglac_te_ta", "grammar",
            f"Bağlaç olan ‘{conj}’ ayrı yazılırken ‘{teta_l}’ olmaz",
            "Bağlaç olan ‘de/da’ ayrı yazılır ve sertleşerek ‘te/ta’ olmaz; bulunma durumu eki ise bitişik yazılır.",
            suggs,
        )

    for m in RE_DEDA_VOICELESS_MERGED.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        word = m.group(0)
        if word in _MERGED_BAGLAC_COND_EXCL:
            continue
        stem, conj = m.group(1), m.group(2)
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if m.start() > 0 and text[m.start() - 1] in _APOS_CHARS:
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

    # 3c. Turkish 'ki' (bağlaç vs. sıfat yapan -ki vs. ilgi zamiri -ki) rules (before RE_APOSTROPHE).
    for m in RE_KI_TIME_HARMONY.finditer(text_lower):
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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

    # 3d. Turkish Roman numeral rules (runs before RE_APOSTROPHE and punctuation spacing).
    for m in RE_ROMAN_DOTTED_I.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        raw_rn = m.group(1)
        if _is_canonical_roman(raw_rn):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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
        if _overlaps((m.start(), m.end()), url_spans):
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

    # 3e. Nispet eki (-î) vs. belirtme/iyelik (-i) disambiguation (TDK).
    for m in _NISPET_DERIVED_RE.finditer(text_lower):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        raw = m.group(1)
        orig = text[m.start():m.end()]
        if raw.startswith("milli"):
            fixed = "millî" + raw[5:]
        elif raw.startswith("resmi"):
            fixed = "resmî" + raw[5:]
        else:
            fixed = "ilmî" + raw[4:]
        sugg = preserve_case(orig, fixed)
        add(
            m.start(), m.end(),
            "nispet_i_missing", "grammar",
            f"Nispet eki düzeltme işaretiyle yazılır: ‘{sugg}’",
            "TDK kuralına göre nispet eki alan sözcüklere ek getirildiğinde düzeltme işareti (î) korunur (örn. millîlik, millîleşmek, resmîlik, resmîleşmek).",
            [sugg],
        )

    for word, fixed, rx, before_rx in _NISPET_COMPILED:
        for m in rx.finditer(text_lower):
            s, e = m.start(1), m.end(1)
            if _overlaps((s, e), url_spans):
                continue
            if before_rx and before_rx.search(text_lower[max(0, s - 28):s]):
                continue
            orig = text[s:e]
            sugg = preserve_case(orig, fixed)
            add(
                s, e,
                "nispet_i_missing", "grammar",
                f"Nispet eki: ‘{sugg}’",
                f"Bu bağlamda sözcük nispet eki aldığından düzeltme işaretiyle ‘{sugg}’ biçiminde yazılır (TDK).",
                [sugg],
            )

    for rx, plain in _NISPET_EXTRA_RULES:
        for m in rx.finditer(text):
            s, e = m.start(1), m.end(1)
            if _overlaps((s, e), url_spans):
                continue
            orig = text[s:e]
            if plain is None:
                # 'İslam dinî' is ambiguous/wrong: either 'İslam dini' (religion of Islam) or 'İslamî' (Islamic).
                add(
                    s, e,
                    "nispet_i_extra", "grammar",
                    "Anlam karışıklığı: ‘İslam dini’ veya ‘İslamî’",
                    "‘İslam dinî’ biçimi belirsizlik yaratır; ‘İslam’ın dini’ anlamındaysa ‘İslam dini’, sıfat olarak ‘İslamî’ kullanılmalıdır (TDK).",
                    ["İslam dini", "İslamî"],
                )
                continue
            if plain == "ilmi" and _NISPET_ILMI_ADJ_AFTER.match(text_lower[e:e + 24]):
                continue
            sugg = preserve_case(orig, plain)
            add(
                s, e,
                "nispet_i_extra", "grammar",
                f"İyelik/belirtme eki düzeltme işareti almaz: ‘{sugg}’",
                f"Bu bağlamda sözcük adın iyelik/belirtme durumudur; ‘{orig}’ yerine ‘{sugg}’ yazılır (TDK).",
                [sugg],
            )

    # 4. Unicode typography, decimal comma, NBSP units, quotes & '&' rules (skip URLs/emails).
    for m in RE_PHONE_OR_DATE.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_figure_dash", "typography",
            "Sayı ayırıcı çizgi: ‘‒’",
            "Tarih veya telefon numaralarında kısa çizgi (-) yerine sayı çizgisi (‒, U+2012) kullanılabilir.",
            [m.group(0).replace("-", "\u2012")],
        )
    for m in RE_YEAR_RANGE.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_en_dash", "typography",
            "Tarih aralığı çizgisi: ‘–’",
            "Tarih ve sayı aralıklarında kısa çizgi (-) yerine orta çizgi (–, U+2013) kullanılır.",
            [f"{m.group(1)}\u2013{m.group(2)}"],
        )
    for m in RE_PERCENT_AFTER.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        num = m.group(1).replace(".", ",")
        add(
            m.start(), m.end(),
            "punct_percent_after", "punctuation",
            "Türkçede ‘%’ işareti sayıdan önce yazılır",
            f"TDK kuralına göre yüzde işareti sayıdan önce ve bitişik yazılır (örn. %{num}).",
            [f"%{num}"],
        )
    # Capital letter right after lowercase prose/unit abbreviations (e.g. 'vb. Meyveler', '5 dk. Sonra').
    for m in RE_ABBR_UPPER_AFTER.finditer(text):
        if _overlaps((m.start(3), m.end(3)), url_spans):
            continue
        abbr = m.group(1) or m.group(2)
        next_word = m.group(3)
        add(
            m.start(3), m.end(3),
            "punct_abbr_lowercase", "punctuation",
            f"‘{abbr}.’ kısaltmasından sonra küçük harf gelir",
            f"‘{abbr}.’ cümleyi bitirmediğinden özel ad olmayan sonraki sözcük küçük harfle başlamalıdır.",
            [tr_lower(next_word)],
        )
    for m in RE_DECIMAL_DOT.finditer(text_lower):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        if _decimal_in_enum_context(text_lower, m.start(), m.end()):
            continue
        orig = text[m.start():m.end()]
        add(
            m.start(), m.end(),
            "punct_decimal_comma", "punctuation",
            "Ondalık sayı ayracı virgül olmalıdır",
            "Türkçede ondalık sayıların kesir kısmı nokta (.) ile değil virgül (,) ile ayrılır (TDK / Dil Yâresi).",
            [orig.replace(".", ",")],
        )
    for rule_id, regex, sym, msg in ARROW_MATH_RULES:
        for m in regex.finditer(text):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            suggs = [sym]
            if rule_id == "typo_le":
                suggs.append("⇐")
            add(
                m.start(), m.end(),
                rule_id, "typography",
                msg,
                f"ASCII ‘{m.group(0)}’ yerine Unicode ‘{sym}’ karakteri tercih edilmelidir.",
                suggs,
            )
    for m in RE_FRACTION.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        frac = FRACTIONS[m.group(1)]
        add(
            m.start(), m.end(),
            "typo_fraction", "typography",
            f"Kesir simgesi: ‘{frac}’",
            f"‘{m.group(1)}’ yerine Unicode kesir karakteri ‘{frac}’ kullanılabilir.",
            [frac],
        )
    for m in RE_DIM.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_dim_mult", "typography",
            "Çarpma / boyut işareti: ‘×’",
            "Boyut ve çarpma ifadelerinde ‘x’ harfi yerine çarpma işareti (×, U+00D7) kullanılır.",
            [f"{m.group(1)} × {m.group(2)}", f"{m.group(1)}×{m.group(2)}"],
        )
    for m in RE_MULT_SUFFIX.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_mult_suffix", "typography",
            "Çarpma işareti: ‘×’",
            "Kat ve çarpma ifadelerinde ‘x’ yerine çarpma işareti (×, U+00D7) kullanılır.",
            [f"{m.group(1)}×"],
        )
    for m in RE_MULT_STAR.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_mult_star", "typography",
            "Çarpma işareti: ‘×’",
            "Matematiksel ifadelerde ‘*’ yerine çarpma işareti (×, U+00D7) kullanılır.",
            [f"{m.group(1)} × {m.group(2)}"],
        )
    for m in RE_DIV_MATH.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_div", "typography",
            "Bölme işareti: ‘÷’",
            "Sayılar arasındaki bölme işleminde ‘/’ yerine bölme işareti (÷, U+00F7) kullanılabilir.",
            [f"{m.group(1)}÷{m.group(2)}"],
        )
    for m in RE_BIN_MINUS.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_minus_bin", "typography",
            "Eksi işareti: ‘−’",
            "Çıkarma işleminde kısa çizgi (-) yerine eksi işareti (−, U+2212) kullanılır.",
            [f"{m.group(1)} \u2212 {m.group(2)}"],
        )
    for m in RE_UNARY_MINUS.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_minus_unary", "typography",
            "Eksi işareti: ‘−’",
            "Negatif sayılarda kısa çizgi (-) yerine eksi işareti (−, U+2212) kullanılır.",
            [f"\u2212{m.group(1)}"],
        )
    for m in RE_INTERJ_DASH.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_em_dash", "typography",
            "Ara söz çizgisi: ‘—’",
            "Ara söz ve ek açıklamalarda kısa çizgi (-) yerine uzun çizgi (—, U+2014) tercih edilir.",
            [" \u2014 "],
        )
    for rule_id, regex, sym, msg in SYMBOL_RULES:
        for m in regex.finditer(text):
            if _overlaps((m.start(), m.end()), url_spans):
                continue
            sugg = f"«{m.group(1)}»" if sym is None else sym
            add(
                m.start(), m.end(),
                rule_id, "typography",
                msg,
                f"ASCII ‘{m.group(0)}’ yerine Unicode ‘{sugg}’ karakteri tercih edilir.",
                [sugg],
            )

    # Collect all double-quoted spans (straight or curly) to check single-quote nesting.
    dq_spans = [(m.start(), m.end()) for m in RE_DOUBLE_QUOTE_ANY.finditer(text)]

    def _inside_dq(s, e):
        return any(ds < s and e < de for ds, de in dq_spans)

    # Value + unit -> non-breaking space (U+00A0), e.g., 10°C -> 10\u00a0°C, 5 kg -> 5\u00a0kg.
    for m in RE_VALUE_UNIT.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        num = m.group(1)
        unit = f"°{m.group(2)}" if m.group(2) else m.group(4)
        add(
            m.start(), m.end(),
            "typo_unit_nbsp", "typography",
            f"Bölünmez boşluk: ‘{num} {unit}’",
            f"TDK/SI kurallarına göre değer ile birim arasına bölünmez boşluk (NBSP, U+00A0) konur ({num} {unit}).",
            [f"{num}{NBSP}{unit}"],
        )

    for m in RE_DOUBLE_QUOTE.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        inner = m.group(1)
        # Convert nested fake double quotes (''…'') and straight single quotes inside double quotes to ‘…’.
        inner_fixed = re.sub(
            r"(?:(?<=^)|(?<=[\s(\[]))(?:''|\u2018\u2018|\u2019\u2019|\u2018\u2019)([^\n]+?)(?:''|\u2019\u2019|\u2018\u2018|\u2018\u2019)(?:(?=$)|(?=[\s.,;:!?)\]]))",
            "\u2018\\1\u2019",
            inner,
        )
        inner_fixed = re.sub(
            r"(?:(?<=^)|(?<=[\s(\[]))'([^'\n]+)'(?:(?=$)|(?=[\s.,;:!?)\]]))",
            "\u2018\\1\u2019",
            inner_fixed,
        )
        add(
            m.start(), m.end(),
            "typo_double_quote", "typography",
            "Süslü çift tırnak: “…”",
            'Düz çift tırnak (") yerine Türkçede süslü çift tırnak (“…”, U+201C / U+201D) kullanılır.',
            [f"\u201c{inner_fixed}\u201d"],
        )
    for m in RE_DOUBLE_SINGLE_QUOTE.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        inner = m.group(1)
        if not inner or inner[0].isspace() or inner[-1].isspace():
            continue
        inner_fixed = RE_APOSTROPHE.sub("\u2019", inner)
        if _inside_dq(m.start(), m.end()):
            add(
                m.start(), m.end(),
                "typo_double_single_quote", "typography",
                "Süslü tek tırnak: ‘…’",
                "İki tek tırnak ('') yerine çift tırnak içinde süslü tek tırnak (‘…’, U+2018 / U+2019) kullanılır.",
                [f"\u2018{inner_fixed}\u2019"],
            )
        else:
            add(
                m.start(), m.end(),
                "typo_double_single_quote", "typography",
                "Çift tırnak: “…”",
                "İki tek tırnak ('') yerine Türkçede süslü çift tırnak (“…”, U+201C / U+201D) kullanılır.",
                [f"\u201c{inner_fixed}\u201d"],
            )
    for m in RE_SINGLE_QUOTE_ANY.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        open_q, inner, close_q = m.group(1), m.group(2), m.group(3)
        if _inside_dq(m.start(), m.end()):
            if open_q == "'" or close_q == "'":
                add(
                    m.start(), m.end(),
                    "typo_single_quote", "typography",
                    "Süslü tek tırnak: ‘…’",
                    "Çift tırnak içinde düz tek tırnak (') yerine süslü tek tırnak (‘…’, U+2018 / U+2019) kullanılır.",
                    [f"\u2018{inner}\u2019"],
                )
        else:
            add(
                m.start(), m.end(),
                "tr_single_quote_outside", "typography",
                "Dışta çift tırnak kullanılır: “…”",
                "Türkçede tek tırnak yalnızca çift tırnak içinde kullanılır; dışında çift tırnak (“…”) kullanılmalıdır.",
                [f"\u201c{inner}\u201d"],
            )
    for m in RE_APOSTROPHE.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "typo_apostrophe", "typography",
            "Süslü kesme işareti: ’",
            "Düz kesme işareti (') yerine tipografik kesme işareti (’, U+2019) önerilir.",
            ["\u2019"],
        )
    for m in RE_AMPERSAND.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "tr_ampersand", "turkish_word",
            "Türkçede ‘&’ yerine ‘ve’",
            "Türkçede ‘&’ işareti yer almaz; bunun yerine ‘ve’ bağlacı kullanılır.",
            ["ve"],
        )

    # 5. Punctuation spacing & ellipsis.
    for m in RE_SPACE_BEFORE_PUNCT.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "punct_space_before", "punctuation",
            "Noktalamadan önce boşluk",
            "TDK kuralına göre noktalama işaretlerinden önce boşluk bırakılmaz.",
            [m.group(1)],
        )
    for m in RE_MISSING_SPACE_AFTER_PUNCT.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "punct_space_after", "punctuation",
            "Noktalamadan sonra boşluk eksik",
            "TDK kuralına göre virgül, noktalı virgül ve iki noktadan sonra bir boşluk bırakılır.",
            [m.group(1) + " "],
        )
    for m in RE_PERCENT_SPACE.finditer(text):
        add(
            m.start(), m.end(),
            "punct_percent_space", "punctuation",
            "‘%’ işaretinden sonra boşluk bırakılmaz",
            "TDK kuralına göre yüzde işareti sayıya bitişik yazılır (örn. %50).",
            ["%" + m.group(1)],
        )
    for m in RE_DOUBLE_SPACE.finditer(text):
        add(
            m.start(), m.end(),
            "punct_double_space", "punctuation",
            "Birden fazla boşluk",
            "Sözcükler arasında yalnızca tek boşluk bırakılmalıdır.",
            [" "],
        )
    for m in RE_ELLIPSIS.finditer(text):
        if _overlaps((m.start(), m.end()), url_spans):
            continue
        add(
            m.start(), m.end(),
            "punct_ellipsis", "punctuation",
            "Üç nokta tipografisi",
            "Üç ayrı nokta yerine tek tipografik üç nokta karakteri (…) tercih edilebilir.",
            ["…"],
        )

    findings.sort(key=lambda f: f["start"])
    return findings
