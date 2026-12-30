# -*- encoding: UTF-8 -*-
"""LibreOffice Python-UNO XProofreader bridge for Turkish (tr / tr-TR)."""

import os

import uno
import unohelper
from com.sun.star.awt import XContainerWindowEventHandler
from com.sun.star.beans import PropertyValue
from com.sun.star.lang import Locale, XEventListener, XServiceDisplayName, XServiceInfo
from com.sun.star.linguistic2 import (
    LinguServiceEvent,
    ProofreadingResult,
    SingleProofreadingError,
    XLinguServiceEventBroadcaster,
    XProofreader,
)
from com.sun.star.linguistic2.LinguServiceEventFlags import PROOFREAD_AGAIN
from com.sun.star.system.SystemShellExecuteFlags import URIS_ONLY
from com.sun.star.task import XJob, XJobExecutor
from com.sun.star.text.TextMarkupType import PROOFREADING
from com.sun.star.ui import XContextMenuInterceptor
from com.sun.star.ui.ContextMenuInterceptorAction import EXECUTE_MODIFIED, IGNORED

import tr_grammar_report
import tr_grammar_rules
from tr_grammar_settings import CATEGORIES, FILE_NAME, Settings

IMPL_NAME = "org.libreoffice.tr.languagetools.Lightproof"
SERVICE_NAME = "com.sun.star.linguistic2.Proofreader"
MENU_NAME = "org.libreoffice.tr.languagetools.GrammarMenu"
OPTIONS_NAME = "org.libreoffice.tr.languagetools.GrammarOptions"
EXTENSION_ID = "org.libreoffice.tr.languagetools"

_settings = Settings()
_listeners = []
_menus = []  # live interceptors; UNO keeps no strong Python reference
_menu_target = None  # (rule_id, label, text, suggestions) under the last opened context menu


def get_settings(ctx):
    if _settings.path is None:
        subst = ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.PathSubstitution", ctx)
        folder = uno.fileUrlToSystemPath(subst.substituteVariables("$(user)", True))
        _settings.path = os.path.join(folder, FILE_NAME)
    return _settings.load()


def find_errors(ctx, text):
    settings = get_settings(ctx)
    findings = tr_grammar_rules.check_paragraph(text, strict=settings.strict)
    return [f for f in findings if settings.allows(f, text)]


def extension_version(ctx):
    info = ctx.getByName("/singletons/com.sun.star.deployment.PackageInformationProvider")
    return next((row[1] for row in info.getExtensionList() if row[0] == EXTENSION_ID), "")


def office_version(ctx):
    provider = ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx)
    path = PropertyValue()
    path.Name = "nodepath"
    path.Value = "/org.openoffice.Setup/Product"
    access = provider.createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", (path,))
    return access.getByName("ooSetupVersionAboutBox")


def open_url(ctx, url):
    shell = ctx.ServiceManager.createInstanceWithContext("com.sun.star.system.SystemShellExecute", ctx)
    shell.execute(url, "", URIS_ONLY)


def save_and_recheck(source):
    _settings.save()
    event = LinguServiceEvent(source, PROOFREAD_AGAIN)
    for listener in list(_listeners):
        try:
            listener.processLinguServiceEvent(event)
        except Exception:  # listener already disposed
            _listeners.remove(listener)


