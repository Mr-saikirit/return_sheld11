import sqlite3
DB="returnshield.db"
def get_conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
    c=get_conn(); c.executescript(open("database/schema.sql").read()); c.commit(); c.close()
