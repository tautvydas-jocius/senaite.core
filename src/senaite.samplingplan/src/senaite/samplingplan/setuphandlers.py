from bika.lims import api
from senaite.core.setuphandlers import add_dexterity_items
from senaite.samplingplan import logger


def post_install(context):
    """Creates the Sampling Plans folder in the SENAITE setup (= setup card)
    """
    setup = api.get_senaite_setup()
    add_dexterity_items(setup, [
        ("samplingplans", "Sampling Plans", "SamplingPlans"),
    ])
    logger.info("Sampling Plans folder ready at {}".format(
        api.get_path(setup.samplingplans)))
