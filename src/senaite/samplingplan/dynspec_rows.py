# -*- coding: utf-8 -*-
"""Edit the rows of a Dynamic Analysis Specification in a form.

The core keeps the rows in an uploaded Excel file and matches them by
Keyword + any other column (SamplePoint, SampleType, Method...). This form
reads and rewrites that same file, so the core matching is unchanged.
Component limits are rows with the keyword TEST.COMPONENT.
"""
from StringIO import StringIO

from bika.lims import api
from openpyxl import Workbook
from plone.namedfile.file import NamedBlobFile
from plone.protect import CheckAuthenticator
from Products.CMFCore.permissions import ModifyPortalContent
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from senaite.core.catalog import SETUP_CATALOG
from senaite.core.content.dynamicanalysisspec import REQUIRED_COLUMNS
from senaite.samplingplan import _
from senaite.samplingplan.component_rules import component_keyword
from senaite.samplingplan.components import component_roles
from zope.event import notify
from zope.lifecycleevent import ObjectModifiedEvent

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DEFAULT_HEADER = ["Keyword", "SamplePoint", "min", "max", "warn_min",
                  "warn_max"]
# columns with a value list: column -> portal type
CHOICES = {"SamplePoint": "SamplePoint", "SampleType": "SampleType",
           "Method": "Method"}


def write_xlsx(header, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for row in rows:
        ws.append([row.get(col) or None for col in header])
    out = StringIO()
    wb.save(out)
    return out.getvalue()


class DynamicSpecRowsView(BrowserView):
    template = ViewPageTemplateFile("templates/dynspec_rows.pt")

    def __call__(self):
        form = self.request.form
        if form.get("save"):
            CheckAuthenticator(self.request)
            if not self.can_edit():
                raise api.APIError("Not allowed")
            self.save()
            api.get_tool("plone_utils").addPortalMessage(_(u"Saved"))
            return self.request.response.redirect(
                api.get_url(self.context) + "/rows")
        return self.template()

    def can_edit(self):
        return api.security.check_permission(ModifyPortalContent,
                                             self.context)

    def header(self):
        header = [h for h in self.context.get_header() if h]
        return header or list(DEFAULT_HEADER)

    def rows(self):
        return self.context.get_specs()

    def keywords(self):
        """Test keywords + TEST.COMPONENT keywords, for the Keyword list"""
        out = []
        for brain in api.search({"portal_type": "AnalysisService",
                                 "is_active": True,
                                 "sort_on": "sortable_title"}, SETUP_CATALOG):
            service = api.get_object(brain)
            kw = service.getKeyword()
            out.append((kw, api.get_title(service)))
            for comp in sorted(component_roles(service)):
                out.append((component_keyword(kw, comp), u"{} - {}".format(
                    api.get_title(service), comp)))
        return out

    def choices(self, column):
        portal_type = CHOICES.get(column)
        if not portal_type:
            return []
        return [api.get_title(b) for b in api.search(
            {"portal_type": portal_type, "is_active": True,
             "sort_on": "sortable_title"}, SETUP_CATALOG)]

    def save(self):
        form = self.request.form
        header = self.header()
        new_col = (form.get("new_column") or "").strip()
        if new_col and new_col not in header:
            header.append(new_col)
        rows = []
        for record in form.get("rows") or []:
            if record.get("delete"):
                continue
            row = dict((col, (record.get(col) or "").strip())
                       for col in header)
            if row.get("Keyword"):
                rows.append(row)
        for col in REQUIRED_COLUMNS:
            if col not in header:
                header.append(col)
        old = self.context.specs_file
        self.context.specs_file = NamedBlobFile(
            data=write_xlsx(header, rows),
            filename=getattr(old, "filename", None) or u"specification.xlsx",
            contentType=XLSX)
        notify(ObjectModifiedEvent(self.context))
        self.context.reindexObject()
