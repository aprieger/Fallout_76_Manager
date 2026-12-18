"""Stage a game-data refresh, then publish it in one SQLite transaction."""
import json
import os
import sqlite3
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from . import db, esm, curves, game_catalog

SOURCE = "SeventySix.esm"

class RefreshManager:
    def __init__(self, database):
        self.database = str(Path(database).resolve())
        self.lock = threading.Lock()
        self.state = {"status":"idle", "message":""}

    def status(self):
        with self.lock:
            return dict(self.state)

    def set(self, **kwargs):
        with self.lock:
            self.state.update(kwargs)

    def start(self, folder, strings=""):
        folder = str(folder).strip().strip('"')
        strings = str(strings).strip().strip('"')
        with self.lock:
            if self.state["status"] == "running":
                raise ValueError("A refresh is already running")
            self.state = {"status":"running","message":"Starting refresh"}
        threading.Thread(target=self.run, args=(folder,strings), daemon=True).start()

    def run(self, folder, strings):
        try:
            summary = refresh(self.database, folder, strings, lambda msg:self.set(message=msg))
            self.set(status="complete", message="Game data refreshed", **summary)
        except Exception as exc:
            self.set(status="error", message=str(exc))

def refresh(database, folder, strings_path="", progress=lambda msg:None):
    root = Path(folder).expanduser()
    if root.name.casefold() != "data" and (root / "Data").is_dir():
        root = root / "Data"
    root = root.resolve()
    master = root / SOURCE
    startup = root / "SeventySix - Startup.ba2"
    if not master.is_file(): raise ValueError("SeventySix.esm was not found in the selected Data folder")
    if not startup.is_file(): raise ValueError("SeventySix - Startup.ba2 was not found in the selected Data folder")
    strings = esm.read_strings(Path(strings_path).expanduser()) if strings_path else {}
    db_path = Path(database).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # Staging beside the database permits SQLite to attach it for atomic publication.
    with tempfile.TemporaryDirectory(prefix=".f76-refresh-", dir=db_path.parent) as tmp:
        stage_path = Path(tmp) / "stage.sqlite"
        stage = db.connect(str(stage_path))
        try:
            progress("Hashing source files")
            before = {p.name:curves.digest_file(p) for p in (master, startup)}
            if strings_path:
                before["strings"] = curves.digest_file(Path(strings_path).expanduser())
            progress("Reading game records")
            counts = {}
            with stage, master.open("rb") as f:
                for r in esm.records(f, strings):
                    counts[r["signature"]] = counts.get(r["signature"], 0) + 1
                    stage.execute("INSERT INTO raw_records VALUES (?,?,?,?)",
                                  (SOURCE, r["form_id"], r["signature"], json.dumps(r)))
            if not counts.get("WEAP") or not counts.get("ARMO") or not counts.get("CURV"):
                raise ValueError("Required weapon, armor or curve records were missing; database unchanged")
            progress("Reading curve tables")
            curve_count = curves.import_curves(stage, startup)
            progress("Building equipment catalog")
            document = game_catalog.build(stage, SOURCE)
            bases = [r for r in document["records"] if r["kind"] in ("weapon","armor","power_armor")]
            if not bases: raise ValueError("No equipment catalog records were produced; database unchanged")
            db.import_catalog(stage, document)
            stage.close()
            stage = None
            progress("Checking source files")
            after = {p.name:curves.digest_file(p) for p in (master, startup)}
            if strings_path: after["strings"] = curves.digest_file(Path(strings_path).expanduser())
            if before != after: raise ValueError("Game files changed during refresh; database unchanged")
            summary = {"records":counts, "curves":curve_count, "catalog":len(document["records"]),
                       "equipment":len(bases), "hashes":before,
                       "updated_at":datetime.now(timezone.utc).isoformat(),
                       "warnings":["Archive update overrides and load order are not resolved.",
                                   "Catalog decoding and compatibility are partial.",
                                   "Item names may be editor IDs." if not strings else
                                   "Names use the supplied strings file."]}
            progress("Publishing database")
            live = db.connect(str(db_path))
            try:
                live.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                live.execute("ATTACH DATABASE ? AS staged", (str(stage_path),))
                with live:
                    live.execute("DELETE FROM raw_records WHERE source=?", (SOURCE,))
                    live.execute("INSERT INTO raw_records SELECT * FROM staged.raw_records")
                    live.execute("DELETE FROM curve_tables")
                    live.execute("INSERT INTO curve_tables SELECT * FROM staged.curve_tables")
                    # Only previously generated ESM catalog entries are replaced.
                    live.execute("DELETE FROM catalog WHERE id LIKE 'esm:%'")
                    live.execute("INSERT INTO catalog SELECT * FROM staged.catalog")
                    live.execute("INSERT OR REPLACE INTO app_settings VALUES (?,?)",
                        ("refresh",json.dumps({"folder":str(root),"strings":strings_path,"summary":summary})))
            finally:
                live.close()
        finally:
            if stage is not None: stage.close()
    return summary

def settings(database):
    conn = db.connect(database)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        row = conn.execute("SELECT value FROM app_settings WHERE key='refresh'").fetchone()
        return json.loads(row[0]) if row else {}
    finally:
        conn.close()
