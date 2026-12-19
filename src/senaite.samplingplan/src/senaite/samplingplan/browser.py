import collections

from bika.lims import api
from bika.lims.browser.analysisrequest import AnalysisRequestAddView
from bika.lims.browser.analysisrequest import ajaxAnalysisRequestAddView
from bika.lims.utils import get_link
from bika.lims.utils import get_link_for
from Products.CMFCore.permissions import AddPortalContent
from Products.CMFCore.permissions import ModifyPortalContent
from senaite.app.listing import ListingView
from senaite.core.catalog import SETUP_CATALOG
from senaite.samplingplan import ROW_BLOCKLIST
from senaite.samplingplan import _


class SamplingPlanFormMixin(object):
    """Turns the sample add form into the Sampling Plan editor.

    Columns are the plan rows. The visible fields are the ones configured in
    the sample add form ("Manage form fields"), minus ROW_BLOCKLIST.
    """

    @property
    def plan_rows(self):
        if getattr(self, "_plan_rows", None) is None:
            self._plan_rows = self.context.getRows()
        return self._plan_rows

    def get_ar_count(self):
        if self.request.form.get("ar_count"):
            return super(SamplingPlanFormMixin, self).get_ar_count()
        return max(len(self.plan_rows), 1)

    def get_client(self):
        return self.context.getClient()

    def get_batch(self):
        return None

    def get_sample(self):
        return None

    def get_default_contact(self, client=None):
        return None

    def is_field_visible(self, field):
        if field.getName() in ROW_BLOCKLIST:
            return False
        return super(SamplingPlanFormMixin, self).is_field_visible(field)

    def get_fields_with_visibility(self, visibility, mode="add"):
        fields = super(SamplingPlanFormMixin, self).get_fields_with_visibility(
            visibility, mode)
        if visibility != "hidden":
            return fields
        # keep the (plan) client as hidden input: the form JS filters
        # sample points, templates, etc. by it
        fields = [f for f in fields if f.getName() not in ROW_BLOCKLIST]
        client = self.get_ar().getField("Client")
        return fields + [client]

    def generate_fieldvalues(self, count=1):
        out = super(SamplingPlanFormMixin, self).generate_fieldvalues(count)
        for arnum, row in enumerate(self.plan_rows[:count]):
            for name, value in row.items():
                out["{}-{}".format(name, arnum)] = value
        return out

    def get_service_uid_from(self, analysis):
        # plan rows store service UIDs, samples store analyses
        if api.is_uid(analysis):
            return analysis
        return super(SamplingPlanFormMixin, self).get_service_uid_from(analysis)


class SamplingPlanEditView(SamplingPlanFormMixin, AnalysisRequestAddView):
    """`ar_add` on a Sampling Plan: same form, same columns, saves rows"""


class ajaxSamplingPlanView(SamplingPlanFormMixin, ajaxAnalysisRequestAddView):
    """`ajax_ar_add` on a Sampling Plan. Only `submit` differs: the records
    are stored as plan rows, no samples are created.
    """

    def ajax_submit(self):
        if not api.security.check_permission(ModifyPortalContent,
                                             self.context):
            return {"errors": {"message": "Not allowed", "fielderrors": {}}}

        fields = dict((f.getName(), f) for f in self.get_ar_fields())
        tmp_sample = self.get_ar()
        analyses_required = self.analyses_required()

        rows = []
        fielderrors = {}
        for num, record in enumerate(self.get_records()):
            row = {}
            for name in record.keys():
                field = fields.get(name)
                if field is None or name in ROW_BLOCKLIST:
                    continue
                if record.get(name) in ("", None, []):
                    continue
                value, msgs = field.widget.process_form(
                    tmp_sample, field, record)
                if value in ("", None, [], {}):
                    continue
                row[name] = value

            # empty column, or only the NumSamples default left
            if not set(row.keys()) - {"NumSamples", "Priority"}:
                continue

            if not row.get("SampleType"):
                fielderrors["SampleType-{}".format(num)] = \
                    self.context.translate(_(u"Sample Type is required"))
            if analyses_required and not row.get("Analyses"):
                fielderrors["Analyses-{}".format(num)] = \
                    self.context.translate(_(u"Select at least one analysis"))
            rows.append(row)

        if fielderrors:
            return {"errors": {"message": "", "fielderrors": fielderrors}}
        if not rows:
            return {"errors": {
                "message": self.context.translate(
                    _(u"The plan needs at least one sample")),
                "fielderrors": {}}}

        self.context.setRows(rows)
        self.context.reindexObject()
        self.context.plone_utils.addPortalMessage(
            _(u"Sampling Plan saved: ${count} sample definition(s)",
              mapping={"count": len(rows)}))
        return {"redirect_to": api.get_url(self.context) + "/ar_add"}


class SamplingPlansView(ListingView):
    """Listing of the Sampling Plans setup folder"""

    def __init__(self, context, request):
        super(SamplingPlansView, self).__init__(context, request)
        self.catalog = SETUP_CATALOG
        self.show_select_column = True
        self.contentFilter = {
            "portal_type": "SamplingPlan",
            "sort_on": "sortable_title",
            "sort_order": "ascending",
            "path": {"query": api.get_path(context), "level": 0},
        }
        self.context_actions = {
            _(u"Add"): {
                "url": "++add++SamplingPlan",
                "permission": AddPortalContent,
                "icon": "senaite_theme/icon/plus",
            }
        }
        self.title = self.context.translate(_(u"Sampling Plans"))
        self.icon = api.get_icon("SampleTemplates", html_tag=False)
        self.columns = collections.OrderedDict((
            ("Title", {"title": _(u"Sampling Plan"),
                       "index": "sortable_title"}),
            ("Description", {"title": _(u"Description"), "toggle": True}),
            ("Client", {"title": _(u"Client"), "toggle": True}),
            ("Samples", {"title": _(u"Samples"), "toggle": True}),
        ))
        keys = self.columns.keys()
        self.review_states = [
            {"id": "default", "title": _(u"Active"),
             "contentFilter": {"is_active": True}, "columns": keys},
            {"id": "inactive", "title": _(u"Inactive"),
             "contentFilter": {"is_active": False}, "columns": keys},
            {"id": "all", "title": _(u"All"),
             "contentFilter": {}, "columns": keys},
        ]

    def folderitem(self, obj, item, index):
        obj = api.get_object(obj)
        # open the editor directly: the form JS derives its ajax URL from it
        item["replace"]["Title"] = get_link(
            api.get_url(obj) + "/ar_add", api.get_title(obj))
        client = obj.getClient()
        item["Client"] = client and api.get_title(client) or ""
        if client:
            item["replace"]["Client"] = get_link_for(client)
        item["Samples"] = obj.getNumberOfSamples()
        return item

