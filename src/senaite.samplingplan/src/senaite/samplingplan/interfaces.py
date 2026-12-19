from bika.lims.interfaces import IBikaLIMS
from senaite.core.interfaces import ISenaiteCore
from zope.interface import Interface


class ISamplingPlanLayer(IBikaLIMS, ISenaiteCore):
    """Browser layer of this add-on. Inherits from the core layers, so views
    registered for it win over the core `ar_add` / `ajax_ar_add` views.
    """


class ISamplingPlans(Interface):
    """Marker for the Sampling Plans setup folder"""


class ISamplingPlan(Interface):
    """Marker for a Sampling Plan"""
