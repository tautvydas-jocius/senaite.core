# test data: receive IBU sample of B-003, enter in-spec results, submit + verify
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site); site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from bika.lims.workflow import doActionFor
from DateTime import DateTime

setup = api.get_bika_setup()
old_self = setup.getSelfVerificationEnabled()
setup.setSelfVerificationEnabled(True)  # restored below
batch = api.get_object(api.search({"portal_type": "Batch", "getId": "B-004"}, "senaite_catalog")[0])
for s in batch.getAnalysisRequests():
    if not api.get_id(s).startswith("IBU"):
        continue
    spec = [api.get_object(b) for b in api.search({"portal_type": "AnalysisSpec", "title": "Release spec - SKU-2002 Ibuprofen 200 mg tablets"}, "senaite_catalog_setup")][0]
    s.setSpecification(spec)
    s.setDateSampled(DateTime() - 1)
    s.setSampler("admin")
    print("sample: %s %s" % doActionFor(s, "sample"))
    print("receive: %s %s" % doActionFor(s, "receive"))
    for a in s.getAnalyses(full_objects=True):
        rr = a.getResultsRange() or {}
        lo, hi = rr.get("min"), rr.get("max")
        try:
            val = (float(lo) + float(hi)) / 2 if lo not in (None, "") and hi not in (None, "") \
                else float(hi) * 0.5 if hi not in (None, "") else float(lo) + 1 if lo not in (None, "") else 1
        except ValueError:
            val = 1
        if a.getResultOptions():
            val = a.getResultOptions()[0]["ResultValue"]
        if a.getKeyword() == "IMPTOT" and hi not in (None, ""):
            val = float(hi) * 2  # deliberately out of specification
        a.setResult(str(val))
        ok1 = doActionFor(a, "submit")[0]
        ok2 = doActionFor(a, "verify")[0]
        print("%-8s %-10s range=%s-%s submit=%s verify=%s state=%s" % (
            a.getKeyword(), val, lo, hi, ok1, ok2, api.get_review_status(a)))
setup.setSelfVerificationEnabled(old_self)
transaction.commit()
