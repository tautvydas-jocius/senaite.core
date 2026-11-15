from archetypes.schemaextender.field import ExtensionField
from archetypes.schemaextender.interfaces import IBrowserLayerAwareExtender
from archetypes.schemaextender.interfaces import ISchemaExtender
from bika.lims.browser.fields import UIDReferenceField
from bika.lims.interfaces import IAnalysisRequest
from bika.lims.interfaces import IAnalysisService
from bika.lims.interfaces import IAnalysisSpec
from bika.lims.interfaces import IBatch
from Products.Archetypes.Field import TextField
from Products.Archetypes.Widget import StringWidget
from Products.Archetypes.Widget import TextAreaWidget
from Products.CMFCore import permissions
from senaite.core.browser.widgets.referencewidget import ReferenceWidget
from senaite.core.catalog import SETUP_CATALOG
from senaite.samplingplan import _
from senaite.samplingplan.interfaces import ISamplingPlanLayer
from zope.component import adapts
from zope.interface import implements

FIELD_NAME = "SamplingPlan"
COMPONENTS_FIELD = "ComponentLimits"
SPEC_COMPONENTS_FIELD = "ComponentSpecs"


class ExtUIDReferenceField(ExtensionField, UIDReferenceField):
    """UID reference field usable with archetypes.schemaextender"""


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
    ]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields


class ExtTextField(ExtensionField, TextField):
    """Text field usable with archetypes.schemaextender"""


def json_field(name, label):
    """Hidden JSON text field, edited in the Components tab. Being a schema
    field, changes show up in the audit log"""
    return ExtTextField(
        name, required=False, default=u"",
        read_permission=permissions.View,
        write_permission=permissions.ModifyPortalContent,
        widget=TextAreaWidget(label=label, visible=False))


class ServiceComponentsExtender(object):
    """Component roles + default limits of a test (keyed by interim keyword).
    Not layer aware: guards and scripts run without the browser layer."""
    implements(ISchemaExtender)
    adapts(IAnalysisService)

    fields = [json_field(COMPONENTS_FIELD, _(u"Components"))]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields


class SpecComponentsExtender(ServiceComponentsExtender):
    """Per-product component limit overrides of a specification"""
    adapts(IAnalysisSpec)

    fields = [json_field(SPEC_COMPONENTS_FIELD, _(u"Component limits"))]
