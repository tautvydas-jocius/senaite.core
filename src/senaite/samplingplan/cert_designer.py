# -*- coding: utf-8 -*-
"""Certificate template designer: code editor + field palette + live preview"""
from cgi import escape

from bika.lims import api
from plone.protect import CheckAuthenticator
from Products.CMFCore.permissions import ModifyPortalContent
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from senaite.core.catalog import SAMPLE_CATALOG
from senaite.core.catalog import SETUP_CATALOG
from senaite.samplingplan import _
from senaite.samplingplan import logger
from senaite.samplingplan.cert_content import DEFAULT_BODY
from senaite.samplingplan.cert_content import DEFAULT_CSS
from senaite.samplingplan.cert_content import SHARED_PARTS
from senaite.samplingplan.cert_data import build_data
from senaite.samplingplan.cert_data import render_html

PARTS = ("header", "body", "footer", "css")

# (group, [(label, snippet)]) -- `s` = sample, `a` = analysis inside loops
PALETTE = [
    (u"Batch", [
        (u"Batch ID", u"${batch/id}"),
        (u"Batch title", u"${batch/title}"),
        (u"Client batch ID", u"${batch/client_batch_id}"),
        (u"Batch date", u"${batch/date}"),
        (u"Product(s)", u"${batch/product}"),
        (u"Sampling plan", u"${batch/sampling_plan}"),
    ]),
    (u"Client / Lab", [
        (u"Client name", u"${client/name}"),
        (u"Client ID", u"${client/id}"),
        (u"Laboratory name", u"${laboratory/name}"),
    ]),
    (u"Certificate", [
        (u"Certificate ID", u"${certificate/id}"),
        (u"Version", u"${certificate/version}"),
        (u"Date issued", u"${certificate/date_issued}"),
        (u"Issued by", u"${certificate/issued_by}"),
    ]),
    (u"Blocks", [
        (u"Results table (tests x samples)",
         u'<div tal:replace="structure results_table"></div>'),
        (u"Conclusion", u"${conclusion}"),
        (u"Loop: samples",
         u'<div tal:repeat="s samples">\n  ${s/id} ${s/type}\n</div>'),
        (u"Loop: analyses of a sample (inside samples loop)",
         u'<table>\n  <tr tal:repeat="a s/analysis_list">\n'
         u'    <td>${a/title}</td><td>${a/result}</td><td>${a/unit}</td>'
         u'<td>${a/spec}</td>\n  </tr>\n</table>'),
        (u"Loop: rejected samples",
         u'<p tal:repeat="r rejected_samples">${r/id} rejected '
         u'${r/date_rejected}: ${r/reason}</p>'),
        (u"Show only if rejected samples exist",
         u'<div tal:condition="rejected_samples">\n</div>'),
    ]),
    (u"Sample (inside samples loop)", [
        (u"Sample ID", u"${s/id}"),
        (u"Sample type", u"${s/type}"),
        (u"Sample point", u"${s/point}"),
        (u"Specification", u"${s/specification}"),
        (u"Date sampled", u"${s/date_sampled}"),
        (u"Date received", u"${s/date_received}"),
        (u"Date verified", u"${s/date_verified}"),
        (u"Retest of", u"${s/retest_of}"),
    ]),
    (u"Analysis (inside analyses loop)", [
        (u"Test name", u"${a/title}"),
        (u"Result (template rules applied)", u"${a/result}"),
        (u"Result as stored", u"${a/raw}"),
        (u"Unit", u"${a/unit}"),
        (u"Specification range", u"${a/spec}"),
        (u"Method", u"${a/method}"),
        (u"Analyst", u"${a/analyst}"),
        (u"Verified by", u"${a/verifier}"),
        (u"Date verified", u"${a/date_verified}"),
        (u"Components status (ok/pending/fail)", u"${a/components_status}"),
        (u"Loop: components of the analysis",
         u'<table>\n  <tr tal:repeat="c a/components">\n'
         u'    <td>${c/title}</td><td>${c/value} ${c/unit}</td>'
         u'<td>${c/limit}</td>\n  </tr>\n</table>'),
        (u"Loop: reported components only",
         u'<p tal:repeat="c a/reported_components">'
         u'${c/title}: ${c/value} ${c/unit}</p>'),
        (u"One component (replace KEY)", u"${a/component/KEY/value}"),
    ]),
]


