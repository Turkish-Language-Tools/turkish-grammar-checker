# -*- encoding: UTF-8 -*-
"""LibreOffice Python-UNO XProofreader bridge for Turkish (tr / tr-TR)."""

import uno
import unohelper
from com.sun.star.lang import XServiceInfo, Locale
from com.sun.star.linguistic2 import XProofreader, ProofreadingResult, SingleProofreadingError
from com.sun.star.text.TextMarkupType import PROOFREADING

import tr_grammar_rules

IMPL_NAME = "org.libreoffice.tr.languagetools.Lightproof"
SERVICE_NAME = "com.sun.star.linguistic2.Proofreader"


class TurkishProofreader(unohelper.Base, XProofreader, XServiceInfo):
    def __init__(self, ctx, *args):
        self.ctx = ctx
        self._ignored = set()

    # XServiceInfo
    def getImplementationName(self):
        return IMPL_NAME

    def supportsService(self, service_name):
        return service_name == SERVICE_NAME

    def getSupportedServiceNames(self):
        return (SERVICE_NAME,)

    # XSupportedLocales
    def getLocales(self):
        return (Locale("tr", "TR", ""), Locale("tr", "", ""))

    def hasLocale(self, locale):
        return locale.Language == "tr"

    # XProofreader
    def isSpellChecker(self):
        return False

    def ignoreRule(self, rule_id, locale):
        self._ignored.add(rule_id)

    def resetIgnoreRules(self):
        self._ignored.clear()

    def doProofreading(self, doc_id, text, locale, start_pos, suggested_behind_end, properties):
        res = ProofreadingResult()
        res.aDocumentIdentifier = doc_id
        res.aText = text
        res.aLocale = locale
        res.nStartOfSentencePosition = start_pos
        res.nBehindEndOfSentencePosition = len(text)
        res.nStartOfNextSentencePosition = len(text)
        res.aErrors = ()
        res.aProperties = ()
        res.xProofreader = self

        if not text or locale.Language != "tr":
            return res

        slice_text = text[start_pos:]
        raw_findings = tr_grammar_rules.check_paragraph(slice_text)
        errors = []
        for f in raw_findings:
            if f["rule_id"] in self._ignored:
                continue
            err = SingleProofreadingError()
            err.nErrorStart = start_pos + f["start"]
            err.nErrorLength = f["end"] - f["start"]
            err.nErrorType = PROOFREADING
            err.aRuleIdentifier = f["rule_id"]
            err.aShortComment = f["short_msg"]
            err.aFullComment = f["full_msg"]
            err.aSuggestions = tuple(f["suggestions"])
            err.aProperties = ()
            errors.append(err)

        res.aErrors = tuple(errors)
        return res


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    TurkishProofreader,
    IMPL_NAME,
    (SERVICE_NAME,),
)
