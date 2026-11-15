# -*- coding: utf-8 -*-
"""Test components: several values inside one test.

Values live in the core interim fields of the analysis (audited, used by the
test's calculation for the final result). This module adds roles and limits:
defaults on the test (AnalysisService), per-product overrides on the
specification (AnalysisSpec), frozen on the analysis when it is submitted.
"""
import json

from bika.lims import api
from bika.lims.interfaces import IGuardAdapter
from plone.protect import CheckAuthenticator
from Products.CMFCore.permissions import ModifyPortalContent
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from senaite.app.listing.interfaces import IListingViewAdapter
from senaite.core.permissions import FieldEditAnalysisResult
from senaite.samplingplan import _
from senaite.samplingplan.component_rules import ROLES
from senaite.samplingplan.component_rules import check
from senaite.samplingplan.component_rules import limit_text
from senaite.samplingplan.component_rules import merge_limits
from senaite.samplingplan.component_rules import status
from senaite.samplingplan.extender import COMPONENTS_FIELD
from senaite.samplingplan.extender import SPEC_COMPONENTS_FIELD
from zope.event import notify
from zope.interface import implementer
from zope.lifecycleevent import ObjectModifiedEvent

FROZEN = "_samplingplan_component_limits"
EDITABLE_STATES = ("unassigned", "assigned")
STATUS_BADGE = {
    u"ok": (u"success", u"Components OK"),
    u"pending": (u"secondary", u"Components pending"),
    u"fail": (u"danger", u"Component out of limits"),
}


# --- storage ----------------------------------------------------------------
def load_json(obj, name):
    field = obj.getField(name)
    raw = field.get(obj) if field else getattr(obj, name, u"")
    try:
        return json.loads(raw or u"{}")
    except ValueError:
        return {}


def save_json(obj, name, data):
    obj.getField(name).set(obj, json.dumps(data, sort_keys=True))
    notify(ObjectModifiedEvent(obj))  # audit log snapshot
    obj.reindexObject()


def service_interims(service):
    """Interims of a test incl. its calculation's (test wins)"""
    out, seen = [], set()
    calc = service.getCalculation()
    for interim in list(service.getInterimFields()) + list(
            calc.getInterimFields() if calc else []):
        if interim.get("keyword") and interim["keyword"] not in seen:
            seen.add(interim["keyword"])
            out.append(interim)
    return out


def resolve_limits(analysis):
    """Limits that apply to this analysis now (test + specification)"""
    service = analysis.getAnalysisService()
    if service is None:
        return {}
    overrides = {}
    sample = analysis.getRequest()
    spec = sample.getSpecification() if sample else None
    if spec is not None:
        overrides = load_json(spec, SPEC_COMPONENTS_FIELD).get(
            analysis.getKeyword(), {})
    return merge_limits(load_json(service, COMPONENTS_FIELD), overrides)


def get_limits(analysis):
    frozen = getattr(analysis, FROZEN, None)
    return dict(frozen) if frozen is not None else resolve_limits(analysis)


def get_components(analysis):
    """Components of an analysis, in interim order"""
    limits = get_limits(analysis)
    out = []
    for interim in analysis.getInterimFields():
        cfg = limits.get(interim.get("keyword"))
        if not cfg:
            continue
        value = api.safe_unicode(interim.get("value") or u"")
        out.append({
            "keyword": interim["keyword"],
            "title": api.safe_unicode(interim.get("title") or u""),
            "unit": api.safe_unicode(interim.get("unit") or u""),
            "role": cfg["role"],
            "value": value,
            "min": cfg["min"], "max": cfg["max"],
            "limit": limit_text(cfg["min"], cfg["max"]),
            "source": cfg.get("source", u"test"),
            "ok": check(value, cfg["min"], cfg["max"]),
        })
    return out


def badge(analysis):
    state = status(get_components(analysis))
    if not state:
        return u""
    css, text = STATUS_BADGE[state]
    return u"<a href='{}/components' class='badge badge-{}'>{}</a>".format(
        api.get_url(analysis), css, text)


# --- workflow ---------------------------------------------------------------
@implementer(IGuardAdapter)
class SSTSubmitGuard(object):
    """Blocks "submit" while a system suitability component fails"""

    def __init__(self, context):
        self.context = context

    def guard(self, transition):
        if transition != "submit":
            return True
        return status(get_components(self.context), ["sst"]) != u"fail"


def freeze_limits(analysis, event):
    """Keep the limits used at submission (later spec edits don't change
    what this result was judged against)"""
    if event.transition and event.transition.id == "submit":
        limits = resolve_limits(analysis)
        if limits:
            setattr(analysis, FROZEN, limits)


# --- listing column (sample/worksheet analyses) ------------------------------
@implementer(IListingViewAdapter)
class ComponentsColumn(object):
    priority_order = 9999

    def __init__(self, listing, context):
        self.listing = listing
        self.context = context

    def before_render(self):
        self.listing.columns["Components"] = {
            "title": _(u"Components"), "sortable": False, "toggle": True}
        for state in self.listing.review_states:
            cols = state.get("columns")
            if cols is not None and "Components" not in cols:
                cols.append("Components")

    def folder_item(self, obj, item, index):
        obj = api.get_object(obj)
        if api.get_portal_type(obj) == "Analysis":
            item["Components"] = u""
            item["replace"]["Components"] = badge(obj)
        return item


