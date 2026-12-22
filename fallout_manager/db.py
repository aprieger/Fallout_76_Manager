import json
import sqlite3
import hashlib
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 4

def now():
    return datetime.now(timezone.utc).isoformat()

def connect(path, initialize=True):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    if not initialize:
        return db
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        db.close()
        raise ValueError("Database schema is newer than this application")
    if version == SCHEMA_VERSION:
        return db
    # Recheck the schema version after obtaining the migration write lock.
    try:
        db.execute("BEGIN IMMEDIATE")
        locked_version = db.execute("PRAGMA user_version").fetchone()[0]
        if locked_version == SCHEMA_VERSION:
            db.commit()
            return db
        if locked_version > SCHEMA_VERSION:
            raise ValueError("Database schema is newer than this application")
        if locked_version == 0:
            _migrate_legacy(db)
            locked_version = 1
        if locked_version == 1:
            db.execute("""CREATE TABLE inventory_configurations (
                import_id INTEGER NOT NULL, item_id INTEGER NOT NULL,
                base_id TEXT NOT NULL, level INTEGER NOT NULL, mod_ids TEXT NOT NULL,
                catalog_snapshot_id INTEGER NOT NULL, confirmed_at TEXT NOT NULL,
                PRIMARY KEY(import_id,item_id))""")
            locked_version = 2
        if locked_version == 2:
            # These tables index existing snapshot records; raw source data stays in
            # snapshot_catalog and snapshot_raw_records, without duplicating it.
            db.execute('''CREATE TABLE snapshot_equipment (
                snapshot_id INTEGER NOT NULL, catalog_id TEXT NOT NULL,
                kind TEXT NOT NULL, PRIMARY KEY(snapshot_id,catalog_id))''')
            db.execute('''CREATE TABLE snapshot_mods (
                snapshot_id INTEGER NOT NULL, catalog_id TEXT NOT NULL,
                classification TEXT NOT NULL, PRIMARY KEY(snapshot_id,catalog_id))''')
            db.execute('''CREATE TABLE compatibility_evidence (
                snapshot_id INTEGER NOT NULL, equipment_id TEXT NOT NULL,
                mod_id TEXT NOT NULL, revision TEXT NOT NULL, status TEXT NOT NULL,
                checked_at TEXT NOT NULL, evidence TEXT NOT NULL,
                PRIMARY KEY(snapshot_id,equipment_id,mod_id,revision))''')
            db.execute("""INSERT INTO snapshot_equipment SELECT snapshot_id,id,kind
                FROM snapshot_catalog WHERE kind IN ('weapon','armor','power_armor')""")
            db.execute("""INSERT INTO snapshot_mods SELECT snapshot_id,id,kind
                FROM snapshot_catalog WHERE kind IN ('mod','legendary')""")
            locked_version = 3
        if locked_version == 3:
            db.execute('''CREATE TABLE compatibility_observations (
                id INTEGER PRIMARY KEY, snapshot_id INTEGER NOT NULL,
                equipment_id TEXT NOT NULL, mod_id TEXT NOT NULL,
                game_build TEXT NOT NULL, configuration TEXT NOT NULL,
                outcome TEXT NOT NULL, notes TEXT NOT NULL, recorded_at TEXT NOT NULL)''')
            db.execute('''CREATE INDEX compatibility_observation_lookup ON compatibility_observations
                (snapshot_id,equipment_id,mod_id)''')
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        db.commit()
    except Exception:
        db.rollback()
        db.close()
        raise
    return db

