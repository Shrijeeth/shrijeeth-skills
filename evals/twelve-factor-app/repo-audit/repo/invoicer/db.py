import psycopg2
from invoicer.settings import DATABASE_URL

def connect():
    return psycopg2.connect(DATABASE_URL)

def migrate():
    with connect() as c:
        c.cursor().execute(open("schema.sql").read())
