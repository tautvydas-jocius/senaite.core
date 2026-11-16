import copy

from archetypes.schemaextender.field import ExtensionField
from archetypes.schemaextender.interfaces import IBrowserLayerAwareExtender
from archetypes.schemaextender.interfaces import ISchemaExtender
from archetypes.schemaextender.interfaces import ISchemaModifier
from bika.lims.browser.fields import UIDReferenceField
from bika.lims.browser.widgets import SelectionWidget
from bika.lims.interfaces import IAnalysisRequest
from bika.lims.interfaces import IBatch
from bika.lims.browser.widgets import DateTimeWidget
from Products.Archetypes.Field import StringField
from senaite.core.browser.fields.datetime import DateTimeField
from Products.Archetypes.Widget import StringWidget
from Products.CMFCore import permissions
from senaite.core.browser.widgets.referencewidget import ReferenceWidget
from senaite.core.catalog import SETUP_CATALOG
from senaite.samplingplan import _
from senaite.samplingplan.interfaces import ISamplingPlanLayer
from zope.component import adapts
from zope.interface import implements

FIELD_NAME = "SamplingPlan"


class ExtUIDReferenceField(ExtensionField, UIDReferenceField):
    """UID reference field usable with archetypes.schemaextender"""


class ExtStringField(ExtensionField, StringField):
    """String field usable with archetypes.schemaextender"""


class ReadOnlyDateField(ExtensionField, DateTimeField):
    """Read-only date shown with the core date widget (header-safe);
    value comes from `source(instance)`, nothing is stored"""

    def __init__(self, name, source, **kwargs):
        super(ReadOnlyDateField, self).__init__(name, **kwargs)
        self.source = source

    def get(self, instance, **kwargs):
        return self.source(instance)

    def set(self, instance, value, **kwargs):
        pass

    def checkPermission(self, mode, instance):
        # header shows edit mode whenever "edit" is allowed
        if mode in ("w", "edit"):
            return False
        return super(ReadOnlyDateField, self).checkPermission(mode, instance)


def read_only(field):
    """Copy of `field` that is never editable (header renders it as view)"""
    field = copy.copy(field)
    check = field.checkPermission
    field.checkPermission = lambda mode, instance: (
        mode not in ("w", "edit") and check(mode, instance))
    return field


def read_only_date(name, label, description, source):
    return ReadOnlyDateField(
        name, source,
        read_permission=permissions.View,
        write_permission=permissions.ManagePortal,
        widget=DateTimeWidget(
            label=label,
            description=description,
            visible={"add": "invisible", "edit": "visible",
                     "view": "visible", "header_table": "visible"},
        ),
    )


# ponytail: fixed list, make it a setup vocabulary if units grow
AMOUNT_UNITS = ("", "g", "mg", "kg", "mL", "L", "pcs")
SAMPLE_VISIBLE = {"add": "edit", "edit": "visible", "view": "visible",
                  "header_table": "visible"}


class BatchPlanField(ExtUIDReferenceField):
    """Batch Sampling Plan field. Setting it (form, JSON API create/update)
    schedules the plan's sample login for the end of the transaction, when
    all other fields (Client!) are set as well.
    """

    def set(self, instance, value, **kwargs):
        super(BatchPlanField, self).set(instance, value, **kwargs)
        if value:
            from senaite.samplingplan.subscribers import schedule_apply_plan
            schedule_apply_plan(instance)


class BatchSchemaExtender(object):
    """Adds the optional Sampling Plan to the Batch add/edit form"""
    layer = ISamplingPlanLayer
    implements(ISchemaExtender, IBrowserLayerAwareExtender)
    adapts(IBatch)

    fields = [
        BatchPlanField(
            FIELD_NAME,
            required=False,
            allowed_types=("SamplingPlan", ),
            validators=("samplingplanvalidator", ),
            read_permission=permissions.View,
            write_permission=permissions.ModifyPortalContent,
            widget=ReferenceWidget(
                label=_(u"label_batch_samplingplan", default=u"Sampling Plan"),
                description=_(
                    u"description_batch_samplingplan",
                    default=u"Optional. On save, the samples of the plan are "
                            u"logged in automatically for this batch. "
                            u"Requires a Client. Cannot be changed once the "
                            u"samples were created"),
                catalog=SETUP_CATALOG,
                query={
                    "portal_type": "SamplingPlan",
                    "is_active": True,
                    "sort_on": "sortable_title",
                    "sort_order": "ascending",
                },
                columns=[
                    {"name": "Title", "label": _(u"Name")},
                    {"name": "Description", "label": _(u"Description")},
                ],
            ),
        ),
    ]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields


class SampleSchemaExtender(object):
    """Keeps a hidden link from the sample to the plan it was created from.

    It is set by `crar` (through `_processForm`) BEFORE the initial workflow
    state is chosen, so the sampling workflow patch can read it.
    """
    layer = ISamplingPlanLayer
    implements(ISchemaExtender, IBrowserLayerAwareExtender)
    adapts(IAnalysisRequest)

    fields = [
        ExtUIDReferenceField(
            FIELD_NAME,
            required=False,
            allowed_types=("SamplingPlan", ),
            read_permission=permissions.View,
            write_permission=permissions.ModifyPortalContent,
            widget=StringWidget(
                label=_(u"label_sample_samplingplan", default=u"Sampling Plan"),
                visible=False,
            ),
        ),
        ExtStringField(
            "Amount",
            required=False,
            validators=("isDecimal",),
            read_permission=permissions.View,
            write_permission=permissions.ModifyPortalContent,
            widget=StringWidget(
                label=_(u"Amount"),
                description=_(u"Sample amount taken"),
                size=8,
                visible=SAMPLE_VISIBLE,
                render_own_label=True,
            ),
        ),
        ExtStringField(
            "AmountUnit",
            required=False,
            vocabulary=AMOUNT_UNITS,
            enforceVocabulary=True,
            read_permission=permissions.View,
            write_permission=permissions.ModifyPortalContent,
            widget=SelectionWidget(
                label=_(u"Amount unit"),
                format="select",
                visible=SAMPLE_VISIBLE,
                render_own_label=True,
            ),
        ),
        read_only_date("DateRegistered", _(u"Registered"),
                       _(u"Date the sample was registered"),
                       lambda sample: sample.created()),
        read_only_date("DateCompleted", _(u"Sample completed"),
                       _(u"Date all results were verified"),
                       lambda sample: sample.getDateVerified()),
    ]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields


class SampleFormModifier(object):
    """Lab wording on the sample: the Analysis Specification is the Product
    (one spec per product); Batch is a read-only link in the header (set by
    the batch / sampling plan, not by hand)."""
    layer = ISamplingPlanLayer
    implements(ISchemaModifier, IBrowserLayerAwareExtender)
    adapts(IAnalysisRequest)

    def __init__(self, context):
        self.context = context

    def fiddle(self, schema):
        if "Specification" in schema:
            widget = copy.copy(schema["Specification"].widget)
            widget.label = _(u"Product")
            widget.description = _(
                u"Product specification; its limits apply to the results")
            schema["Specification"].widget = widget
        if "Batch" in schema:
            # set by the batch / sampling plan, never by hand
            field = read_only(schema["Batch"])
            field.widget = copy.copy(field.widget)
            field.widget.display_template = (
                "<a href='${url}'>${getId} ${Title}</a>")
            schema["Batch"] = field
        return schema
