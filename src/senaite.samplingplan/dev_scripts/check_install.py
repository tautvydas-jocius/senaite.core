from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa
site = app.senaite; setSite(site)
from bika.lims import api
pt = site.portal_types
print("types: %s" % [t for t in ("CertificateTemplates", "CertificateTemplate", "BatchCertificate") if t in pt.objectIds()])
print("batch allows: %s" % (pt.Batch.allowed_content_types,))
print("batch actions: %s" % [a.id for a in pt.Batch.listActions()])
print("folder: %s" % api.get_senaite_setup().get("certificatetemplates"))
print("wf: %s" % (site.portal_workflow.getChainForPortalType("BatchCertificate"),))