class TurkishProofreader(
    unohelper.Base, XProofreader, XServiceInfo, XServiceDisplayName, XLinguServiceEventBroadcaster
):
    def __init__(self, ctx, *args):
        self.ctx = ctx
        self._ignored = set()  # rules switched off through ignoreRule in this session

    # XServiceInfo
    def getImplementationName(self):
        return IMPL_NAME

    def supportsService(self, service_name):
        return service_name == SERVICE_NAME

    def getSupportedServiceNames(self):
        return (SERVICE_NAME,)

    # XServiceDisplayName: the row label in Options > Languages and Locales > Writing Aids
    def getServiceDisplayName(self, locale):
        return "Türkçe Dil Bilgisi Denetçisi" if locale.Language == "tr" else "Turkish Grammar Checker"

    # XSupportedLocales
    def getLocales(self):
        return (Locale("tr", "TR", ""), Locale("tr", "", ""))

    def hasLocale(self, locale):
        return locale.Language == "tr"

    # XProofreader
    def isSpellChecker(self):
        return False

    def ignoreRule(self, rule_id, locale):
        settings = get_settings(self.ctx)
        if rule_id not in settings.disabled_rules:
            self._ignored.add(rule_id)
            settings.disable_rule(rule_id)
            settings.save()

    def resetIgnoreRules(self):
        if self._ignored:
            settings = get_settings(self.ctx)
            for rule_id in self._ignored:
                settings.enable_rule(rule_id)
            self._ignored.clear()
            settings.save()

    # XLinguServiceEventBroadcaster
    def addLinguServiceEventListener(self, listener):
        if listener in _listeners:
            return False
        _listeners.append(listener)
        return True

    def removeLinguServiceEventListener(self, listener):
        if listener not in _listeners:
            return False
        _listeners.remove(listener)
        return True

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
        errors = []
        for f in find_errors(self.ctx, slice_text):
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


class GrammarMenuInterceptor(unohelper.Base, XContextMenuInterceptor):
    """Adds the ignore entries when the context menu is opened on one of our findings."""

    def __init__(self, ctx, controller):
        self.ctx = ctx
        self.controller = controller

    def _finding_at_cursor(self):
        view = self.controller.getViewCursor()
        text = view.getText()
        cursor = text.createTextCursorByRange(view.getStart())
        if cursor.CharLocale.Language != "tr":
            return None
        cursor.gotoStartOfParagraph(True)
        start = len(cursor.getString())
        end = start + len(view.getString())
        cursor.gotoStartOfParagraph(False)
        cursor.gotoEndOfParagraph(True)
        para = cursor.getString()
        for f in find_errors(self.ctx, para):
            if f["start"] <= start < f["end"] or start <= f["start"] < end:
                return f["rule_id"], f["short_msg"], para[f["start"]:f["end"]], tuple(f["suggestions"])
        return None

    def notifyContextMenuExecute(self, event):
        global _menu_target
        try:
            _menu_target = self._finding_at_cursor()
            if _menu_target is None:
                return IGNORED
            menu = event.ActionTriggerContainer
            menu.insertByIndex(menu.getCount(), menu.createInstance("com.sun.star.ui.ActionTriggerSeparator"))
            for label, action in (
                ("Bu sözcükte bu kuralı yok say", "ignore_word"),
                ("Bu kuralı kapat", "disable_rule"),
                ("Kapatılan kuralları yönet…", "manage"),
                ("Bu uyarı yanlış mı? Bildir…", "report"),
            ):
                item = menu.createInstance("com.sun.star.ui.ActionTrigger")
                item.setPropertyValue("Text", label)
                item.setPropertyValue("CommandURL", f"service:{MENU_NAME}?{action}")
                menu.insertByIndex(menu.getCount(), item)
            return EXECUTE_MODIFIED
        except Exception:  # never break the user's context menu
            return IGNORED


class GrammarMenu(unohelper.Base, XJob, XJobExecutor, XServiceInfo):
    """Job: attaches the interceptor to new Writer views. Executor: runs the menu entries."""

    def __init__(self, ctx, *args):
        self.ctx = ctx

    def getImplementationName(self):
        return MENU_NAME

    def supportsService(self, service_name):
        return service_name in self.getSupportedServiceNames()

    def getSupportedServiceNames(self):
        return (MENU_NAME, "com.sun.star.task.Job")

    # XJob
    def execute(self, args):
        model = None
        for arg in args:
            if arg.Name == "Environment":
                model = next((v.Value for v in arg.Value if v.Name == "Model"), None)
        if model is None or not model.supportsService("com.sun.star.text.GenericTextDocument"):
            return None
        controller = model.getCurrentController()
        if controller is None or not hasattr(controller, "registerContextMenuInterceptor"):
            return None
        if any(m.controller == controller for m in _menus):
            return None
        menu = GrammarMenuInterceptor(self.ctx, controller)
        controller.registerContextMenuInterceptor(menu)
        controller.addEventListener(_ControllerWatcher(menu))
        _menus.append(menu)
        return None

    # XJobExecutor
    def trigger(self, action):
        if action == "manage":
            self._open_options()
            return
        if _menu_target is None:
            return
        rule_id, label, word, suggestions = _menu_target
        if action == "report":
            versions = extension_version(self.ctx), office_version(self.ctx)
            open_url(self.ctx, tr_grammar_report.false_alarm_url(rule_id, word, suggestions, *versions))
            return
        settings = get_settings(self.ctx)
        if action == "ignore_word":
            settings.ignore_word(rule_id, word)
        elif action == "disable_rule":
            settings.disable_rule(rule_id, label)
        else:
            return
        save_and_recheck(self)

    def _open_options(self):
        smgr = self.ctx.ServiceManager
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
        dispatcher = smgr.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx)
        info = self.ctx.getByName("/singletons/com.sun.star.deployment.PackageInformationProvider")
        page = PropertyValue()
        page.Name = "OptionsPageURL"
        page.Value = info.getPackageLocation(EXTENSION_ID) + "/dialog/options.xdl"
        dispatcher.executeDispatch(desktop.getCurrentFrame(), ".uno:OptionsTreeDialog", "", 0, (page,))


