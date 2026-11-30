import sqlite3
from types import SimpleNamespace
DB = sqlite3.connect("onboard.db")

def get_signup(signup_id):
    row = DB.execute("select id, company, email, plan, region from signups where id=?", (signup_id,)).fetchone()
    return SimpleNamespace(id=row[0], company=row[1], email=row[2], plan=row[3], region=row[4])

def mark_onboarded(signup_id, account_id, sub_id, tenant_id):
    DB.execute("update signups set status='done', account=?, sub=?, tenant=? where id=?",
               (account_id, sub_id, tenant_id, signup_id))
    DB.commit()
