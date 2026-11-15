# bin/instance run: installs/reinstalls the senaite.samplingplan profile
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

app = makerequest(app)  # noqa: F821 (provided by bin/instance run)
site = app.senaite
setSite(site)
admin = app.acl_users.getUserById("admin")
newSecurityManager(None, admin.__of__(app.acl_users))

site.portal_setup.runAllImportStepsFromProfile(
    "profile-senaite.samplingplan:default")
transaction.commit()

from bika.lims import api
setup = api.get_senaite_setup()
print("folder: %s" % api.get_path(setup.samplingplans))
print("types: %s" % [t for t in site.portal_types.objectIds() if "Sampling" in t])
print("wf: %s" % site.portal_workflow.getChainForPortalType("SamplingPlan"))
