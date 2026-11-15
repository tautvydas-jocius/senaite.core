from bika.lims import api
from bika.lims.content.analysisrequest import AnalysisRequest
from senaite.samplingplan import logger
from senaite.samplingplan.extender import FIELD_NAME

_original = AnalysisRequest.getSamplingWorkflowEnabled


def get_sample_plan(sample):
    """Returns the Sampling Plan the sample was created from, if any"""
    field = sample.getField(FIELD_NAME)
    if not field:
        # extender not active (request without the add-on layer)
        return None
    uid = field.getRaw(sample)
    return api.get_object(uid, default=None) if uid else None


def getSamplingWorkflowEnabled(self):
    """Plan samples follow the plan's 'Samples collected by the laboratory'
    flag, even when the global sampling workflow is disabled.
    Every other sample keeps the core behaviour (template, then setup).
    """
    plan = get_sample_plan(self)
    if plan is not None:
        return plan.getSamplingRequired()
    return _original(self)


def apply():
    AnalysisRequest.getSamplingWorkflowEnabled = getSamplingWorkflowEnabled
    logger.info("Patched AnalysisRequest.getSamplingWorkflowEnabled")
