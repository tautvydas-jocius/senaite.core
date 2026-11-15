# bin/instance run: TEST-only analyst users (random passwords, not stored)
import uuid
import transaction
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from AccessControl.SecurityManagement import newSecurityManager
app = makerequest(app)  # noqa: F821
site = app.senaite
setSite(site)
newSecurityManager(None, app.acl_users.getUserById("admin").__of__(app.acl_users))
reg = site.portal_registration
for uid, name in (("analyst1", "Ana Analyst"), ("analyst2", "Ben Bench")):
    if site.acl_users.getUserById(uid) is None:
        reg.addMember(uid, uuid.uuid4().hex, roles=("Member", "Analyst"),
                      properties={"fullname": name, "username": uid,
                                  "email": uid + "@example.com"})
        print("created %s" % uid)
transaction.commit()