def _migrate_legacy(db):
        script = """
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
    CREATE TABLE inventory_imports (
      id INTEGER PRIMARY KEY, imported_at TEXT, source_sha256 TEXT,
      source_text TEXT, game_build TEXT, active INTEGER NOT NULL DEFAULT 0
    );
    CREATE UNIQUE INDEX inventory_one_active ON inventory_imports(active) WHERE active=1;
    CREATE TABLE inventory_observations (
      import_id INTEGER NOT NULL, item_id INTEGER NOT NULL, data TEXT NOT NULL,
      PRIMARY KEY(import_id,item_id)
    );
    CREATE TABLE catalog_snapshots (
      id INTEGER PRIMARY KEY, created_at TEXT, metadata TEXT NOT NULL,
      active INTEGER NOT NULL DEFAULT 0
    );
    CREATE UNIQUE INDEX catalog_one_active ON catalog_snapshots(active) WHERE active=1;
    CREATE TABLE snapshot_catalog (snapshot_id INTEGER NOT NULL, id TEXT NOT NULL,
      kind TEXT NOT NULL, data TEXT NOT NULL, version TEXT NOT NULL,
      PRIMARY KEY(snapshot_id,id));
    CREATE TABLE snapshot_raw_records (snapshot_id INTEGER NOT NULL, source TEXT NOT NULL,
      form_id INTEGER NOT NULL, signature TEXT NOT NULL, data TEXT NOT NULL,
      PRIMARY KEY(snapshot_id,source,form_id));
    CREATE TABLE snapshot_curves (snapshot_id INTEGER NOT NULL, path TEXT NOT NULL,
      source TEXT NOT NULL, source_sha256 TEXT NOT NULL, file_sha256 TEXT NOT NULL,
      points TEXT NOT NULL, PRIMARY KEY(snapshot_id,path));
    """
        for statement in script.split(";"):
            if statement.strip():
                db.execute(statement)
        if db.execute("SELECT 1 FROM inventory LIMIT 1").fetchone():
            iid = db.execute("INSERT INTO inventory_imports(active) VALUES (1)").lastrowid
            db.execute("INSERT INTO inventory_observations SELECT ?,id,data FROM inventory", (iid,))
        if db.execute("SELECT 1 FROM catalog LIMIT 1").fetchone() or db.execute("SELECT 1 FROM raw_records LIMIT 1").fetchone():
            sid = db.execute("INSERT INTO catalog_snapshots(metadata,active) VALUES (?,1)",
                             (json.dumps({"origin":"legacy", "game_build":None, "load_order":None, "extractor_revision":None}),)).lastrowid
            db.execute("INSERT INTO snapshot_catalog SELECT ?,id,kind,data,version FROM catalog", (sid,))
            db.execute("INSERT INTO snapshot_raw_records SELECT ?,source,form_id,signature,data FROM raw_records", (sid,))
            db.execute("INSERT INTO snapshot_curves SELECT ?,path,source,source_sha256,file_sha256,points FROM curve_tables", (sid,))

def configurations(db):
    rows=db.execute("""SELECT c.* FROM inventory_configurations c
        JOIN inventory_imports i ON c.import_id=i.id WHERE i.active=1""")
    return [{**dict(r), 'mod_ids':json.loads(r['mod_ids'])} for r in rows]

