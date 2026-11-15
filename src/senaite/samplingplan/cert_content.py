# -*- coding: utf-8 -*-
import base64
import re

from AccessControl import ClassSecurityInfo
from bika.lims import api
from bika.lims.interfaces import IAuditable
from bika.lims.interfaces import IDeactivable
from bika.lims.interfaces import IDoNotSupportSnapshots
from plone.autoform import directives
from plone.dexterity.content import Item
from plone.namedfile.field import NamedBlobFile
from plone.namedfile.field import NamedBlobImage
from plone.supermodel import model
from Products.CMFCore import permissions
from senaite.core.catalog import CLIENT_CATALOG
from senaite.core.catalog import SETUP_CATALOG
from senaite.core.content.base import Container
from senaite.core.interfaces import IHideActionsMenu
from senaite.core.schema import UIDReferenceField
from senaite.core.schema.fields import DataGridRow
from senaite.core.z3cform.widgets.datagrid import DataGridWidgetFactory
from senaite.core.z3cform.widgets.uidreference import UIDReferenceWidgetFactory
from senaite.samplingplan import _
from senaite.samplingplan.cert_rules import CONDITION_KINDS
from senaite.samplingplan.cert_rules import MODES
from zope import schema
from zope.interface import Interface
from zope.interface import implementer
from zope.schema.vocabulary import SimpleTerm
from zope.schema.vocabulary import SimpleVocabulary


class ICertificateTemplates(Interface):
    """Marker for the Certificate Templates setup folder"""


class ICertificateTemplate(Interface):
    """Marker for a Certificate Template"""


class IBatchCertificate(Interface):
    """Marker for an issued certificate (lives inside a Batch)"""


class ICertificateBlock(Interface):
    """Marker for a shared header/footer used by several templates"""


class ICertificateImage(Interface):
    """Marker for an image (logo, stamp) usable in certificate templates"""


# template part -> attribute holding the UID of the shared block it uses
SHARED_PARTS = {"header": "header_block", "footer": "footer_block"}


MODE_VOCABULARY = SimpleVocabulary(
    [SimpleTerm(k, k, t) for k, t in MODES])
CONDITION_VOCABULARY = SimpleVocabulary(
    [SimpleTerm(k, k, t) for k, t in CONDITION_KINDS])

SERVICE_QUERY = {"portal_type": "AnalysisService", "is_active": True,
                 "sort_on": "sortable_title", "sort_order": "ascending"}
SERVICE_COLUMNS = [{"name": "Title", "label": _(u"Test")},
                   {"name": "getKeyword", "label": _(u"Keyword")}]


def service_keywords(uids):
    """Service UIDs -> keywords (unknown/removed services are dropped)"""
    if not uids:
        return []
    if not isinstance(uids, (list, tuple)):
        uids = [uids]
    out = []
    for uid in uids:
        obj = api.get_object(uid, default=None)
        if obj is not None:
            out.append(obj.getKeyword())
    return out

DEFAULT_CSS = u"""@page { size: A4; margin: 30mm 15mm 25mm 15mm; }
body { font-family: sans-serif; font-size: 9pt; }
.cert-header { position: fixed; top: -25mm; left: 0; right: 0; }
.cert-footer { position: fixed; bottom: -20mm; left: 0; right: 0;
               font-size: 7pt; color: #555; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #999; padding: 2px 4px; text-align: left; }
th { background: #eee; }
.oos { font-weight: bold; color: #b00; }"""

DEFAULT_HEADER = u"""<table style="border:0"><tr>
<td style="border:0"><b>${laboratory/name}</b></td>
<td style="border:0;text-align:right"><b>Certificate of Analysis</b><br/>
${certificate/id} v${certificate/version}</td></tr></table>"""

DEFAULT_BODY = u"""<h3>Batch ${batch/id} ${batch/title}</h3>
<p>Client: ${client/name}<br/>Product: ${batch/product}<br/>
Sampling plan: ${batch/sampling_plan}</p>
<div tal:replace="structure results_table"/>
<p tal:condition="rejected_samples"><b>Rejected samples:</b>
<span tal:repeat="r rejected_samples">${r/id} (${r/date_rejected}: ${r/reason})
</span></p>
<p><b>Conclusion:</b> ${conclusion}</p>"""

DEFAULT_FOOTER = u"""Issued ${certificate/date_issued} by ${certificate/issued_by}.
This certificate relates only to the samples listed."""


class IRuleRecord(Interface):
    """One result formatting rule"""
    directives.widget("test", UIDReferenceWidgetFactory, catalog=SETUP_CATALOG,
                      query=SERVICE_QUERY, columns=SERVICE_COLUMNS,
                      display_template="${Title}")
    test = UIDReferenceField(
        title=_(u"Test (empty = all tests)"),
        allowed_types=("AnalysisService", ), multi_valued=False,
        required=False)
    mode = schema.Choice(
        title=_(u"Mode"), vocabulary=MODE_VOCABULARY, default="exact",
        required=True)
    value = schema.TextLine(title=_(u"Value"), required=False)


