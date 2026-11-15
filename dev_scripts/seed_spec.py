import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site); site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
specs = [api.get_object(b) for b in api.search({"portal_type": "AnalysisSpec"}, "senaite_catalog_setup")]
print("specs: %s" % [(api.get_title(s)) for s in specs])
spec = [s for s in specs if api.get_title(s) == "Release spec - SKU-2002 Ibuprofen 200 mg tablets"][0]
s = api.get_object(api.search({"portal_type": "AnalysisRequest", "getId": "IBU-0018"}, "senaite_catalog_sample")[0])
s.setSpecification(spec)
for a in s.getAnalyses(full_objects=True):
    rr = a.getResultsRange() or {}
    print("%-8s result=%s min=%s max=%s" % (a.getKeyword(), a.getResult(), rr.get("min"), rr.get("max")))
transaction.commit()
