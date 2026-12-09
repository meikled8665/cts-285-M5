import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import settings as appSettings

def getUserData(userID):
    if not isinstance(userID, str) or not userID or "/" in userID or "\\" in userID:
        raise ValueError("userID must be a non-empty filename-safe string")

    dbFolder = Path(__file__).resolve().parent / "dbs"
    dbFolder.mkdir(parents=True, exist_ok=True)
    return dbFolder / f"{userID}.db"

def initialize(userID):
    with sqlite3.connect(getUserData(userID)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bank (
                num INTEGER PRIMARY KEY,
                problem VARCHAR(50),
                id TEXT NOT NULL
            );
        """)
        conn.execute("""
            CREATE TRIGGER IF NOT EXISTS block_over_10
            BEFORE INSERT ON bank
            BEGIN
                SELECT RAISE(ABORT, 'Table Is Full: 10 Items Max')
                WHERE (SELECT COUNT(*) FROM bank) >= 10;
            END;
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS results (
                num INTEGER PRIMARY KEY,
                answered INTEGER,
                correct INTEGER,
                accuracy FLOAT,
                time FLOAT
            );
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_sets (
                num INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL,
                answered INTEGER NOT NULL,
                correct INTEGER NOT NULL,
                accuracy FLOAT NOT NULL,
                time FLOAT NOT NULL
            );
        """)
        resultColumns = {
            column[1]
            for column in conn.execute("PRAGMA table_info(results)")
        }
        if "accuracy" not in resultColumns:
            conn.execute("ALTER TABLE results ADD COLUMN accuracy FLOAT")


def resetUserData(userID):
    database = getUserData(userID)
    if not database.is_file():
        raise FileNotFoundError(f"Database not found for user {userID}")

    conn = sqlite3.connect(database)
    try:
        conn.execute("DELETE FROM bank")
        conn.execute("DELETE FROM results")
        conn.execute("DELETE FROM memory_sets")
        conn.commit()
    finally:
        conn.close()


def addVal(table, row, value, userID):
    conn = sqlite3.connect(getUserData(userID))
    cursor = conn.cursor()

    q = f"INSERT INTO {table} {row} VALUES {value}"
    cursor.execute(q)

    conn.commit()
    conn.close()


def addLine(userID, table, values):
    tableColumns = {
        "bank": ("problem", "id"),
        "results": ("answered", "correct", "accuracy", "time"),
        "memory_sets": ("created_at", "answered", "correct", "accuracy", "time"),
    }
    columns = tableColumns.get(table)
    if columns is None:
        raise ValueError(f"Unsupported data table: {table}")
    if not isinstance(values, (tuple, list)) or len(values) != len(columns):
        raise ValueError(f"Expected {len(columns)} values for {table}.")

    placeholders = ", ".join("?" for _ in columns)
    columnList = ", ".join(columns)
    with sqlite3.connect(getUserData(userID)) as conn:
        conn.execute(
            f"INSERT INTO {table} ({columnList}) VALUES ({placeholders})",
            tuple(values),
        )


def addMemorySet(userID, answered, correct, accuracy, elapsed):
    createdAt = datetime.now(timezone.utc).isoformat(timespec="seconds")
    values = (answered, correct, accuracy, round(elapsed, 2))
    with sqlite3.connect(getUserData(userID)) as conn:
        conn.execute(
            "INSERT INTO results (answered, correct, accuracy, time) "
            "VALUES (?, ?, ?, ?)",
            values,
        )
        conn.execute(
            "INSERT INTO memory_sets "
            "(created_at, answered, correct, accuracy, time) "
            "VALUES (?, ?, ?, ?, ?)",
            (createdAt, *values),
        )


def loadTable(table, userID):
    if table not in {"bank", "results", "memory_sets"}:
        raise ValueError(f"Unsupported data table: {table}")
    with sqlite3.connect(getUserData(userID)) as conn:
        conn.row_factory = sqlite3.Row
        ordering = "num DESC" if table == "memory_sets" else "num"
        return conn.execute(f"SELECT * FROM {table} ORDER BY {ordering}").fetchall()

def delItem(table, row, value, userID):
    allowedRows = {
        "bank": {"num", "id"},
        "results": {"num"},
        "memory_sets": {"num"},
    }
    if table not in allowedRows or row not in allowedRows[table]:
        raise ValueError("Unsupported table or row.")
    with sqlite3.connect(getUserData(userID)) as conn:
        conn.execute(f"DELETE FROM {table} WHERE {row} = ?", (value,))

def loadDB(userID):
    return appSettings.settings.get(str(userID))