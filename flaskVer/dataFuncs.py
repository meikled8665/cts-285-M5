import sqlite3
from pathlib import Path
import problems

folder = Path(__file__).resolve().parent
db = folder / "data.db"

def initialize():
    conn = sqlite3.connect(db)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bank (
            num INTEGER PRIMARY KEY,
            problem VARCHAR(50),
            id TEXT NOT NULL
        );
    """)
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS block_over_10
        BEFORE INSERT ON bank
        BEGIN
            SELECT RAISE(ABORT, 'Table Is Full: 10 Items Max')
            WHERE (SELECT COUNT(*) FROM bank) >= 10;
        END;
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            num INTEGER PRIMARY KEY,
            answered INTEGER,
            correct INTEGER,
            time FLOAT
        );
    """)

    conn.commit()
    conn.close()

def addVal(table, row, value):
    conn = sqlite3.connect(db)
    cursor = conn.cursor()

    q = f"INSERT INTO {table} {row} VALUES {value}"
    cursor.execute(q)

    conn.commit()
    conn.close()

def loadTable(table):
    conn = sqlite3.connect(db)
    cursor = conn.cursor()
    q = f"SELECT * FROM {table}"
    cursor.execute(q)
    bankDat = cursor.fetchall()
    conn.close()
    return bankDat

def delItem(table, row, value):
    conn = sqlite3.connect(db)
    cursor = conn.cursor()

    try:
        q = f"DELETE FROM {table} WHERE {row} = {value}"
        cursor.execute(q)
    except sqlite3.IntegrityError as e:
        print(f"Could not remove: {e}")

    conn.commit()
    conn.close()

def loadUser(user):
    conn = sqlite3.connect(db)
    cursor = conn.cursor()
    row = cursor.execute("SELECT FROM settings WHERE user = ?", user)
    conn.close()
    return row