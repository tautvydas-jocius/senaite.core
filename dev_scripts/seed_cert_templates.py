# (re)sets the two demo certificate templates' rules + conditions (service UIDs)
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site); site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
folder = api.get_senaite_setup().certificatetemplates
svc = dict((b.getKeyword, b.UID) for b in api.search({"portal_type": "AnalysisService"}, "senaite_catalog_setup"))
if not folder.objectIds():
    api.create(folder, "CertificateTemplate", title=u"Standard CoA", description=u"Exact results")
    api.create(folder, "CertificateTemplate", title=u"Client strict CoA", description=u"< limits, conformity, 10 passed, no OOS")
std, strict = folder.objectValues()
for t in (std, strict):
    for old in ("required_tests", "min_passed", "no_oos"):
        if old in t.__dict__:
            delattr(t, old)
std.rules, std.conditions = [], []
strict.rules = [
    {"test": u"", "mode": "decimals", "value": u"1"},
    {"test": svc["TAMC"], "mode": "below", "value": u"1000"},
    {"test": svc["TYMC"], "mode": "below", "value": u"100"},
    {"test": svc["ID_IR"], "mode": "conformity", "value": u""},
    {"test": svc["ECOLI"], "mode": "textmap", "value": u"0=Absent;1=Present"}]
strict.conditions = [
    {"kind": "verified", "tests": [svc["ASSAY"], svc["IMPTOT"]], "value": u""},
    {"kind": "min_in_spec", "tests": [], "value": u"10"},
    {"kind": "no_oos", "tests": [], "value": u""}]
for t in (std, strict):
    t.reindexObject()
    print("%s rules=%s conditions=%s" % (api.get_title(t), t.getRules(), t.getConditions()))
transaction.commit()
