# -*- coding: utf-8 -*-
"""Analyses worklist: every routine analysis in one listing, filterable,
with bulk "Assign to <analyst>" (sets the core Analysis.Analyst field)"""
import collections

from bika.lims import api
from bika.lims.utils import get_link
from bika.lims.utils import getUsers
from plone.supermodel import model
from senaite.app.listing import ListingView
from senaite.core.catalog import ANALYSIS_CATALOG
from senaite.core.catalog import SETUP_CATALOG
from senaite.core.content.base import Container
from senaite.core.permissions import ManageWorksheets
from senaite.samplingplan import _
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.interface import Interface
from zope.interface import implementer

OPEN_STATES = ["unassigned", "assigned"]
ANALYST_ROLES = ["Manager", "LabManager", "Analyst"]
# filter name -> catalog index
FILTERS = collections.OrderedDict((
    ("analyst", "getAnalyst"),
    ("service", "getServiceUID"),
    ("sampletype", "getSampleTypeUID"),
    ("client", "getClientUID"),
    ("sample", "getRequestID"),
))
COOKIE = "worklist_{}"


class IAnalysesFolder(Interface):
    """Marker for the top-level Analyses folder"""


class IAnalysesFolderSchema(model.Schema):
    """Analyses folder (holds nothing, shows the worklist)"""


@implementer(IAnalysesFolder, IAnalysesFolderSchema)
class AnalysesFolder(Container):
    """Top-level navigation entry for the analyses worklist"""


def get_analysts():
    """[(user id, full name)] of users who can do analyses"""
    return [(k, v) for k, v in getUsers(api.get_portal(), ANALYST_ROLES,
                                        allow_empty=False).items()]


