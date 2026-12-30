import os, sqlite3

DB_PATH = os.getenv("DB_PATH", "langlearn.db")

def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def get_db():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()

def init():
    con = connect()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS attempts(
      id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
      lesson_id TEXT NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL,
      day TEXT NOT NULL DEFAULT (date('now')));
    CREATE TABLE IF NOT EXISTS progress(
      user_id INTEGER NOT NULL REFERENCES users(id), lesson_id TEXT NOT NULL,
      term TEXT NOT NULL, box INTEGER NOT NULL, due TEXT NOT NULL,
      PRIMARY KEY(user_id, lesson_id, term));
    CREATE TABLE IF NOT EXISTS words(
      user_id INTEGER NOT NULL REFERENCES users(id), term TEXT NOT NULL,
      meaning TEXT NOT NULL, PRIMARY KEY(user_id, term));
    """)
    con.commit()
    con.close()