def save_configuration(conn, data):
    if data.get('confirmed') is not True:
        raise ValueError('Explicit confirmation is required')
    item_id, import_id, snapshot_id, level = (data.get(k) for k in ('item_id','import_id','catalog_snapshot_id','level'))
    if any(type(v) is not int for v in (item_id,import_id,snapshot_id,level)) or not 1 <= level <= 1000:
        raise ValueError('Invalid item, import, snapshot or level')
    base_id=data.get('base_id'); mod_ids=data.get('mod_ids')
    if not isinstance(base_id,str) or not isinstance(mod_ids,list) or len(mod_ids)>100 or any(not isinstance(m,str) for m in mod_ids) or len(set(mod_ids))!=len(mod_ids):
        raise ValueError('Invalid configuration')
    try:
        conn.execute('BEGIN IMMEDIATE')
        imp=conn.execute('SELECT id FROM inventory_imports WHERE active=1').fetchone()
        snap=conn.execute('SELECT id FROM catalog_snapshots WHERE active=1').fetchone()
        if not imp or imp[0]!=import_id or not snap or snap[0]!=snapshot_id:
            raise ValueError('Inventory or catalog changed; reload and confirm again')
        item=conn.execute('SELECT data FROM inventory WHERE id=?',(item_id,)).fetchone()
        base=conn.execute('SELECT data FROM catalog WHERE id=?',(base_id,)).fetchone()
        if not item or not base:raise ValueError('Inventory item or base no longer exists')
        observed=json.loads(item[0]);selected=json.loads(base[0])
        if selected.get('kind') not in ('weapon','armor','power_armor') or observed.get('kind')!=selected.get('kind'):
            raise ValueError('Base and inventory item categories differ')
        slots=set()
        for mid in mod_ids:
            row=conn.execute('SELECT data FROM catalog WHERE id=?',(mid,)).fetchone()
            mod=json.loads(row[0]) if row else {}
            if mod.get('kind') not in ('mod','legendary') or base_id not in mod.get('targets',[]):
                raise ValueError('Mod is absent from the base catalog target list; eligibility may be unknown')
            slot=(mod['kind'],mod.get('slot'))
            if slot in slots:raise ValueError('Duplicate mod slot')
            slots.add(slot)
        stamp=now()
        conn.execute('''INSERT INTO inventory_configurations VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(import_id,item_id) DO UPDATE SET base_id=excluded.base_id,level=excluded.level,
            mod_ids=excluded.mod_ids,catalog_snapshot_id=excluded.catalog_snapshot_id,confirmed_at=excluded.confirmed_at''',
            (import_id,item_id,base_id,level,json.dumps(mod_ids),snapshot_id,stamp))
        conn.commit()
        return stamp
    except Exception:
        conn.rollback()
        raise

def save_inventory(db, items, source_text=None):
    with db:
        db.execute("UPDATE inventory_imports SET active=0 WHERE active=1")
        digest = hashlib.sha256(source_text.encode("utf-8")).hexdigest() if source_text is not None else None
        import_id = db.execute("INSERT INTO inventory_imports(imported_at,source_sha256,source_text,active) VALUES (?,?,?,1)",
                               (now(), digest, source_text)).lastrowid
        db.execute("DELETE FROM inventory")
        db.executemany("INSERT INTO inventory(data) VALUES (?)", [(json.dumps(x),) for x in items])
        db.execute("INSERT INTO inventory_observations SELECT ?,id,data FROM inventory", (import_id,))
    return import_id

def provenance(db):
    imp = db.execute("SELECT id,imported_at,source_sha256,game_build FROM inventory_imports WHERE active=1").fetchone()
    snap = db.execute("SELECT id,created_at,metadata FROM catalog_snapshots WHERE active=1").fetchone()
    return {"inventory_import": dict(imp) if imp else None,
            "catalog_snapshot": ({"id":snap["id"], "created_at":snap["created_at"], **json.loads(snap["metadata"])} if snap else None)}

def snapshot_catalog(db, metadata, source_schema="main"):
    if source_schema not in ("main", "staged"):
        raise ValueError("Invalid snapshot source")
    db.execute("UPDATE catalog_snapshots SET active=0 WHERE active=1")
    sid = db.execute("INSERT INTO catalog_snapshots(created_at,metadata,active) VALUES (?,?,1)",
                     (now(), json.dumps(metadata))).lastrowid
    for target, source, cols in (
        ("snapshot_catalog", "catalog", "id,kind,data,version"),
        ("snapshot_raw_records", "raw_records", "source,form_id,signature,data"),
        ("snapshot_curves", "curve_tables", "path,source,source_sha256,file_sha256,points")):
        db.execute(f"INSERT INTO {target} SELECT ?,{cols} FROM {source_schema}.{source}", (sid,))
    db.execute("""INSERT INTO snapshot_equipment SELECT snapshot_id,id,kind FROM snapshot_catalog
                  WHERE snapshot_id=? AND kind IN ('weapon','armor','power_armor')""", (sid,))
    db.execute("""INSERT INTO snapshot_mods SELECT snapshot_id,id,kind FROM snapshot_catalog
                  WHERE snapshot_id=? AND kind IN ('mod','legendary')""", (sid,))
    return sid

