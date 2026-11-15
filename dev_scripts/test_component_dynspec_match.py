# bin/instance run: a SamplePoint-specific component row wins over the
# generic one; a row for another sample point is ignored (aborted txn)
import transaction
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
from bika.lims import api
from plone.namedfile.file import NamedBlobFile
from senaite.samplingplan import components
from senaite.samplingplan.dynspec_rows import write_xlsx, XLSX
an = site.unrestrictedTraverse("clients/client-1/NACL-0001/ASSAYHPLC")
sample = an.getRequest()
sp = sample.getSamplePoint()
print("sample point:", sp and api.get_title(sp))
dyn = sample.getSpecification().getDynamicAnalysisSpec()
rows = [{"Keyword": "ASSAYHPLC.SST_RSD", "max": "2.0"},
        {"Keyword": "ASSAYHPLC.SST_RSD", "SamplePoint": "Somewhere else", "max": "0.1"}]
if sp:
    rows.append({"Keyword": "ASSAYHPLC.SST_RSD",
                 "SamplePoint": api.get_title(sp), "max": "0.5"})
dyn.specs_file = NamedBlobFile(data=write_xlsx(["Keyword", "SamplePoint", "min", "max"], rows),
                               filename=u"t.xlsx", contentType=XLSX)
print("RSD max picked:", components.resolve_limits(an)["SST_RSD"]["max"],
      "(expect 0.5 with a sample point, 2.0 without)")
transaction.abort()
