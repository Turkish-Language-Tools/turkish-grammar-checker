"""Nispet suffix (-î) vs. accusative/possessive (-i) rules."""

import re

from tr_grammar_common import WORD_BOUND_L, WORD_BOUND_R, overlaps, preserve_case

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
        r"(?:ilim|delil|bilgi|rivayet|açıdan\b|olarak\b" + _NISPET_VE_TAIL + r")",
        r"(?:organ|kalp|böbrek|karaciğer|akciğer|ilik|hücre|doku|saç|kan|para|hasta\w*|veri\w*|eşya\w*|yolcu|asker|yük|kargo|göçmen)\s+$",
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
# Regular noun inflection after a collocate, so 'karar' matches 'kararları' but not 'kararlaştırıldı'.
_NOUN_TAIL = (
    r"(?:l[ae]r)?(?:[ıiuü]?m[ıiuü]z|[ıiuü]?n[ıiuü]z|[ıiuü]?m|s?[ıiuü]n?|n)?"
    r"(?P<case>[yn]?[ae]|[dt][ae]n?|y?l[ae])?(?:n?[ıiuü]n?|ki|d[ıiuü]r|yd[ıiuü])?"
)
# Forms that are also the accusative/possessive of a common noun (resim, asker, fikir...).
_NISPET_AMBIGUOUS = frozenset({
    "resmi", "dini", "askeri", "ilmi", "tarihi", "fikri", "edebi", "akli", "nakli", "şahsi", "asli",
    "zihni", "bedeni", "ferdi", "fiili", "merkezi", "hissi", "hayali", "şekli",
})
_GENITIVE_BEFORE = re.compile(r"[a-zçğıöşüâîû'\u2019]{2,}[ıiuü]n[ \t]+$")
_POSSESSED_END = re.compile(r"[ıiuü](?:n[ıiuüdlc][a-zçğıöşü]*)?$")
_ET_VERB_AFTER = re.compile(r"[ \t]+(?:et(?:t|m|s|)|ed[ei])")
# 'resmî, millî ve yerel kurumlar': the word is one adjective in a list.
_ADJECTIVE_LIST_AFTER = re.compile(
    r"(?:,|[ \t]+(?:ve|veya|ya da))[ \t]+(?:[a-zçğıöşüâîû]+(?:î|sel|sal)|özel|yerel|sivil|teknik|kültürel|sosyal|pratik|teorik)\b"
)


def _is_plain_noun_reading(text_lower, m):
    """True if an ambiguous form may well be 'asker-i', 'fikr-i' etc. in this sentence."""
    if m.group("case"):
        return True
    if _ET_VERB_AFTER.match(text_lower, m.end()):
        return True
    collocate = re.search(r"[a-zçğıöşüâîû]+$", m.group(0)).group(0)
    before = text_lower[max(0, m.start() - 28):m.start()]
    return bool(_GENITIVE_BEFORE.search(before)) and not _POSSESSED_END.search(collocate)


_NISPET_COMPILED = [
    (
        word,
        fixed,
        re.compile(WORD_BOUND_L + r"(" + word + r")[ \t]+(?:" + after_re + r")" + _NOUN_TAIL + WORD_BOUND_R, re.UNICODE),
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


def check(text, text_lower, add, url_spans, strict=False):
    # 3e. Nispet eki (-î) vs. belirtme/iyelik (-i) disambiguation (TDK).
    for m in _NISPET_DERIVED_RE.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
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
            if overlaps((s, e), url_spans):
                continue
            if before_rx and before_rx.search(text_lower[max(0, s - 28):s]):
                continue
            if not strict and word in _NISPET_AMBIGUOUS and _is_plain_noun_reading(text_lower, m):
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
            if overlaps((s, e), url_spans):
                continue
            if _ADJECTIVE_LIST_AFTER.match(text_lower, e):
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
