import transaction
from bika.lims import api
from bika.lims.utils.analysisrequest import create_analysisrequest as crar
from DateTime import DateTime
from persistent.mapping import PersistentMapping
from Products.CMFPlone.utils import safe_unicode
from senaite.samplingplan import logger
from senaite.samplingplan.extender import FIELD_NAME
from zope.annotation.interfaces import IAnnotations

APPLIED_KEY = "senaite.samplingplan.applied"


def get_applied(batch):
    """Returns the record of the plan applied to the batch, or None"""
    return IAnnotations(batch).get(APPLIED_KEY)


def get_batch_plan(batch):
    field = batch.getField(FIELD_NAME)
    uid = field and field.getRaw(batch)
    return api.get_object(uid, default=None) if uid else None


def get_contact(client):
    """Contact for the plan samples. The Batch has no Contact field, so:

    1. the current user, if it is a contact of this client
    2. the only active contact of the client
    3. the first active contact of the client (by name)
    """
    contacts = sorted(client.getContacts(active=True), key=api.get_title)
    if not contacts:
        raise ValueError(
            "Client '{}' has no active contacts".format(api.get_title(client)))
    user = api.get_current_user()
    for contact in contacts:
        if contact.getUsername() == user.getId():
            return contact
    # ponytail: picks the first contact by name when the client has several;
    #           add a Contact field to the batch if labs need to choose
    return contacts[0]


def get_batch_client(batch):
    """Client folder holding the batch, else the Client field value.
    (JSON API sets the field but does not move the batch into the client)
    """
    client = batch.getClient()
    if client is None:
        client = batch.getField("Client").get(batch)
    return client


def create_plan_samples(batch, plan):
    client = get_batch_client(batch)
    if client is None:
        raise ValueError("Batch {} has a Sampling Plan but no Client".format(
            api.get_id(batch)))
    contact = get_contact(client)
    request = api.get_request()
    base = {
        "Client": api.get_uid(client),
        "Contact": api.get_uid(contact),
        "Batch": api.get_uid(batch),
        FIELD_NAME: api.get_uid(plan),
    }
    samples = []
    for row in plan.getRows():
        values = dict(row)
        num = api.to_int(values.pop("NumSamples", 1) or 1, default=1)
        values.update(base)
        for _ in range(max(num, 1)):
            # crar modifies the dict it gets: pass a fresh copy every time
            samples.append(crar(client, request, dict(values)))
    return samples


def schedule_apply_plan(batch):
    """Runs apply_plan once, right before the current transaction commits"""
    txn = transaction.get()
    if any(args and args[0] is batch
           for hook, args, kw in txn.getBeforeCommitHooks()
           if hook is apply_plan):
        return
    txn.addBeforeCommitHook(apply_plan, (batch, ))


def apply_plan(batch, event=None):
    """Logs in the samples of the batch's Sampling Plan, exactly once"""
    # re-fetch: the form moves the batch into the client folder after the
    # field was set, so the passed-in acquisition chain may be stale
    batch = api.get_object_by_uid(api.get_uid(batch), default=batch)
    if api.is_temporary(batch) or get_applied(batch):
        return
    plan = get_batch_plan(batch)
    if plan is None:
        return
    samples = create_plan_samples(batch, plan)
    IAnnotations(batch)[APPLIED_KEY] = PersistentMapping({
        "plan": api.get_uid(plan),
        "plan_title": api.get_title(plan),
        "samples": [api.get_uid(s) for s in samples],
        "date": DateTime().ISO8601(),
        "user": api.get_current_user().getId(),
    })
    ids = ", ".join(api.get_id(s) for s in samples)
    logger.info("Batch {}: plan '{}' created samples {}".format(
        api.get_id(batch), api.get_title(plan), ids))
    request = api.get_request()
    if request is not None and hasattr(batch, "plone_utils"):
        batch.plone_utils.addPortalMessage(
            u"Sampling Plan '{}': created samples {}".format(
                safe_unicode(api.get_title(plan)), safe_unicode(ids)))


def inherit_specification(sample, event=None):
    """Sample without a specification gets the one of its SKU (Sample Type),
    when that SKU has exactly one active specification. Covers the add form,
    sampling plans and samples created through the JSON API.
    """
    if sample.getRawSpecification():
        return
    sample_type = sample.getRawSampleType()
    if not sample_type:
        return
    brains = api.search({"portal_type": "AnalysisSpec",
                         "sampletype_uid": sample_type,
                         "is_active": True}, "senaite_catalog_setup")
    if len(brains) != 1:
        if brains:
            logger.warn("%s: %d active specs for its sample type, none "
                        "inherited" % (api.get_id(sample), len(brains)))
        return
    sample.setSpecification(api.get_object(brains[0]))
