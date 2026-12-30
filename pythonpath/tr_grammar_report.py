"""Links for reporting problems on GitHub (no UNO). Nothing is sent: the user reviews and submits the form."""

from urllib.parse import urlencode

ISSUES_URL = "https://github.com/Turkish-Language-Tools/libreoffice-turkish-extension/issues/new"
CHOOSE_URL = ISSUES_URL + "/choose"
MAX_TEXT = 200


def _short(text):
    text = " ".join(text.split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT - 1] + "…"


def false_alarm_url(rule_id, flagged, suggestions, version, office):
    """Prefilled “Yanlış uyarı” form. Takes only the flagged words, never the sentence around them.

    The keys are the field ids in .github/ISSUE_TEMPLATE/yanlis-uyari.yml of the extension repository.
    """
    flagged = _short(flagged)
    return ISSUES_URL + "?" + urlencode({
        "template": "yanlis-uyari.yml",
        "title": f"Yanlış uyarı: {flagged}",
        "kural": rule_id,
        "isaretlenen": flagged,
        "oneri": _short(" / ".join(suggestions)),
        "surum": version,
        "libreoffice": office,
    })
