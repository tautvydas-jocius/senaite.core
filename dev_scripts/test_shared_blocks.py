# bin/instance run: shared header/footer blocks smoke test (commits)
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
site.setupCurrentSkin(app.REQUEST)
admin = app.acl_users.getUserById("admin")
newSecurityManager(None, admin.__of__(app.acl_users))

from bika.lims import api
from senaite.samplingplan.cert_data import build_data, render_html
folder = api.get_senaite_setup().certificatetemplates
tpls = [o for o in folder.objectValues()
        if api.get_portal_type(o) == "CertificateTemplate"]
blocks = [o for o in folder.objectValues()
          if api.get_portal_type(o) == "CertificateBlock"]
if not blocks:
    b = api.create(folder, "CertificateBlock", title=u"Lab letterhead")
    b.html = (u"<table style='border:0'><tr><td style='border:0'>"
              u"<b>${laboratory/name}</b> &middot; shared letterhead</td>"
              u"<td style='border:0;text-align:right'>${certificate/id}"
              u"</td></tr></table>")
    b.reindexObject()
    blocks = [b]
block = blocks[0]
tpl = tpls[0]
tpl.header_block = api.get_uid(block)
assert api.get_uid(tpl.getBlock("header")) == api.get_uid(block)
assert tpl.getPart("header") == block.html
assert tpl.getBlock("footer") is None
batch = api.get_object_by_path("/senaite/batches/B-004", default=None) or \
    [api.get_object(b) for b in api.search({"portal_type": "Batch"},
                                           "senaite_catalog")][-1]
data = build_data(batch, tpl)
parts = dict((n, tpl.getPart(n)) for n in ("header", "body", "footer", "css"))
html = render_html(batch, parts, data)
assert u"shared letterhead" in html, html[:500]
# block preview path (block as template)
build_data(batch, block)
transaction.commit()
print("OK template=%s block=%s %s" % (api.get_id(tpl), api.get_id(block),
                                       api.get_url(block)))
print("templates: %s" % [(api.get_id(t), api.get_title(t)) for t in tpls])
