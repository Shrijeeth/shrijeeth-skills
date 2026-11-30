import sqlite3

def open_cache(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("create table if not exists results (job text primary key, body text)")
    return db
