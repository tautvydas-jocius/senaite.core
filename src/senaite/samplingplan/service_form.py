# -*- coding: utf-8 -*-
"""Leaner Analysis Service edit form: 4 tabs instead of 7, unused fields
hidden (not removed: data and APIs keep working). Result variables are
shown as "Components" and get their keyword generated from the name.
Uninstalling the add-on brings the stock form back.
"""
import copy

from archetypes.schemaextender.interfaces import IBrowserLayerAwareExtender
from archetypes.schemaextender.interfaces import ISchemaModifier
from bika.lims.interfaces import IAnalysisService
from plone.app.layout.viewlets import ViewletBase
from senaite.core.browser.form.adapters.analysisservice import \
    EditForm as CoreServiceEditForm
from senaite.samplingplan.interfaces import ISamplingPlanLayer
from zope.component import adapts
from zope.interface import implements

# tab -> fields, in display order
LAYOUT = (
    ("General", (
        "title", "Keyword", "description", "Unit", "UnitChoices", "Category",
        "Department", "Accredited")),
    ("Result", (
        "ResultType", "ResultOptions", "ResultOptionsSorting",
        "DefaultResult", "Precision", "InterimFields", "Calculation",
        "LowerDetectionLimit", "LowerLimitOfQuantification",
        "UpperLimitOfQuantification", "UpperDetectionLimit")),
    ("Review", (
        "AttachmentRequired", "MaxTimeAllowed", "MaxHoldingTime",
        "SelfVerification", "NumberOfRequiredVerifications", "Remarks")),
)
# everything not listed above lands in "Advanced"
ADVANCED = "Advanced"

HIDDEN = (
    "Price", "BulkPrice", "VAT", "CommercialID", "ProtocolID",
    "ScientificName", "ShortTitle", "SortKey", "PointOfCapture",
    "ExponentialFormatPrecision", "DetectionLimitSelector",
    "AllowManualDetectionLimit", "DuplicateVariation", "Hidden",
    # methods/instruments live in the MES; results arrive by integration
    "Methods", "Method", "Instruments", "Instrument",
)

LABELS = {
    "InterimFields": (u"Components",
                      u"Values entered for this test (e.g. SST resolution, "
                      u"tailing). The keyword is generated from the name."),
}


class AnalysisServiceFormModifier(object):
    layer = ISamplingPlanLayer
    implements(ISchemaModifier, IBrowserLayerAwareExtender)
    adapts(IAnalysisService)

    def __init__(self, context):
        self.context = context

    def fiddle(self, schema):
        listed = set()
        for tab, names in LAYOUT:
            for name in names:
                if name in schema:
                    schema[name].schemata = tab
                    schema.moveField(name, pos="bottom")
                    listed.add(name)
        for field in list(schema.fields()):
            name = field.getName()
            if name in listed or field.schemata == "metadata":
                continue
            field.schemata = ADVANCED
            schema.moveField(name, pos="bottom")
        for name in HIDDEN:
            if name in schema:
                widget = copy.copy(schema[name].widget)
                widget.visible = {"edit": "invisible", "view": "invisible"}
                schema[name].widget = widget
        # name before keyword: you type the name, the keyword follows
        if "InterimFields" in schema:
            field = schema["InterimFields"]
            subs = list(field.subfields)
            if subs[:2] == ["keyword", "title"]:
                field.subfields = tuple(["title", "keyword"] + subs[2:])
            labels = dict(field.subfield_labels)
            labels["title"] = u"Name"
            field.subfield_labels = labels
        for name, (label, desc) in LABELS.items():
            if name in schema:
                widget = copy.copy(schema[name].widget)
                widget.label, widget.description = label, desc
                schema[name].widget = widget
        return schema


class ServiceEditForm(CoreServiceEditForm):
    """Drops the "No Method selected" warning: methods are kept in the MES"""

    def add_status_message(self, message, level="info", **kw):
        if message == "No Method selected for this Service":
            return
        super(ServiceEditForm, self).add_status_message(message, level, **kw)


class ComponentKeywordViewlet(ViewletBase):
    """Fills a new component's keyword from its name; keywords already
    saved stay read-only (calculations and history refer to them)."""

    def render(self):
        return u"""<script>
(function () {
  function slug(s) {
    s = (s || "").normalize("NFKD").replace(/[\\u0300-\\u036f]/g, "")
      .replace(/[^A-Za-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
    return /^[A-Za-z]/.test(s) ? s : (s ? "C_" + s : "");
  }
  function kw(row) {
    return row.querySelector('input[name^="InterimFields.keyword"]');
  }
  // the stock service JS re-renders the rows after load, so decide per
  // event instead of once: keywords are never typed by hand
  function lock() {
    document.querySelectorAll('input[name^="InterimFields.keyword"]')
      .forEach(function (k) { k.readOnly = true; });
  }
  document.addEventListener("focusin", lock);
  window.addEventListener("load", lock);
  document.addEventListener("input", function (e) {
    var t = e.target;
    if (!t.name || t.name.indexOf("InterimFields.title") !== 0) return;
    var row = t.closest("tr.records_row_InterimFields");
    var k = row && kw(row);
    // a saved keyword never changes (calculations and results use it);
    // an empty one (new or cloned row) follows the name
    if (!k || (k.value && !k.dataset.auto)) return;
    k.dataset.auto = "1";
    k.value = slug(t.value);
  });
})();
</script>"""
