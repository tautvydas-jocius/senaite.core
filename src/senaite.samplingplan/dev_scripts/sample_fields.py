# bin/instance run: show / set sample add form field visibility (ar_add_manage)
# usage: APPLY=1 to write; KEEP = fields to keep visible (required ones always stay)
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
KEEP = {"SampleType", "DateSampled", "Amount", "AmountUnit", "Container"}
from zope.interface import alsoProvides
from senaite.samplingplan.interfaces import ISamplingPlanLayer
alsoProvides(app.REQUEST, ISamplingPlanLayer)  # extension fields
from bika.lims.browser.analysisrequest import AnalysisRequestManageView
mv = AnalysisRequestManageView(site.clients, app.REQUEST)
fields = mv.get_fields_with_visibility("edit", "add") + mv.get_fields_with_visibility("hidden", "add")
for f in fields:
    print("%-28s required=%-5s visible=%s" % (f.getName(), bool(f.required), mv.is_field_visible(f)))
if os.environ.get("APPLY"):
    vis = dict((f.getName(), f.getName() in KEEP or bool(f.required)) for f in fields)
    mv.set_field_visibility(vis)
    transaction.commit()
    print("APPLIED, visible now:", sorted(k for k, v in vis.items() if v))
