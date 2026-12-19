# bin/instance run: turn off prices/VAT display (Setup > Accounting > Show prices)
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
setup = site.bika_setup
print("ShowPrices before: %s" % setup.getShowPrices())
setup.setShowPrices(False)
transaction.commit()
print("ShowPrices after: %s" % setup.getShowPrices())