# --- views --------------------------------------------------------------------
class AnalysisComponentsView(BrowserView):
    """Enter the component values of one analysis, top to bottom"""
    template = ViewPageTemplateFile("templates/analysis_components.pt")
    roles = ROLES

    def __call__(self):
        if self.request.form.get("save"):
            CheckAuthenticator(self.request)
            if not self.can_edit():
                raise api.APIError("Not allowed")
            self.save()
            api.get_tool("plone_utils").addPortalMessage(_(u"Saved"))
            return self.request.response.redirect(
                api.get_url(self.context) + "/components")
        return self.template()

    def can_edit(self):
        return api.get_review_status(self.context) in EDITABLE_STATES and \
            api.security.check_permission(FieldEditAnalysisResult,
                                          self.context)

    def save(self):
        form = self.request.form
        for comp in get_components(self.context):
            key = "c_" + comp["keyword"]
            if key in form:
                self.context.setInterimValue(comp["keyword"], form[key])
        self.context.calculateResult(override=True, cascade=True)
        self.context.reindexObject()

    def components(self):
        return get_components(self.context)

    def by_role(self):
        comps = self.components()
        return [(key, title, [c for c in comps if c["role"] == key])
                for key, title in ROLES
                if any(c["role"] == key for c in comps)]

    def sst_status(self):
        return status(self.components(), ["sst"])

    def is_frozen(self):
        return getattr(self.context, FROZEN, None) is not None

    def result(self):
        return self.context.getFormattedResult(html=False) or u""

    def sample(self):
        return self.context.getRequest()


class ServiceComponentsView(BrowserView):
    """Components tab of a test: role + default limits per interim field"""
    template = ViewPageTemplateFile("templates/service_components.pt")
    roles = ROLES

    def __call__(self):
        if self.request.form.get("save"):
            CheckAuthenticator(self.request)
            if not self.can_edit():
                raise api.APIError("Not allowed")
            self.save()
            api.get_tool("plone_utils").addPortalMessage(_(u"Saved"))
            return self.request.response.redirect(
                api.get_url(self.context) + "/components")
        return self.template()

    def can_edit(self):
        return api.security.check_permission(ModifyPortalContent,
                                             self.context)

    def rows(self):
        current = load_json(self.context, COMPONENTS_FIELD)
        out = []
        for interim in service_interims(self.context):
            cfg = current.get(interim["keyword"], {})
            out.append({"keyword": interim["keyword"],
                        "title": interim.get("title") or u"",
                        "unit": interim.get("unit") or u"",
                        "role": cfg.get("role", u""),
                        "min": cfg.get("min", u""), "max": cfg.get("max", u"")})
        return out

    def save(self):
        form, data = self.request.form, {}
        keywords = []
        for row in self.rows():
            kw = row["keyword"]
            role = form.get("role_" + kw, u"")
            if role:
                data[kw] = {"role": role,
                            "min": form.get("min_" + kw, u"").strip(),
                            "max": form.get("max_" + kw, u"").strip()}
                keywords.append(kw)
        # components are entered in the Components form: hide them from the
        # results table row so it stays narrow
        interims = list(self.context.getInterimFields())
        changed = False
        for interim in interims:
            hidden = interim.get("keyword") in keywords
            if bool(interim.get("hidden")) != hidden:
                interim["hidden"] = hidden
                changed = True
        if changed:
            self.context.setInterimFields(interims)
        save_json(self.context, COMPONENTS_FIELD, data)


class SpecComponentsView(BrowserView):
    """Components tab of a specification: per-product limit overrides"""
    template = ViewPageTemplateFile("templates/spec_components.pt")

    def __call__(self):
        if self.request.form.get("save"):
            CheckAuthenticator(self.request)
            if not api.security.check_permission(ModifyPortalContent,
                                                 self.context):
                raise api.APIError("Not allowed")
            self.save()
            api.get_tool("plone_utils").addPortalMessage(_(u"Saved"))
            return self.request.response.redirect(
                api.get_url(self.context) + "/components")
        return self.template()

    def rows(self):
        """One row per component with limits of the tests in this spec"""
        current = load_json(self.context, SPEC_COMPONENTS_FIELD)
        out = []
        for rr in self.context.getResultsRange():
            service = api.get_object(rr.get("uid") or "", default=None)
            if service is None:
                continue
            kw = service.getKeyword()
            interims = dict((i["keyword"], i) for i in service_interims(service))
            for comp, cfg in sorted(load_json(service,
                                              COMPONENTS_FIELD).items()):
                if cfg.get("role") == "raw" and not (cfg.get("min") or
                                                    cfg.get("max")):
                    continue
                override = current.get(kw, {}).get(comp, {})
                out.append({
                    "service": api.get_title(service), "skw": kw,
                    "keyword": comp,
                    "title": interims.get(comp, {}).get("title") or comp,
                    "role": dict(ROLES).get(cfg.get("role"), u""),
                    "default": limit_text(cfg.get("min"), cfg.get("max")),
                    "min": override.get("min", u""),
                    "max": override.get("max", u"")})
        return out

    def save(self):
        form, data = self.request.form, {}
        for row in self.rows():
            key = u"{}__{}".format(row["skw"], row["keyword"])
            low = form.get("min_" + key, u"").strip()
            high = form.get("max_" + key, u"").strip()
            if low or high:
                data.setdefault(row["skw"], {})[row["keyword"]] = {
                    "min": low, "max": high}
        save_json(self.context, SPEC_COMPONENTS_FIELD, data)
