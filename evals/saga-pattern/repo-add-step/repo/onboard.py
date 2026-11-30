import sys
from clients import crm, billing, tenants, db

def onboard(signup_id: str) -> None:
    signup = db.get_signup(signup_id)
    account = crm.create_account(name=signup.company, email=signup.email)
    sub = billing.create_subscription(account_id=account.id, plan=signup.plan)   # starts charging
    tenant = tenants.create_tenant(account_id=account.id, region=signup.region)
    db.mark_onboarded(signup_id, account.id, sub.id, tenant.id)

if __name__ == "__main__":
    onboard(sys.argv[1])
