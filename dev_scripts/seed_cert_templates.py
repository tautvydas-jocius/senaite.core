import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site); site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
folder = api.get_senaite_setup().certificatetemplates
if not folder.objectIds():
    api.create(folder, "CertificateTemplate", title=u"Standard CoA",
               description=u"Exact results, no extra conditions")
    api.create(folder, "CertificateTemplate", title=u"Client strict CoA",
               description=u"< limits, conformity, 10 passed, no OOS",
               rules=[{"keyword": u"", "mode": "decimals", "value": u"1"},
                      {"keyword": u"TAMC", "mode": "below", "value": u"1000"},
                      {"keyword": u"TYMC", "mode": "below", "value": u"100"},
                      {"keyword": u"ID_IR", "mode": "conformity", "value": u""},
                      {"keyword": u"ECOLI", "mode": "textmap", "value": u"0=Absent;1=Present"}],
               required_tests=u"ASSAY, IMPTOT", min_passed=10, no_oos=True)
for t in folder.objectValues():
    print("%s %s rules=%d header=%s" % (api.get_id(t), api.get_title(t), len(t.getRules()), bool(t.header)))
transaction.commit()
