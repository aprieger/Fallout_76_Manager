import json
import sqlite3
from pathlib import Path

def connect(path, initialize=True):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    if not initialize:
        return db
    db.executescript("""
    CREATE TABLE IF NOT EXISTS app_settings (
      key TEXT PRIMARY KEY, value TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS curve_tables (
      path TEXT PRIMARY KEY, source TEXT NOT NULL, source_sha256 TEXT NOT NULL,
      file_sha256 TEXT NOT NULL, points TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS inventory (
      id INTEGER PRIMARY KEY, data TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS catalog (
      id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL, version TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS raw_records (
      source TEXT NOT NULL, form_id INTEGER NOT NULL, signature TEXT NOT NULL,
      data TEXT NOT NULL, PRIMARY KEY(source,form_id)
    );
    """)
    return db

def save_inventory(db, items):
    with db:
        db.execute("DELETE FROM inventory")
        db.executemany("INSERT INTO inventory(data) VALUES (?)", [(json.dumps(x),) for x in items])

def inventory(db):
    return [dict(json.loads(r["data"]), id=r["id"]) for r in db.execute("SELECT * FROM inventory")]

def catalog(db):
    return [dict(json.loads(r["data"]), version=r["version"]) for r in db.execute("SELECT * FROM catalog ORDER BY id")]

def import_catalog(db, document):
    if document.get("schema") != 1 or not isinstance(document.get("records"), list):
        raise ValueError("Expected schema 1 catalog with records array")
    version = str(document.get("version", "unspecified"))
    records = document["records"]
    ids = set()
    for r in records:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not r["id"] or r["id"] in ids:
            raise ValueError("Catalog IDs must be unique nonempty strings")
        ids.add(r["id"])
        if r.get("kind") not in ("weapon", "armor", "power_armor", "mod", "legendary") or not r.get("name"):
            raise ValueError("Invalid catalog kind or name")
        if not isinstance(r.get("stats", {}), dict):
            raise ValueError("Invalid stats")
        if r["kind"] in ("mod", "legendary"):
            if not isinstance(r.get("targets"), list) or not isinstance(r.get("slot"), str):
                raise ValueError("Mods require targets and slot")
            for op in r.get("effects", []):
                if op.get("op") not in ("add", "multiply", "set") or not isinstance(op.get("stat"), str) or not isinstance(op.get("value"), (float, int)):
                    raise ValueError("Invalid effect")
    with db:
        for r in records:
            db.execute("INSERT OR REPLACE INTO catalog VALUES (?,?,?,?)",
                       (r["id"], r["kind"], json.dumps(r), version))
