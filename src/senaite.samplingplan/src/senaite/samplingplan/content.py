from copy import deepcopy

from AccessControl import ClassSecurityInfo
from bika.lims import api
from bika.lims.interfaces import IAuditable
from bika.lims.interfaces import IDeactivable
from bika.lims.interfaces import IDoNotSupportSnapshots
from plone.autoform import directives
from plone.supermodel import model
from Products.CMFCore import permissions
from senaite.core.catalog import CLIENT_CATALOG
from senaite.core.catalog import SETUP_CATALOG
from senaite.core.content.base import Container
from senaite.core.interfaces import IHideActionsMenu
from senaite.core.schema import UIDReferenceField
from senaite.core.z3cform.widgets.uidreference import UIDReferenceWidgetFactory
from senaite.samplingplan import _
from senaite.samplingplan.interfaces import ISamplingPlan
from senaite.samplingplan.interfaces import ISamplingPlans
from zope import schema
from zope.interface import implementer


class ISamplingPlansSchema(model.Schema):
    """Sampling Plans folder schema"""


@implementer(ISamplingPlans, ISamplingPlansSchema, IDoNotSupportSnapshots,
             IHideActionsMenu)
class SamplingPlans(Container):
    """Setup folder holding the Sampling Plans"""


class ISamplingPlanSchema(model.Schema):
    """Sampling Plan schema"""

    title = schema.TextLine(
        title=_(u"label_samplingplan_title", default=u"Name"),
        required=True)

    description = schema.Text(
        title=_(u"label_samplingplan_description", default=u"Description"),
        required=False)

    directives.widget(
        "client",
        UIDReferenceWidgetFactory,
        catalog=CLIENT_CATALOG,
        query={
            "portal_type": "Client",
            "is_active": True,
            "sort_on": "sortable_title",
            "sort_order": "ascending",
        },
        display_template="<a href='${url}'>${Title}</a>",
        columns=[
            {"name": "Title", "label": _(u"Name")},
            {"name": "getClientID", "label": _(u"Client ID")},
        ])
    client = UIDReferenceField(
        title=_(u"label_samplingplan_client", default=u"Client"),
        description=_(
            u"description_samplingplan_client",
            default=u"Restrict this plan to one client. Leave empty to make "
                    u"it available for batches of any client"),
        allowed_types=("Client", ),
        multi_valued=False,
        required=False)

    sampling_required = schema.Bool(
        title=_(u"label_samplingplan_sampling_required",
                default=u"Samples collected by the laboratory"),
        description=_(
            u"description_samplingplan_sampling_required",
            default=u"Samples created from this plan start in 'To be "
                    u"sampled'. The sampler enters the real sampling date"),
        default=True,
        required=False)

    # One record per sample add form column. Edited through the sample add
    # form itself (see browser.py), never through the Dexterity edit form.
    directives.omitted("rows")
    rows = schema.List(
        title=_(u"label_samplingplan_rows", default=u"Samples"),
        value_type=schema.Dict(),
        default=[],
        required=False)


@implementer(ISamplingPlan, ISamplingPlanSchema, IDeactivable, IAuditable)
class SamplingPlan(Container):
    """Definition of samples + tests that can be logged in at any time"""

    _catalogs = [SETUP_CATALOG]

    security = ClassSecurityInfo()

    @security.protected(permissions.View)
    def getRows(self):
        """Returns a copy of the stored rows, safe to modify by the caller"""
        return deepcopy(list(getattr(self, "rows", None) or []))

    @security.protected(permissions.ModifyPortalContent)
    def setRows(self, rows):
        # assign a new list, so the persistence machinery sees the change
        self.rows = [dict(row) for row in rows or []]

    @security.protected(permissions.View)
    def getRawClient(self):
        accessor = self.accessor("client", raw=True)
        return accessor(self) or ""

    @security.protected(permissions.View)
    def getClient(self):
        uid = self.getRawClient()
        return api.get_object(uid) if uid else None

    @security.protected(permissions.View)
    def getSamplingRequired(self):
        return bool(getattr(self, "sampling_required", True))

    @security.protected(permissions.View)
    def getNumberOfSamples(self):
        total = 0
        for row in self.getRows():
            total += api.to_int(row.get("NumSamples") or 1, default=1)
        return total
