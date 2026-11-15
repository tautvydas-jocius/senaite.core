# -*- coding: utf-8 -*-
from AccessControl import ClassSecurityInfo
from bika.lims import api
from bika.lims.interfaces import IAuditable
from bika.lims.interfaces import IDeactivable
from bika.lims.interfaces import IDoNotSupportSnapshots
from plone.autoform import directives
from plone.dexterity.content import Item
from plone.namedfile.field import NamedBlobFile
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


MODE_VOCABULARY = SimpleVocabulary(
    [SimpleTerm(k, k, t) for k, t in MODES])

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
    directives.widget("keyword", style=u"width:120px!important")
    keyword = schema.TextLine(
        title=_(u"Test keyword (empty = all tests)"), required=False)
    mode = schema.Choice(
        title=_(u"Mode"), vocabulary=MODE_VOCABULARY, default="exact",
        required=True)
    value = schema.TextLine(title=_(u"Value"), required=False)


class ICertificateTemplatesSchema(model.Schema):
    """Certificate Templates folder"""


class ICertificateTemplateSchema(model.Schema):
    """Certificate Template"""

    model.fieldset("layout", label=_(u"Header / Body / Footer"),
                   fields=["header", "body", "footer", "css"])
    model.fieldset("rules", label=_(u"Result rules"), fields=["rules"])
    model.fieldset("conditions", label=_(u"Issue conditions"),
                   fields=["required_tests", "min_passed", "no_oos"])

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
    directives.widget("header", rows=8)
    header = schema.Text(
        title=_(u"Header (HTML page template)"), default=DEFAULT_HEADER,
        description=_(u"Repeated on every page. Placeholders: see Body"),
        required=False)
    directives.widget("body", rows=20)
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
    directives.widget("footer", rows=6)
    footer = schema.Text(
        title=_(u"Footer (HTML page template)"), default=DEFAULT_FOOTER,
        description=_(u"Repeated on every page"), required=False)
    directives.widget("css", rows=10)
    css = schema.Text(title=_(u"CSS"), default=DEFAULT_CSS, required=False)

    directives.widget("rules", DataGridWidgetFactory, allow_insert=False,
                      allow_delete=True, allow_reorder=True, auto_append=True)
    rules = schema.List(
        title=_(u"Result rules"),
        description=_(u"The rule of a test keyword wins over the catch-all "
                      u"(empty keyword) rule. No rule = exact"),
        value_type=DataGridRow(schema=IRuleRecord), default=[],
        required=False)

    required_tests = schema.TextLine(
        title=_(u"Required tests"),
        description=_(u"Comma separated keywords that must be verified"),
        required=False)
    min_passed = schema.Int(
        title=_(u"Minimum results within specification"),
        description=_(u"0 = no minimum"), default=0, required=False)
    no_oos = schema.Bool(
        title=_(u"Block issue on any out-of-specification result"),
        default=False, required=False)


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
        return [dict(r) for r in (getattr(self, "rules", None) or [])]

    @security.protected(permissions.View)
    def getRequiredTests(self):
        value = getattr(self, "required_tests", None) or u""
        return [k.strip() for k in value.split(",") if k.strip()]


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
