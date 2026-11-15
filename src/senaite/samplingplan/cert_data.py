# -*- coding: utf-8 -*-
"""Builds the certificate data model and renders it.

Selection policy:
- samples: root samples of the batch; cancelled skipped; rejected only go to
  `rejected_samples`; an invalidated sample is replaced by its (latest) retest
- analyses (incl. partitions): retracted/rejected/cancelled skipped; an
  analysis that has a retest is replaced by the retest (= final value only)
"""
from bika.lims import api
from bika.lims.api.analysis import get_formatted_interval
from bika.lims.api.analysis import is_out_of_range
from bika.lims.workflow import getTransitionDate
from cgi import escape
from Products.PageTemplates.ZopePageTemplate import ZopePageTemplate
from senaite.samplingplan.cert_content import get_images
from senaite.samplingplan.component_rules import status
from senaite.samplingplan.components import get_components
from senaite.samplingplan.cert_rules import CONFORMS
from senaite.samplingplan.cert_rules import NOT_CONFORMS
from senaite.samplingplan.cert_rules import apply_rule
from senaite.samplingplan.cert_rules import check_conditions
from senaite.samplingplan.cert_rules import find_rule
from senaite.samplingplan.extender import FIELD_NAME

SKIP_ANALYSIS_STATES = ("retracted", "rejected", "cancelled")
VERIFIED_STATES = ("verified", "published")


def fmt_date(value):
    if not value:
        return u""
    dt = api.to_date(value, default=None)
    return dt and dt.strftime("%Y-%m-%d %H:%M") or u""


def title_of(obj):
    return obj and api.safe_unicode(api.get_title(obj)) or u""


def final_sample(sample):
    """Follows the invalidation chain to the latest retest"""
    seen = set()
    while api.get_review_status(sample) == "invalid" and sample.getRetest():
        if api.get_uid(sample) in seen:
            break
        seen.add(api.get_uid(sample))
        sample = sample.getRetest()
    return sample


def select_samples(batch, sample_uids=None):
    """Returns (reportable samples, rejected samples) as objects"""
    samples, rejected = [], []
    for sample in batch.getAnalysisRequests():
        if sample.isPartition():
            continue
        if sample.getInvalidated():
            continue  # a retest: reached through its invalidated original
        if sample_uids and api.get_uid(sample) not in sample_uids:
            continue
        state = api.get_review_status(sample)
        if state == "rejected":
            rejected.append(sample)
            continue
        if state == "cancelled":
            continue
        sample = final_sample(sample)
        if api.get_review_status(sample) == "invalid":
            continue  # invalidated, retest not created yet
        samples.append(sample)
    return samples, rejected


def select_analyses(sample):
    """Final, reportable analyses of the sample and its partitions"""
    holders = [sample] + list(sample.getDescendants(all_descendants=True))
    out = []
    for holder in holders:
        for analysis in holder.getAnalyses(full_objects=True):
            if api.get_review_status(analysis) in SKIP_ANALYSIS_STATES:
                continue
            if analysis.getRetest():
                continue  # superseded by its retest
            out.append(analysis)
    return sorted(out, key=lambda a: api.get_title(a).lower())


def analysis_data(analysis, rules):
    raw = analysis.getResult()
    state = api.get_review_status(analysis)
    has_result = raw not in (None, "")
    rr = analysis.getResultsRange() or {}
    in_spec = None
    if has_result and (rr.get("min") not in (None, "") or
                       rr.get("max") not in (None, "")):
        in_spec = not is_out_of_range(analysis)[0]
    formatted = has_result and analysis.getFormattedResult(
        specs=rr, html=False) or u""
    keyword = analysis.getKeyword()
    method = analysis.getMethod()
    components = get_components(analysis)
    return {
        # every component (SST, raw, reported) with value, limit, ok
        "components": components,
        "component": dict((c["keyword"], c) for c in components),
        "reported_components": [c for c in components
                                if c["role"] == "reported"],
        "components_status": status(components),
        "keyword": keyword,
        "title": title_of(analysis),
        "raw": api.safe_unicode(raw or u""),
        "formatted": api.safe_unicode(formatted),
        "result": api.safe_unicode(apply_rule(
            find_rule(rules, keyword), raw, formatted, in_spec)),
        "unit": api.safe_unicode(analysis.getUnit() or u""),
        "spec": api.safe_unicode(get_formatted_interval(rr, default=u"")),
        "in_spec": in_spec,
        "state": state,
        "verified": state in VERIFIED_STATES,
        "method": title_of(method),
        "analyst": api.safe_unicode(analysis.getAnalyst() or u""),
        "verifier": u", ".join(analysis.getVerificators() or []),
        "date_verified": fmt_date(analysis.getDateVerified()),
        "obj": analysis,
    }