def save_compatibility_evidence(conn, snapshot_id, base_id, mod_id, revision, status, evidence):
    """Store only a trace from the still-active snapshot; never infer eligibility."""
    if snapshot_id is None:
        return False
    try:
        conn.execute('BEGIN IMMEDIATE')
        active=conn.execute('SELECT id FROM catalog_snapshots WHERE active=1').fetchone()
        base=conn.execute('SELECT 1 FROM snapshot_equipment WHERE snapshot_id=? AND catalog_id=?',
                          (snapshot_id,base_id)).fetchone()
        mod=conn.execute('SELECT 1 FROM snapshot_mods WHERE snapshot_id=? AND catalog_id=?',
                         (snapshot_id,mod_id)).fetchone()
        if not active or active[0]!=snapshot_id or not base or not mod:
            conn.rollback()
            return False
        conn.execute('''INSERT OR REPLACE INTO compatibility_evidence
            (snapshot_id,equipment_id,mod_id,revision,status,checked_at,evidence)
            VALUES (?,?,?,?,?,?,?)''',
            (snapshot_id,base_id,mod_id,revision,status,now(),json.dumps(evidence,allow_nan=False)))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise

def save_compatibility_observation(conn, data):
    """Record a user's successful attachment report, not a general game rule."""
    snapshot_id=data.get('snapshot_id')
    base_id,mod_id=data.get('base_id'),data.get('mod_id')
    build,configuration,notes=data.get('game_build'),data.get('configuration'),data.get('notes','')
    if data.get('confirmed') is not True or type(snapshot_id) is not int:
        raise ValueError('Confirm the observed attachment and select an active snapshot')
    if any(not isinstance(x,str) or not x.strip() for x in (base_id,mod_id,build,configuration)):
        raise ValueError('Base, mod, game build, and observed configuration are required')
    if not isinstance(notes,str) or len(notes)>4000 or len(build)>100 or len(configuration)>4000:
        raise ValueError('Observation text is too long or invalid')
    try:
        conn.execute('BEGIN IMMEDIATE')
        active=conn.execute('SELECT id FROM catalog_snapshots WHERE active=1').fetchone()
        if not active or active[0]!=snapshot_id:
            raise ValueError('Game data changed; reload and check the observation again')
        for table,ident in (('snapshot_equipment',base_id),('snapshot_mods',mod_id)):
            if not conn.execute(f'SELECT 1 FROM {table} WHERE snapshot_id=? AND catalog_id=?',
                                (snapshot_id,ident)).fetchone():
                raise ValueError('The equipment or mod is not in the selected snapshot')
        cursor=conn.execute('''INSERT INTO compatibility_observations
            (snapshot_id,equipment_id,mod_id,game_build,configuration,outcome,notes,recorded_at)
            VALUES (?,?,?,?,?,?,?,?)''',
            (snapshot_id,base_id,mod_id,build.strip(),configuration.strip(),
             'user_reported_attached',notes.strip(),now()))
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise

def compatibility_observations(conn, snapshot_id, base_id, mod_id):
    return [dict(row) for row in conn.execute('''SELECT id,game_build,configuration,outcome,notes,recorded_at
        FROM compatibility_observations WHERE snapshot_id=? AND equipment_id=? AND mod_id=?
        ORDER BY id DESC''',(snapshot_id,base_id,mod_id))]

def inventory(db):
    return [dict(json.loads(r["data"]), id=r["id"]) for r in db.execute("SELECT * FROM inventory")]

def catalog(db):
    return [dict(json.loads(r["data"]), version=r["version"]) for r in db.execute("SELECT * FROM catalog ORDER BY id")]

def import_catalog(db, document, snapshot_metadata=None):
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
        if snapshot_metadata is not None:
            snapshot_catalog(db, snapshot_metadata)
