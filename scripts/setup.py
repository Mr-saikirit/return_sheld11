from pathlib import Path
import sqlite3
DB="returnshield.db"
c=sqlite3.connect(DB);c.executescript(Path("database/schema.sql").read_text());c.executescript(Path("database/seed_data.sql").read_text());c.commit();c.close();print("Database initialized.")