def sample_data(sample, rules):
    analyses = [analysis_data(a, rules) for a in select_analyses(sample)]
    invalidated = sample.getInvalidated()
    return {
        "id": api.get_id(sample),
        "uid": api.get_uid(sample),
        "type": title_of(sample.getSampleType()),
        "point": title_of(sample.getSamplePoint()),
        "specification": title_of(sample.getSpecification()),
        "date_sampled": fmt_date(sample.getDateSampled()),
        "date_received": fmt_date(sample.getDateReceived()),
        "date_verified": fmt_date(sample.getDateVerified()),
        "state": api.get_review_status(sample),
        "retest_of": invalidated and api.get_id(invalidated) or u"",
        "analyses": dict((a["keyword"], a) for a in analyses),
        "analysis_list": analyses,
        "obj": sample,
    }


def rejected_data(sample):
    reasons = sample.getRejectionReasons() or [{}]
    reasons = reasons[0] if reasons else {}
    texts = []
    for value in reasons.values():
        texts.extend(value if isinstance(value, (list, tuple)) else [value])
    return {
        "id": api.get_id(sample),
        "type": title_of(sample.getSampleType()),
        "date_rejected": fmt_date(getTransitionDate(sample, "reject")),
        "reason": u", ".join(api.safe_unicode(t) for t in texts if t),
        "obj": sample,
    }


def results_table(samples):
    """Ready-made table: one row per test, one column per sample"""
    tests = []
    for s in samples:
        for a in s["analysis_list"]:
            if a["keyword"] not in [t[0] for t in tests]:
                tests.append((a["keyword"], a["title"], a["unit"], a["spec"]))
    head = u"".join(u"<th>{}</th>".format(escape(s["id"])) for s in samples)
    rows = []
    for keyword, title, unit, spec in tests:
        cells = []
        for s in samples:
            a = s["analyses"].get(keyword)
            if a is None:
                cells.append(u"<td></td>")
                continue
            cls = u' class="oos"' if a["in_spec"] is False else u""
            cells.append(u"<td{}>{}</td>".format(cls, escape(a["result"])))
        rows.append(u"<tr><td>{}</td><td>{}</td><td>{}</td>{}</tr>".format(
            escape(title), escape(spec), escape(unit), u"".join(cells)))
    return (u"<table class='results'><tr><th>Test</th><th>Specification</th>"
            u"<th>Unit</th>{}</tr>{}</table>").format(head, u"".join(rows))


def build_data(batch, template, sample_uids=None, certificate=None):
    rules = template.getRules()
    samples, rejected = select_samples(batch, sample_uids)
    samples = [sample_data(s, rules) for s in samples]
    analyses = [a for s in samples for a in s["analysis_list"]]
    client = batch.getClient() or batch.getField("Client").get(batch)
    plan_field = batch.getField(FIELD_NAME)
    plan = plan_field and plan_field.get(batch)
    lab = api.get_bika_setup().laboratory
    reported = [a for a in analyses if a["verified"]]
    conclusion = NOT_CONFORMS if any(
        a["in_spec"] is False for a in reported) else CONFORMS
    conditions = check_conditions(analyses, template.getConditions())
    return {
        "batch": {
            "id": api.get_id(batch),
            "title": api.safe_unicode(batch.title or u""),
            "client_batch_id": api.safe_unicode(
                batch.getClientBatchID() or u""),
            "date": fmt_date(batch.getBatchDate()),
            "product": u", ".join(sorted(set(
                s["type"] for s in samples if s["type"]))),
            "sampling_plan": title_of(plan),
            "obj": batch,
        },
        "client": {
            "name": title_of(client),
            "id": client and api.safe_unicode(client.getClientID()) or u"",
            "obj": client,
        },
        "laboratory": {"name": title_of(lab), "obj": lab},
        "certificate": certificate or {
            "id": u"(preview)", "version": 0, "date_issued": u"",
            "issued_by": u""},
        "samples": samples,
        "rejected_samples": [rejected_data(r) for r in rejected]
        if getattr(template, "list_rejected", True) else [],
        "results_table": results_table(samples),
        "images": get_images(),
        "conclusion": conclusion,
        "conditions": conditions,
        "can_issue": bool(samples) and all(ok for _, ok, _ in conditions),
    }


def render_html(context, parts, data):
    """Renders header/body/footer (restricted page templates) to one HTML"""
    out = {}
    for name in ("header", "body", "footer"):
        source = api.safe_unicode(parts.get(name) or u"")
        pt = ZopePageTemplate(name, source, "text/html").__of__(context)
        out[name] = pt.pt_render(extra_context=data)
        if pt._v_errors:
            raise ValueError(u"{}: {}".format(name, u"; ".join(
                api.safe_unicode(e) for e in pt._v_errors)))
    return (u"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
            u"<style>{css}</style></head><body>"
            u"<div class='cert-header'>{header}</div>"
            u"<div class='cert-body'>{body}</div>"
            u"<div class='cert-footer'>{footer}</div></body></html>").format(
                css=api.safe_unicode(parts.get("css") or u""), **out)


def write_pdf(html):
    from weasyprint import HTML
    base = api.get_url(api.get_portal())
    return HTML(string=html, base_url=base).write_pdf()
