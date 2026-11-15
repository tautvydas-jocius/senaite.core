# -*- coding: utf-8 -*-
import collections

from bika.lims import api
from bika.lims.utils import get_link
from DateTime import DateTime
from plone.namedfile.file import NamedBlobFile
from plone.protect import CheckAuthenticator
from Products.CMFCore.permissions import AddPortalContent
from Products.CMFCore.permissions import ModifyPortalContent
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from senaite.app.listing import ListingView
from senaite.core.catalog import SETUP_CATALOG
from senaite.samplingplan import _
from senaite.samplingplan import logger
from senaite.samplingplan.cert_data import build_data
from senaite.samplingplan.cert_data import render_html
from senaite.samplingplan.cert_data import select_samples
from senaite.samplingplan.cert_data import write_pdf

PARTS = ("header", "body", "footer", "css")


class BatchCertificatesView(BrowserView):
    """Batch tab: issued certificates + preview/issue form"""
    template = ViewPageTemplateFile("templates/batch_certificates.pt")

    def __call__(self):
        form = self.request.form
        self.error = None
        self.data = None
        self.html = None
        self.cert_template = self.get_selected_template()
        action = form.get("action")
        if action in ("preview", "issue") and self.cert_template:
            CheckAuthenticator(self.request)
            try:
                if action == "issue":
                    return self.issue()
                self.data, self.html = self.render(preview=True)
            except Exception as exc:  # show template errors to the author
                logger.warn("certificate render failed", exc_info=True)
                self.error = api.safe_unicode(str(exc))
        return self.template()

    # --- form helpers -----------------------------------------------------
    def can_issue(self):
        return api.security.check_permission(ModifyPortalContent,
                                             self.context)

    def get_templates(self):
        client = self.get_client_uid()
        brains = api.search({"portal_type": "CertificateTemplate",
                             "is_active": True,
                             "sort_on": "sortable_title"}, SETUP_CATALOG)
        out = []
        for brain in brains:
            obj = api.get_object(brain)
            if obj.getRawClient() in ("", client):
                out.append(obj)
        return out

    def get_client_uid(self):
        client = self.context.getClient() or \
            self.context.getField("Client").get(self.context)
        return client and api.get_uid(client) or ""

    def get_selected_template(self):
        uid = self.request.form.get("template")
        if not uid:
            return None
        obj = api.get_object(uid, default=None)
        if obj is None or api.get_portal_type(obj) != "CertificateTemplate":
            return None
        return obj

    def get_samples(self):
        samples, rejected = select_samples(self.context)
        return samples

    def selected_uids(self):
        uids = self.request.form.get("samples")
        if uids is None:
            return [api.get_uid(s) for s in self.get_samples()]
        return uids if isinstance(uids, list) else [uids]

    def part(self, name):
        """Form value (edited) or the template default"""
        if name in self.request.form:
            return api.safe_unicode(self.request.form[name])
        return self.cert_template.getPart(name)

    def get_parts(self):
        return dict((name, self.part(name)) for name in PARTS)

    def all_certificates(self):
        # objectValues(<name>) filters by meta_type ("Dexterity Item")
        return [o for o in self.context.objectValues()
                if api.get_portal_type(o) == "BatchCertificate"]

    def get_certificates(self):
        certs = self.all_certificates()
        return sorted(certs, key=lambda c: api.get_creation_date(c),
                      reverse=True)

    # --- render / issue ---------------------------------------------------
    def render(self, preview=False, certificate=None):
        data = build_data(self.context, self.cert_template,
                          sample_uids=self.selected_uids(),
                          certificate=certificate)
        html = render_html(self.context, self.get_parts(), data)
        return data, html

    def issue(self):
        if not self.can_issue():
            raise api.APIError("Not allowed")
        tpl_uid = api.get_uid(self.cert_template)
        existing = self.all_certificates()
        same = [c for c in existing if c.template_uid == tpl_uid]
        version = len(same) + 1
        cert_id = "{}-COA-{:02d}".format(
            api.get_id(self.context),
            len(existing) + 1)
        user = api.get_current_user()
        info = {"id": cert_id, "version": version,
                "date_issued": DateTime().strftime("%Y-%m-%d %H:%M"),
                "issued_by": api.safe_unicode(
                    user.getProperty("fullname") or user.getId())}

        data, html = self.render(certificate=info)
        if not data["can_issue"]:
            self.data, self.html = data, html
            self.error = _(u"Issue blocked: not all conditions are met")
            return self.template()

        pdf = write_pdf(html)
        cert = api.create(
            self.context, "BatchCertificate", id=cert_id,
            title=u"{} v{} ({})".format(cert_id, version,
                                        api.get_title(self.cert_template)),
            template_uid=tpl_uid,
            template_title=api.safe_unicode(api.get_title(self.cert_template)),
            version=version, html=html,
            pdf=NamedBlobFile(data=pdf, contentType="application/pdf",
                              filename=u"{}.pdf".format(cert_id)),
            sample_uids=[s["uid"] for s in data["samples"]],
            issued_by=info["issued_by"], issued_date=info["date_issued"])
        for old in same:
            if not old.is_superseded():
                old.superseded_by = cert_id
                old.reindexObject()
        self.context.plone_utils.addPortalMessage(
            _(u"Certificate ${id} issued", mapping={"id": cert_id}))
        url = "{}/certificates".format(api.get_url(self.context))
        return self.request.response.redirect(url)


