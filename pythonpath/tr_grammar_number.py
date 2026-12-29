"""Decimal separator and value + unit spacing rules."""

import re

from tr_grammar_common import overlaps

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


def _decimal_in_enum_context(text_lower, start, end):
    """Return True if a matched X.Y dot decimal looks like a version, section, or enumeration."""
    before = text_lower[max(0, start - 24):start]
    if RE_DECIMAL_ENUM_PREFIX.search(before):
        return True
    if end < len(text_lower) and text_lower[end] == ".":
        return True
    return False


# 1.250 / 12.500 / 999.999 are thousands in Turkish, not decimals (0.125 still is).
RE_THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+")
# One-letter capital units are also flat, block, class and bus-stop labels (5 B, 12 A).
_LETTER_UNITS = frozenset("ABJKLNVW")
RE_MEASURE_CUE = re.compile(
    r"\b(?:ak[ıi]m|gerilim|voltaj|volt|amper|vat|watt|güc|güç|direnç|enerji|kuvvet|sıcaklı|hacim|hacm|"
    r"kapasite|bellek|belleğ|boyut|depo|litre|pil|sigorta|adaptör|batarya|ampul|lamba|motor|tüketim|"
    r"şarj|dosya|priz|trafo|kelvin|joule|newton|bayt)"
)


def check_decimals(text, text_lower, add, url_spans):
    for m in RE_DECIMAL_DOT.finditer(text_lower):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        if _decimal_in_enum_context(text_lower, m.start(), m.end()):
            continue
        orig = text[m.start():m.end()]
        if RE_THOUSANDS.fullmatch(orig):
            continue
        add(
            m.start(), m.end(),
            "punct_decimal_comma", "punctuation",
            "Ondalık sayı ayracı virgül olmalıdır",
            "Türkçede ondalık sayıların kesir kısmı nokta (.) ile değil virgül (,) ile ayrılır (TDK / Dil Yâresi).",
            [orig.replace(".", ",")],
        )


def check_units(text, text_lower, add, url_spans, strict=False):
    # Value + unit -> non-breaking space (U+00A0), e.g., 10°C -> 10\u00a0°C, 5 kg -> 5\u00a0kg.
    for m in RE_VALUE_UNIT.finditer(text):
        if overlaps((m.start(), m.end()), url_spans):
            continue
        num = m.group(1)
        unit = f"°{m.group(2)}" if m.group(2) else m.group(4)
        if not strict and unit in _LETTER_UNITS and not re.search(r"[.,]", num):
            before = re.split(r"[.!?;][ \t]", text_lower[max(0, m.start() - 40):m.start()])[-1]
            after = re.split(r"[.!?;](?:[ \t]|$)", text_lower[m.end():m.end() + 40])[0]
            if not RE_MEASURE_CUE.search(before) and not RE_MEASURE_CUE.search(after):
                continue
        add(
            m.start(), m.end(),
            "typo_unit_nbsp", "typography",
            f"Bölünmez boşluk: ‘{num} {unit}’",
            f"TDK/SI kurallarına göre değer ile birim arasına bölünmez boşluk (NBSP, U+00A0) konur ({num} {unit}).",
            [f"{num}{NBSP}{unit}"],
        )