class IConditionRecord(Interface):
    """One issue condition"""
    kind = schema.Choice(
        title=_(u"Condition"), vocabulary=CONDITION_VOCABULARY,
        default="verified", required=True)
    directives.widget("tests", UIDReferenceWidgetFactory,
                      catalog=SETUP_CATALOG, query=SERVICE_QUERY,
                      columns=SERVICE_COLUMNS, display_template="${Title}")
    tests = UIDReferenceField(
        title=_(u"Tests (empty = all tests)"),
        allowed_types=("AnalysisService", ), multi_valued=True,
        required=False)
    value = schema.TextLine(
        title=_(u"Value"), description=_(u"Number, for the minimum"),
        required=False)


class ICertificateTemplatesSchema(model.Schema):
    """Certificate Templates folder"""


class ICertificateTemplateSchema(model.Schema):
    """Certificate Template"""

    model.fieldset("rules", label=_(u"Result rules"), fields=["rules"])
    model.fieldset("conditions", label=_(u"Issue conditions"),
                   fields=["conditions"])

    # Header/body/footer/css are edited in the Designer (code editor with
    # live preview), not in this form
    directives.omitted("header", "body", "footer", "css",
                       "header_block", "footer_block")

    title = schema.TextLine(title=_(u"Name"), required=True)
    description = schema.Text(title=_(u"Description"), required=False)

    directives.widget(
        "client", UIDReferenceWidgetFactory, catalog=CLIENT_CATALOG,
        query={"portal_type": "Client", "is_active": True,
               "sort_on": "sortable_title"},
        display_template="<a href='${url}'>${Title}</a>",
        columns=[{"name": "Title", "label": _(u"Name")}])
    client = UIDReferenceField(
        title=_(u"Client"),
        description=_(u"Leave empty to offer this template for every client"),
        allowed_types=("Client", ), multi_valued=False, required=False)

    list_rejected = schema.Bool(
        title=_(u"List rejected samples"),
        description=_(u"Fills ${rejected_samples} with id, date and reason"),
        default=True, required=False)

    # Plain textareas on purpose: a rich text editor would strip the
    # tal:* attributes and ${...} placeholders
    header = schema.Text(
        title=_(u"Header (HTML page template)"), default=DEFAULT_HEADER,
        description=_(u"Repeated on every page. Placeholders: see Body"),
        required=False)
    body = schema.Text(
        title=_(u"Body (HTML page template)"), default=DEFAULT_BODY,
        description=_(
            u"Placeholders: ${batch/id} ${batch/title} ${batch/product} "
            u"${batch/sampling_plan} ${client/name} ${certificate/id} "
            u"${certificate/version} ${certificate/date_issued} "
            u"${conclusion} ${results_table} (use tal:replace=\"structure "
            u"results_table\"). Loops: tal:repeat=\"s samples\" with "
            u"${s/id} ${s/type} ${s/point} ${s/date_sampled} "
            u"${s/date_received} ${s/analyses/KEYWORD/result|raw|unit|spec|"
            u"date_verified|verifier}; tal:repeat=\"a s/analysis_list\"; "
            u"tal:repeat=\"r rejected_samples\" with ${r/id} "
            u"${r/date_rejected} ${r/reason}"),
        required=False)
    footer = schema.Text(
        title=_(u"Footer (HTML page template)"), default=DEFAULT_FOOTER,
        description=_(u"Repeated on every page"), required=False)
    css = schema.Text(title=_(u"CSS"), default=DEFAULT_CSS, required=False)
    # UID of a shared CertificateBlock; empty = use own header/footer
    header_block = schema.TextLine(title=_(u"Shared header"), required=False)
    footer_block = schema.TextLine(title=_(u"Shared footer"), required=False)

    directives.widget("rules", DataGridWidgetFactory, allow_insert=False,
                      allow_delete=True, allow_reorder=True, auto_append=True)
    rules = schema.List(
        title=_(u"Result rules"),
        description=_(u"The rule of a test keyword wins over the catch-all "
                      u"(empty keyword) rule. No rule = exact"),
        value_type=DataGridRow(schema=IRuleRecord), default=[],
        required=False)

    directives.widget("conditions", DataGridWidgetFactory, allow_insert=False,
                      allow_delete=True, allow_reorder=True, auto_append=True)
    conditions = schema.List(
        title=_(u"Issue conditions"),
        description=_(u"All must be met before a certificate can be issued. "
                      u"Reported results must always be verified"),
        value_type=DataGridRow(schema=IConditionRecord), default=[],
        required=False)


@implementer(ICertificateTemplates, ICertificateTemplatesSchema,
             IDoNotSupportSnapshots, IHideActionsMenu)
class CertificateTemplates(Container):
    """Setup folder holding the Certificate Templates"""