class CertificateTemplatesView(ListingView):
    """Listing of the Certificate Templates setup folder"""

    def __init__(self, context, request):
        super(CertificateTemplatesView, self).__init__(context, request)
        self.catalog = SETUP_CATALOG
        self.contentFilter = {
            "portal_type": ["CertificateTemplate", "CertificateBlock",
                            "CertificateImage"],
            "sort_on": "sortable_title",
            "path": {"query": api.get_path(context), "level": 0},
        }
        self.context_actions = collections.OrderedDict((
            (_(u"Add template"), {"url": "++add++CertificateTemplate",
                                  "permission": AddPortalContent,
                                  "icon": "senaite_theme/icon/plus"}),
            (_(u"Add shared header/footer"), {
                "url": "++add++CertificateBlock",
                "permission": AddPortalContent,
                "icon": "senaite_theme/icon/plus"}),
            (_(u"Add image"), {"url": "++add++CertificateImage",
                               "permission": AddPortalContent,
                               "icon": "senaite_theme/icon/plus"}),
        ))
        self.title = self.context.translate(_(u"Certificate Templates"))
        self.icon = api.get_icon("ARReport", html_tag=False)
        self.columns = collections.OrderedDict((
            ("Title", {"title": _(u"Certificate Template"),
                       "index": "sortable_title"}),
            ("Kind", {"title": _(u"Kind"), "toggle": True}),
            ("Description", {"title": _(u"Description"), "toggle": True}),
            ("Client", {"title": _(u"Client"), "toggle": True}),
        ))
        keys = self.columns.keys()
        self.review_states = [
            {"id": "default", "title": _(u"Active"),
             "contentFilter": {"is_active": True}, "columns": keys},
            {"id": "inactive", "title": _(u"Inactive"),
             "contentFilter": {"is_active": False}, "columns": keys},
            {"id": "all", "title": _(u"All"), "contentFilter": {},
             "columns": keys},
        ]

    def folderitem(self, obj, item, index):
        obj = api.get_object(obj)
        item["replace"]["Title"] = get_link(
            api.get_url(obj) + "/designer", api.get_title(obj))
        client = getattr(obj, "getRawClient", lambda: "")()
        client = client and api.get_object(client, default=None)
        item["Client"] = client and api.get_title(client) or ""
        kind = api.get_portal_type(obj)
        item["Kind"] = {"CertificateBlock": _(u"Shared header/footer"),
                        "CertificateImage": _(u"Image")}.get(
                            kind, _(u"Template"))
        if kind == "CertificateImage":
            item["replace"]["Title"] = get_link(
                api.get_url(obj), api.get_title(obj))
            item["Description"] = u"${images/%s}" % obj.key
        return item
