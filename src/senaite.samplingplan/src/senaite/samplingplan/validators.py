from bika.lims import api
from Products.validation import validation
from Products.validation.interfaces.IValidator import IValidator
from senaite.samplingplan.subscribers import get_applied
from senaite.samplingplan.subscribers import get_batch_client
from zope.interface import implementer


def first_uid(value):
    """Returns the first UID of a reference widget value (UIDs per line)"""
    if isinstance(value, (list, tuple)):
        value = value and value[0] or ""
    value = (value or "").strip().split("\r\n")[0].strip()
    return value if api.is_uid(value) else ""


@implementer(IValidator)
class SamplingPlanValidator(object):
    """Validates the Sampling Plan field of a Batch:

    - a Client must be set (samples always live inside a client)
    - a client-bound plan only works for that client
    - the plan cannot be changed once its samples were created
    """
    name = "samplingplanvalidator"

    def __call__(self, value, *args, **kwargs):
        instance = kwargs["instance"]
        request = kwargs.get("REQUEST") or api.get_request()
        translate = instance.translate

        plan_uid = first_uid(value)
        applied = get_applied(instance)
        if applied and applied.get("plan") != plan_uid:
            return translate(
                u"The Sampling Plan cannot be changed: its samples were "
                u"already created")
        if not plan_uid:
            return True

        plan = api.get_object(plan_uid, default=None)
        if plan is None:
            return translate(u"Sampling Plan not found")
        if not plan.getRows():
            return translate(u"The selected Sampling Plan has no samples")

        client_uid = first_uid(request.form.get("Client"))
        if not client_uid:
            client = get_batch_client(instance)
            client_uid = client and api.get_uid(client) or ""
        if not client_uid:
            return translate(
                u"A Client is required to log in the samples of the plan")

        plan_client = plan.getRawClient()
        if plan_client and plan_client != client_uid:
            return translate(
                u"The selected Sampling Plan belongs to another client")
        return True


validation.register(SamplingPlanValidator())