class _ControllerWatcher(unohelper.Base, XEventListener):
    def __init__(self, menu):
        self.menu = menu

    def disposing(self, event):
        if self.menu in _menus:
            _menus.remove(self.menu)


class GrammarOptions(unohelper.Base, XContainerWindowEventHandler, XServiceInfo):
    """Tools > Options > Language Settings page (dialog/options.xdl)."""

    def __init__(self, ctx, *args):
        self.ctx = ctx
        self.entries = []

    def getImplementationName(self):
        return OPTIONS_NAME

    def supportsService(self, service_name):
        return service_name == OPTIONS_NAME

    def getSupportedServiceNames(self):
        return (OPTIONS_NAME,)

    def getSupportedMethodNames(self):
        return ("external_event", "enable_selected", "report_problem")

    def callHandlerMethod(self, window, event, method):
        if method == "enable_selected":
            box = window.getControl("disabled")
            for pos in sorted(box.getSelectedItemsPos(), reverse=True):
                del self.entries[pos]
                box.removeItems(pos, 1)
            return True
        if method == "report_problem":
            open_url(self.ctx, tr_grammar_report.CHOOSE_URL)
            return True
        if method != "external_event":
            return False
        if event in ("initialize", "back"):
            self._show(window)
        elif event == "ok":
            self._store(window)
        return True

    def _show(self, window):
        settings = get_settings(self.ctx)
        for name in CATEGORIES:
            window.getControl(name).setState(0 if name in settings.disabled_categories else 1)
        window.getControl("strict").setState(1 if settings.strict else 0)
        self.entries = [(rule, None) for rule in sorted(settings.disabled_rules)]
        self.entries += [(rule, w) for rule in sorted(settings.ignored_words) for w in settings.ignored_words[rule]]
        labels = tuple(
            f"Kural: {settings.disabled_rules[rule]}" if word is None else f"Sözcük: {word} ({rule})"
            for rule, word in self.entries
        )
        box = window.getControl("disabled")
        box.removeItems(0, box.getItemCount())
        box.addItems(labels, 0)
        window.getControl("version").setText(f"Türkçe Dil Araçları {extension_version(self.ctx)}")

    def _store(self, window):
        settings = get_settings(self.ctx)
        settings.disabled_categories = {n for n in CATEGORIES if window.getControl(n).getState() == 0}
        settings.strict = window.getControl("strict").getState() == 1
        for rule in list(settings.disabled_rules):
            if (rule, None) not in self.entries:
                settings.enable_rule(rule)
        for rule, words in list(settings.ignored_words.items()):
            for word in list(words):
                if (rule, word) not in self.entries:
                    settings.unignore_word(rule, word)
        save_and_recheck(self)


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    TurkishProofreader,
    IMPL_NAME,
    (SERVICE_NAME,),
)
g_ImplementationHelper.addImplementation(GrammarMenu, MENU_NAME, (MENU_NAME, "com.sun.star.task.Job"))
g_ImplementationHelper.addImplementation(GrammarOptions, OPTIONS_NAME, (OPTIONS_NAME,))
