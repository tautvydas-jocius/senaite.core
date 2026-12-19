# spike: restricted page template (${...} placeholders + tal:repeat) over SuperModel
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from senaite.app.supermodel import SuperModel
from Products.PageTemplates.ZopePageTemplate import ZopePageTemplate

batch = api.search({"portal_type": "Batch", "getId": "B-003"}, "senaite_catalog")[0]
batch = api.get_object(batch)
samples = batch.getAnalysisRequests()
src = u"""<div>
<p>Batch ${python: batch.getId()} - client ${python: batch.getClient().Title()}</p>
<table><tr tal:repeat="o samples">
  <td>${python: o.getId()}</td><td>${python: o.getSampleType().Title()}</td>
  <td>${python: o.getSamplePoint() and o.getSamplePoint().Title()}</td>
  <td>${python: o.getContact().getFullname()}</td><td>${python: o.getDateSampled()}</td><td>${python: o.getDateReceived()}</td>
  <td tal:content="python: ', '.join('%s=%s [%s]' % (a.getKeyword(), a.getResult() or '-', a.getDateVerified()) for a in o.getAnalyses(full_objects=True))"/>
</tr></table></div>"""
pt = ZopePageTemplate("spike", src, "text/html").__of__(site)
print(pt.pt_render(extra_context={"batch": batch, "samples": samples}).encode("utf8"))
