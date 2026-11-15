# bin/instance run: submit the demo analysis in an aborted transaction,
# check SST guard + frozen limits (nothing is committed)
import transaction
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from AccessControl.SecurityManagement import newSecurityManager
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from bika.lims.workflow import doActionFor, isTransitionAllowed
from senaite.samplingplan import components
an = site.unrestrictedTraverse("clients/client-1/NACL-0001/ASSAYHPLC")
an.setInterimValue("SST_RSD", "1.5")
print("allowed with SST fail:", isTransitionAllowed(an, "submit"))
an.setInterimValue("SST_RSD", "0.8")
print("allowed with SST ok:", isTransitionAllowed(an, "submit"))
print("submit:", doActionFor(an, "submit")[0], api.get_review_status(an))
print("frozen RSD max:", getattr(an, components.FROZEN, {}).get("SST_RSD", {}).get("max"))
transaction.abort()
