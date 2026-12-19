# bin/instance run: render template-1 on B-004 to PDF, check the logo is embedded
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from AccessControl.SecurityManagement import newSecurityManager
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from senaite.samplingplan.cert_data import build_data, render_html, write_pdf
tpl = api.get_senaite_setup().certificatetemplates["certificatetemplate-1"]
batch = api.get_object(api.search({"portal_type": "Batch", "getId": "B-004"}, "senaite_catalog")[0])
data = build_data(batch, tpl)
assert data["images"].get("logo", "").startswith("data:image/png;base64,")
html = render_html(batch, dict((n, tpl.getPart(n)) for n in
                               ("header", "body", "footer", "css")), data)
pdf = write_pdf(html)
assert b"/Subtype /Image" in pdf or b"/Image" in pdf
open("/tmp/cert_logo.pdf", "wb").write(pdf)
print("OK pdf bytes=%d" % len(pdf))
