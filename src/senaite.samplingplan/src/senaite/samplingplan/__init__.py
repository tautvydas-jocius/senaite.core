import logging

from zope.i18nmessageid import MessageFactory

PRODUCT_NAME = "senaite.samplingplan"
logger = logging.getLogger(PRODUCT_NAME)
_ = MessageFactory("senaite.samplingplan")

# Sample add form fields that are NOT stored in a plan row. They depend on
# the batch/client/moment the plan is invoked, not on the plan itself.
ROW_BLOCKLIST = (
    "Client",
    "Contact",
    "CCContact",
    "CCEmails",
    "Batch",
    "DateSampled",
    "SamplingDate",
    "ClientSampleID",
    "ClientOrderNumber",
    "ClientReference",
    "PrimaryAnalysisRequest",
    "Sample",
    "SamplingPlan",
    "_ARAttachment",
    "attachments",
)


def initialize(context):
    """Zope 2 product initializer: register the validator, apply patches"""
    from senaite.samplingplan import validators  # noqa: registers validator
    from senaite.samplingplan import patches
    patches.apply()