@implementer(ICertificateTemplate, ICertificateTemplateSchema, IDeactivable,
             IAuditable)
class CertificateTemplate(Container):
    _catalogs = [SETUP_CATALOG]
    security = ClassSecurityInfo()

    @security.protected(permissions.View)
    def getRawClient(self):
        return self.accessor("client", raw=True)(self) or ""

    @security.protected(permissions.View)
    def getRules(self):
        """Rules with the picked service resolved to its keyword"""
        out = []
        for row in getattr(self, "rules", None) or []:
            keywords = service_keywords(row.get("test"))
            out.append({"keyword": keywords and keywords[0] or u"",
                        "mode": row.get("mode"), "value": row.get("value")})
        return out

    @security.protected(permissions.View)
    def getConditions(self):
        """Conditions with the picked services resolved to keywords"""
        return [{"kind": row.get("kind"),
                 "tests": service_keywords(row.get("tests")),
                 "value": row.get("value")}
                for row in getattr(self, "conditions", None) or []]

    @security.protected(permissions.View)
    def getBlock(self, name):
        """Shared block used for header/footer, None = own part"""
        uid = getattr(self, SHARED_PARTS.get(name, ""), None)
        return uid and api.get_object(uid, default=None) or None

    @security.protected(permissions.View)
    def getPart(self, name):
        """Header/body/footer/css source, shared block wins over own part"""
        block = self.getBlock(name)
        source = block.html if block is not None else getattr(self, name, u"")
        return api.safe_unicode(source or u"")


class ICertificateBlockSchema(model.Schema):
    """Shared header or footer"""
    directives.omitted("html")
    title = schema.TextLine(title=_(u"Name"), required=True)
    description = schema.Text(title=_(u"Description"), required=False)
    html = schema.Text(title=_(u"HTML page template"), default=DEFAULT_HEADER,
                       required=False)


@implementer(ICertificateBlock, ICertificateBlockSchema, IDeactivable,
             IAuditable)
class CertificateBlock(Item):
    """Header/footer shared by templates. Edited in the Designer; changes
    reach every template using it (issued certificates keep their HTML)"""
    _catalogs = [SETUP_CATALOG]

    # lets the designer preview a block through build_data()
    def getRawClient(self):
        return ""

    def getRules(self):
        return []

    def getConditions(self):
        return []


class ICertificateImageSchema(model.Schema):
    """Logo / picture for certificates"""
    title = schema.TextLine(title=_(u"Name"), required=True)
    key = schema.ASCIILine(
        title=_(u"Placeholder name"),
        description=_(u"Letters, digits and _ only. Use in templates as "
                      u"<img src=\"${images/NAME}\"/>"),
        constraint=re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$").match,
        required=True)
    image = NamedBlobImage(title=_(u"Image"), required=True)


@implementer(ICertificateImage, ICertificateImageSchema, IDeactivable,
             IAuditable)
class CertificateImage(Item):
    """Embedded into certificates as a data: URI, so the PDF renderer and
    the preview need no access to the site and issued certificates keep
    their own copy"""
    _catalogs = [SETUP_CATALOG]

    def data_uri(self):
        img = getattr(self, "image", None)
        if img is None or not img.data:
            return u""
        return u"data:{};base64,{}".format(
            img.contentType or "image/png", base64.b64encode(img.data))


def get_images():
    """{key: data URI} of the active certificate images"""
    brains = api.search({"portal_type": "CertificateImage",
                         "is_active": True}, SETUP_CATALOG)
    # ponytail: duplicate keys -> last one wins; add a validator if it bites
    return dict((obj.key, obj.data_uri()) for obj in
                (api.get_object(b) for b in brains) if obj.key)


class IBatchCertificateSchema(model.Schema):
    """Issued certificate. Created by the issue view only, never edited."""
    title = schema.TextLine(title=_(u"Certificate"), required=False)
    template_uid = schema.TextLine(title=u"Template UID", required=False)
    template_title = schema.TextLine(title=u"Template", required=False)
    version = schema.Int(title=u"Version", default=1)
    html = schema.Text(title=u"Rendered HTML", required=False)
    pdf = NamedBlobFile(title=u"PDF", required=False)
    sample_uids = schema.List(title=u"Samples", value_type=schema.TextLine(),
                              default=[], required=False)
    issued_by = schema.TextLine(title=u"Issued by", required=False)
    issued_date = schema.TextLine(title=u"Issued", required=False)
    superseded_by = schema.TextLine(title=u"Superseded by", required=False)


@implementer(IBatchCertificate, IBatchCertificateSchema, IAuditable,
             IDoNotSupportSnapshots)
class BatchCertificate(Item):
    """Issued certificate"""

    def is_superseded(self):
        return bool(getattr(self, "superseded_by", None))

    def pdf_url(self):
        return "{}/@@download/pdf/{}.pdf".format(
            api.get_url(self), api.get_id(self))