class CertificateDesignerView(BrowserView):
    template = ViewPageTemplateFile("templates/cert_designer.pt")

    def __call__(self):
        form = self.request.form
        action = form.get("action")
        if action == "preview":
            CheckAuthenticator(self.request)
            self.request.response.setHeader("Content-Type",
                                            "text/html; charset=utf-8")
            return self.preview().encode("utf-8")
        if action == "save":
            CheckAuthenticator(self.request)
            if not self.can_edit():
                raise api.APIError("Not allowed")
            share = form.get("share")
            for name in self.parts():
                if name not in form:
                    continue
                if self.is_template() and name in SHARED_PARTS:
                    uid = form.get(SHARED_PARTS[name]) or u""
                    setattr(self.context, SHARED_PARTS[name], uid)
                    if uid and name != share:
                        continue  # editor shows the block, keep own part
                setattr(self.context, name, api.safe_unicode(form[name]))
            if share in SHARED_PARTS and self.is_template():
                self.make_block(share)
            self.context.reindexObject()
            self.context.plone_utils.addPortalMessage(_(u"Saved"))
            return self.request.response.redirect(
                api.get_url(self.context) + "/designer")
        return self.template()

    def make_block(self, name):
        """Copies this template's header/footer into a new shared block
        and links it"""
        block = api.create(
            api.get_parent(self.context), "CertificateBlock",
            title=u"{} {}".format(api.safe_unicode(
                api.get_title(self.context)), name))
        block.html = getattr(self.context, name, u"")
        block.reindexObject()
        setattr(self.context, SHARED_PARTS[name], api.get_uid(block))
        self.context.plone_utils.addPortalMessage(
            _(u"Created shared ${name} '${title}'",
              mapping={"name": name, "title": api.get_title(block)}))

    # --- helpers for the page template ---------------------------------------
    def palette(self):
        return PALETTE

    def is_template(self):
        return api.get_portal_type(self.context) == "CertificateTemplate"

    def parts(self):
        return PARTS if self.is_template() else ("html", )

    def part(self, name):
        """Own source of a part (shared blocks are swapped in by the JS)"""
        return api.safe_unicode(getattr(self.context, name, u"") or u"")

    def shareable(self, name):
        return self.is_template() and name in SHARED_PARTS

    def block_uid(self, name):
        return getattr(self.context, SHARED_PARTS.get(name, ""), None) or u""

    def get_blocks(self):
        """Shared headers/footers next to this template"""
        brains = api.search({"portal_type": "CertificateBlock",
                             "is_active": True, "sort_on": "sortable_title"},
                            SETUP_CATALOG)
        used = [self.block_uid(n) for n in SHARED_PARTS]
        out = []
        for brain in brains:
            block = api.get_object(brain)
            out.append({"uid": api.get_uid(block),
                        "title": api.get_title(block),
                        "url": api.get_url(block),
                        "html": api.safe_unicode(block.html or u"")})
        # keep a linked but deactivated block selectable
        for uid in used:
            if uid and uid not in [b["uid"] for b in out]:
                block = api.get_object(uid, default=None)
                if block is not None:
                    out.append({"uid": uid, "title": api.get_title(block),
                                "url": api.get_url(block),
                                "html": api.safe_unicode(block.html or u"")})
        return out

    def used_by(self):
        """Templates using this block (block designer only)"""
        if self.is_template():
            return []
        uid = api.get_uid(self.context)
        brains = api.search({"portal_type": "CertificateTemplate"},
                            SETUP_CATALOG)
        out = []
        for brain in brains:
            tpl = api.get_object(brain)
            if uid in [getattr(tpl, a, None) for a in SHARED_PARTS.values()]:
                out.append(tpl)
        return out

    def can_edit(self):
        return api.security.check_permission(ModifyPortalContent,
                                             self.context)

    def get_batches(self):
        """Recent batches with samples, client-bound ones first"""
        client = self.context.getRawClient()
        brains = api.search({"portal_type": "Batch",
                             "sort_on": "created", "sort_order": "descending",
                             "sort_limit": 50}, "senaite_catalog")
        out = []
        for brain in brains[:50]:
            batch = api.get_object(brain)
            if client:
                bclient = batch.getClient() or \
                    batch.getField("Client").get(batch)
                if not bclient or api.get_uid(bclient) != client:
                    continue
            out.append(batch)
        return out

    def images(self):
        """[(label, snippet)] for the uploaded certificate images"""
        brains = api.search({"portal_type": "CertificateImage",
                             "is_active": True, "sort_on": "sortable_title"},
                            SETUP_CATALOG)
        out = []
        for brain in brains:
            obj = api.get_object(brain)
            out.append((api.get_title(obj),
                        u'<img src="${images/%s}" style="height:15mm"/>'
                        % obj.key))
        return out

    def keywords(self, batch=None):
        """Test keywords used in the preview batch (per-test placeholders)"""
        batch = batch or (self.get_batches() or [None])[0]
        if batch is None:
            return []
        brains = api.search({"getBatchUID": api.get_uid(batch)},
                            SAMPLE_CATALOG)
        seen = {}
        for brain in brains:
            for analysis in api.get_object(brain).getAnalyses():
                seen[analysis.getKeyword] = analysis.Title
        return sorted(seen.items(), key=lambda kv: kv[1])

    def preview(self):
        form = self.request.form
        batch = api.get_object(form.get("batch") or "", default=None)
        if batch is None:
            return u"<p style='font-family:sans-serif'>No batch selected</p>"
        if self.is_template():
            parts = dict((n, form.get(n, self.part(n))) for n in PARTS)
        else:  # a block: show it as the header of the default layout
            parts = {"header": form.get("html", self.part("html")),
                     "body": DEFAULT_BODY, "footer": u"", "css": DEFAULT_CSS}
        try:
            data = build_data(batch, self.context)
            html = render_html(batch, parts, data)
        except Exception as exc:
            logger.info("designer preview failed: %s", exc)
            return (u"<pre style='color:#b00;white-space:pre-wrap;"
                    u"font-family:monospace'>Template error:\n{}</pre>"
                    .format(escape(api.safe_unicode(str(exc)))))
        # WeasyPrint-only CSS (fixed header/footer, @page) does not apply
        # in the browser: show header/footer in flow for the preview
        return html.replace(u"</style>", u"\n.cert-header,.cert-footer{"
                            u"position:static!important}"
                            u"body{max-width:190mm;margin:10mm auto}"
                            u"</style>", 1)