class AnalysesWorklistView(ListingView):
    template = ViewPageTemplateFile("templates/worklist.pt")

    def __init__(self, context, request):
        super(AnalysesWorklistView, self).__init__(context, request)
        self.catalog = ANALYSIS_CATALOG
        self.contentFilter = {"portal_type": "Analysis",
                              "sort_on": "getDueDate",
                              "sort_order": "ascending"}
        self.show_search = False  # no text index on analyses
        self.show_select_column = True
        self.pagesize = 50
        self.title = _(u"Analyses")
        self.icon = api.get_icon("Analysis", html_tag=False)
        self.columns = collections.OrderedDict((
            ("Sample", {"title": _(u"Sample"), "index": "getRequestID"}),
            ("Title", {"title": _(u"Test"), "index": "sortable_title"}),
            ("SampleType", {"title": _(u"Sample type"), "toggle": True}),
            ("Client", {"title": _(u"Client"), "toggle": True}),
            ("Batch", {"title": _(u"Batch"), "toggle": True}),
            ("DueDate", {"title": _(u"Due"), "index": "getDueDate"}),
            ("state_title", {"title": _(u"Status"), "toggle": True}),
            ("Analyst", {"title": _(u"Analyst")}),
            ("Worksheet", {"title": _(u"Worksheet"), "toggle": False}),
            ("Result", {"title": _(u"Result"), "toggle": True}),
        ))

    def update(self):
        super(AnalysesWorklistView, self).update()
        self.analysts = collections.OrderedDict(get_analysts())
        me = api.get_current_user().getId()
        keys = self.columns.keys()
        custom = self.assign_transitions()
        open_ = {"review_state": OPEN_STATES}

        def state(id, title, query):
            return {"id": id, "title": title, "contentFilter": query,
                    "custom_transitions": custom, "columns": keys}

        self.review_states = [
            state("default", _(u"Open, not assigned"), dict(
                open_, getAnalyst={"not": self.analysts.keys() or ["-"]})),
            state("mine", _(u"Mine"), dict(open_, getAnalyst=me)),
            state("open", _(u"All open"), open_),
            state("to_be_verified", _(u"To be verified"),
                  {"review_state": "to_be_verified"}),
            state("all", _(u"All"), {}),
        ]
        self.filters = self.get_filters()
        for name, value in self.filters.items():
            if value:
                self.contentFilter[FILTERS[name]] = value

    def get_filters(self):
        """Filter values: from the filter form (saved as cookies, which the
        listing's ajax calls send along) else from the cookies"""
        form, out = self.request.form, {}
        submitted = "worklist_filter" in form
        for name in FILTERS:
            key = COOKIE.format(name)
            if submitted:
                value = (form.get(name) or "").strip()
                if value:
                    self.request.response.setCookie(key, value, path="/")
                else:
                    self.request.response.expireCookie(key, path="/")
            else:
                value = self.request.cookies.get(key, "")
            out[name] = value
        return out

    def can_assign(self):
        return api.security.check_permission(ManageWorksheets, self.portal)

    def assign_transitions(self):
        if not self.can_assign():
            return []
        url = "{}/assign_analyst?analyst=".format(api.get_url(self.context))
        out = [{"id": "assign_{}".format(uid),
                "title": u"{} {}".format(self.translate(_(u"Assign to")),
                                         api.safe_unicode(name)),
                "url": url + uid}
               for uid, name in self.analysts.items()]
        # ponytail: one button per analyst; switch to a picker past ~10
        out.append({"id": "clear_analyst", "title": _(u"Unassign"), "url": url,
                    "css_class": "btn-outline-secondary"})
        return out

    # --- filter form choices --------------------------------------------
    def setup_choices(self, portal_type):
        return [(api.get_uid(b), api.get_title(b)) for b in api.search(
            {"portal_type": portal_type, "is_active": True,
             "sort_on": "sortable_title"}, SETUP_CATALOG)]

    def client_choices(self):
        return [(api.get_uid(b), api.get_title(b)) for b in api.search(
            {"portal_type": "Client", "sort_on": "sortable_title"},
            "senaite_catalog_client")]

    def folderitem(self, obj, item, index):
        obj = api.get_object(obj)
        sample = obj.getRequest()
        item["replace"]["Sample"] = get_link(api.get_url(sample),
                                             api.get_id(sample))
        item["SampleType"] = api.get_title(obj.getSampleType()) \
            if obj.getSampleType() else ""
        item["Client"] = obj.getClientTitle() or ""
        batch = sample.getBatch()
        item["Batch"] = batch and api.get_id(batch) or ""
        if batch:
            item["replace"]["Batch"] = get_link(api.get_url(batch),
                                                api.get_id(batch))
        due = obj.getDueDate()
        item["DueDate"] = due and due.strftime("%Y-%m-%d %H:%M") or ""
        if due and due.isPast() and api.get_review_status(obj) in OPEN_STATES:
            item["replace"]["DueDate"] = u"<b class='text-danger'>{}</b>" \
                .format(item["DueDate"])
        analyst = obj.getAnalyst()
        item["Analyst"] = self.analysts.get(analyst, analyst)
        ws = obj.getWorksheet()
        item["Worksheet"] = ws and api.get_id(ws) or ""
        item["Result"] = obj.getFormattedResult(html=False) or ""
        return item


class AssignAnalystView(BrowserView):
    """Target of the "Assign to ..." listing buttons (POST, uids)"""

    def __call__(self):
        if not api.security.check_permission(ManageWorksheets,
                                             api.get_portal()):
            raise api.APIError("Not allowed")
        analyst = self.request.form.get("analyst", "")
        analysts = dict(get_analysts())
        if analyst and analyst not in analysts:
            raise api.APIError("Unknown analyst")
        uids = self.request.form.get("uids") or []
        if isinstance(uids, basestring):
            uids = uids.split(",")
        count = 0
        for uid in filter(api.is_uid, uids):
            obj = api.get_object(uid, default=None)
            if obj is None or api.get_portal_type(obj) != "Analysis":
                continue
            obj.getField("Analyst").set(obj, analyst)
            obj.reindexObject(idxs=["getAnalyst"])
            count += 1
        msg = _(u"${count} analyses assigned to ${name}",
                mapping={"count": count, "name": analysts.get(analyst)}) \
            if analyst else _(u"${count} analyses unassigned",
                              mapping={"count": count})
        api.get_tool("plone_utils").addPortalMessage(msg)
        return self.request.response.redirect(api.get_url(self.context))
