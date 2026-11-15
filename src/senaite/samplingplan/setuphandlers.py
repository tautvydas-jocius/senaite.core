from bika.lims import api
from senaite.core.setuphandlers import add_dexterity_items
from senaite.core.upgrade.utils import permanently_allow_type_for
from senaite.samplingplan import logger


def post_install(context):
    """Setup folders (= setup cards) and allow certificates inside batches
    """
    setup = api.get_senaite_setup()
    add_dexterity_items(setup, [
        ("samplingplans", "Sampling Plans", "SamplingPlans"),
        ("certificatetemplates", "Certificate Templates",
         "CertificateTemplates"),
    ])
    # top-level Analyses worklist, placed after Samples in the navigation
    portal = api.get_portal()
    add_dexterity_items(portal, [("analyses", "Analyses", "AnalysesFolder")])
    if "samples" in portal.objectIds():
        portal.moveObjectToPosition(
            "analyses", portal.getObjectPosition("samples") + 1)
        portal.plone_utils.reindexOnReorder(portal)
    fti = api.get_tool("portal_types").get("Batch")
    if "BatchCertificate" not in fti.allowed_content_types:
        permanently_allow_type_for("Batch", "BatchCertificate")
    logger.info("senaite.samplingplan setup done")
