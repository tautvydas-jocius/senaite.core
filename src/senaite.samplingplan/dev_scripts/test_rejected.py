import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site); site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from bika.lims.workflow import doActionFor
from senaite.samplingplan.cert_data import build_data
batch = api.get_object(api.search({"portal_type": "Batch", "getId": "B-004"}, "senaite_catalog")[0])
gran = [s for s in batch.getAnalysisRequests() if api.get_id(s).startswith("GRAN")][0]
setup = api.get_setup()
api.get_bika_setup().setRejectionReasons([{"checkbox": u"on", "textfield-0": u"Container broken"}])  # aborted below
print("rejection enabled: %s" % api.get_bika_setup().isRejectionWorkflowEnabled())
gran.setRejectionReasons([{"other": u"Container broken in transport"}])
print("reject: %s %s" % doActionFor(gran, "reject"))
tpl = api.get_senaite_setup().certificatetemplates.objectValues()[0]
data = build_data(batch, tpl)
print("samples: %s" % [s["id"] for s in data["samples"]])
print("rejected: %s" % [(r["id"], r["date_rejected"], r["reason"]) for r in data["rejected_samples"]])
print("conditions: %s" % [(c[0], c[1]) for c in data["conditions"]])
transaction.abort()  # test only: nothing persisted
print('aborted')
