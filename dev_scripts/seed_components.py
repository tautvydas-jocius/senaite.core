# bin/instance run: demo "Assay (HPLC)" test with components (TEST only)
import json
import transaction
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from AccessControl.SecurityManagement import newSecurityManager
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
site.setupCurrentSkin(app.REQUEST)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
from bika.lims import api
from senaite.core.catalog import SETUP_CATALOG, SAMPLE_CATALOG

setup = api.get_setup()
KW = "ASSAYHPLC"
calc_interims = [
    {"keyword": "AREA_S", "title": "Peak area, sample", "unit": "mAU*s"},
    {"keyword": "AREA_STD", "title": "Peak area, standard", "unit": "mAU*s"},
    {"keyword": "W_S", "title": "Sample weight", "unit": "mg"},
    {"keyword": "W_STD", "title": "Standard weight", "unit": "mg"},
]
sst = [
    {"keyword": "SST_RSD", "title": "SST injection %RSD (n=5)", "unit": "%"},
    {"keyword": "SST_TAIL", "title": "SST tailing factor", "unit": ""},
    {"keyword": "SST_RES", "title": "SST resolution", "unit": ""},
]
calc = [api.get_object(b) for b in api.search(
    {"portal_type": "Calculation", "title": "Assay HPLC (components)"},
    SETUP_CATALOG)]
if calc:
    calc = calc[0]
else:
    calc = api.create(setup.bika_calculations, "Calculation",
                      title="Assay HPLC (components)")
    calc.setInterimFields(calc_interims)
    calc.setFormula("([AREA_S]/[AREA_STD])*([W_STD]/[W_S])*100")
    calc.reindexObject()

svc = [api.get_object(b) for b in api.search(
    {"portal_type": "AnalysisService", "getKeyword": KW}, SETUP_CATALOG)]
if svc:
    svc = svc[0]
else:
    other = api.get_object(api.search({"portal_type": "AnalysisService",
                                       "getKeyword": "ASSAY"}, SETUP_CATALOG)[0]) \
        if api.search({"portal_type": "AnalysisService", "getKeyword": "ASSAY"},
                      SETUP_CATALOG) else None
    cats = api.search({"portal_type": "AnalysisCategory"}, SETUP_CATALOG)
    svc = api.create(setup.bika_analysisservices, "AnalysisService",
                     title="Assay (HPLC, with SST)", Keyword=KW)
    svc.setCategory(other.getCategoryUID() if other else api.get_uid(cats[0]))
    svc.setUnit("% label claim")
    svc.setCalculation(api.get_uid(calc))
    svc.setInterimFields(sst + calc_interims)
    svc.reindexObject()
svc.getField("ComponentLimits").set(svc, json.dumps({
    "SST_RSD": "sst", "SST_TAIL": "sst", "SST_RES": "sst",
    "AREA_S": "raw", "AREA_STD": "raw", "W_S": "raw", "W_STD": "raw"}))
# components are entered in the form, keep the results row narrow
interims = svc.getInterimFields()
for i in interims:
    i["hidden"] = True
svc.setInterimFields(interims)

# a received sample of batch B-004 with a specification
samples = [api.get_object(b) for b in api.search(
    {"portal_type": "AnalysisRequest", "review_state": "sample_received",
     "isRootAncestor": True}, SAMPLE_CATALOG)]
samples = sorted(samples, key=lambda s: (not s.getSpecification(),
                                         not s.getBatch()))
sample = samples[0]
spec = sample.getSpecification()
if spec is not None:
    rr = list(spec.getResultsRange())
    if KW not in [r.get("keyword") for r in rr]:
        rr.append({"keyword": KW, "uid": api.get_uid(svc),
                   "min": "95.0", "max": "105.0"})
        spec.setResultsRange(rr)
    from plone.namedfile.file import NamedBlobFile
    from senaite.samplingplan.dynspec_rows import write_xlsx, XLSX
    folder = api.get_senaite_setup().dynamicanalysisspecs
    title = u"Dynamic limits - SKU-3003 assay components"
    dyn = [o for o in folder.objectValues() if api.get_title(o) == title]
    rows = [{"Keyword": KW, "min": "95.0", "max": "105.0"},
            {"Keyword": KW + ".SST_RSD", "max": "1.0"},
            {"Keyword": KW + ".SST_TAIL", "max": "2.0"},
            {"Keyword": KW + ".SST_RES", "min": "2.0"}]
    data = write_xlsx(["Keyword", "SamplePoint", "min", "max"], rows)
    if dyn:
        dyn = dyn[0]
    else:
        dyn = api.create(folder, "DynamicAnalysisSpec", title=title)
    dyn.specs_file = NamedBlobFile(data=data, filename=u"sku3003.xlsx",
                                   contentType=XLSX)
    dyn.reindexObject()
    if not spec.getDynamicAnalysisSpec():
        spec.setDynamicAnalysisSpec(api.get_uid(dyn))
    print("dynamic spec: %s" % api.get_url(dyn))
    spec.reindexObject()
if KW not in [a.getKeyword() for a in sample.getAnalyses(full_objects=True)]:
    uids = [a.getServiceUID for a in sample.getAnalyses()] + [api.get_uid(svc)]
    sample.setAnalyses(uids)
an = [a for a in sample.getAnalyses(full_objects=True) if a.getKeyword() == KW][0]
svc.setPrecision(1)
an.setPrecision(1)
from senaite.samplingplan.cert_data import analysis_data
d = analysis_data(an, [])
print("cert components: %s status=%s" % ([(c["keyword"], c["ok"]) for c in d["components"]][:3], d["components_status"]))
transaction.commit()
print("OK sample=%s spec=%s analysis=%s state=%s" % (
    api.get_id(sample), spec and api.get_title(spec), api.get_url(an),
    api.get_review_status(an)))
print("service=%s" % api.get_url(svc))
print("spec=%s" % (spec and api.get_url(spec)))
