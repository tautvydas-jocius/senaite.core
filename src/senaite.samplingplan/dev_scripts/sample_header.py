# bin/instance run: set the sample header fields (same registry records the
# native "Manage sample fields" screen writes). APPLY=1 to write.
import os
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from senaite.core.registry import set_registry_record

# Specification is labelled "Product" (extender.SampleFormModifier)
PROMINENT = ["Specification", "SampleType", "Batch"]
STANDARD = ["DateRegistered", "DateSampled", "DateReceived", "DateCompleted",
            "DatePublished", "Amount", "AmountUnit", "Container"]
sample = site.clients.objectValues()[0].objectValues("AnalysisRequest")[0]
from zope.interface import alsoProvides
from senaite.samplingplan.interfaces import ISamplingPlanLayer
from senaite.core.browser.samples.manage_sample_fields import \
    ManageSampleFieldsView
alsoProvides(app.REQUEST, ISamplingPlanLayer)  # extension fields
mv = ManageSampleFieldsView(sample, app.REQUEST)
names = list(mv.fields.keys())
missing = [n for n in PROMINENT + STANDARD if n not in names]
print("fields known:", sorted(names))
print("missing (skipped):", missing)
PROMINENT = [n for n in PROMINENT if n in names]
STANDARD = [n for n in STANDARD if n in names]
missing = []
print("containers:", len(api.search({"portal_type": ["SampleContainer", "Container"]}, "senaite_catalog_setup")))
if os.environ.get("APPLY") and not missing:
    keep = set(PROMINENT + STANDARD)
    set_registry_record("sampleheader_prominent_fields", PROMINENT)
    set_registry_record("sampleheader_standard_fields",
                        STANDARD + [n for n in names if n not in keep])
    set_registry_record("sampleheader_field_visibility",
                        dict((n, n in keep) for n in names))
    # Analysis Specifications setup card = Products in this lab
    specs = site.bika_setup.bika_analysisspecs
    specs.setTitle("Products")
    specs.reindexObject()
    transaction.commit()
    print("APPLIED")
