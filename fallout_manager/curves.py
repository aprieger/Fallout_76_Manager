"""Read curve tables as source data and evaluate exact recorded points."""
import hashlib
import json
import math
from pathlib import Path
from . import ba2

PREFIX = "misc/curvetables/json/"

def key(path):
    p = path.replace("\\", "/").casefold()
    if p.startswith(PREFIX):
        p = p[len(PREFIX):]
    if not p or any(x in ("", ".", "..") for x in p.split("/")) or ":" in p:
        raise ValueError("Invalid curve path")
    return p

def digest_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def import_curves(conn, source):
    path = Path(source)
    if path.is_dir():
        root = path / "misc" / "curvetables" / "json"
        if not root.is_dir(): root = path
        def entries():
            for file in sorted(root.rglob("*.json")):
                if file.is_symlink(): raise ValueError("Symlink in curve directory")
                yield file.relative_to(root).as_posix(), file.read_bytes()
        items = entries()
        source_hash = "directory"
    else:
        items = ba2.iter_entries(path)
        source_hash = digest_file(path)
    found = {}
    for name, raw in items:
        if len(raw) > 8_000_000: raise ValueError("Curve file too large")
        obj = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(obj, dict) or "curve" not in obj: continue
        points = obj["curve"]
        if not isinstance(points, list) or not points: raise ValueError("Invalid curve " + name)
        for p in points:
            if not isinstance(p, dict) or set(p) != {"x","y"} or any(type(v) not in (int,float) or not math.isfinite(v) for v in p.values()):
                raise ValueError("Invalid curve point " + name)
        k = key(name)
        if k in found: raise ValueError("Duplicate curve path " + k)
        found[k] = (hashlib.sha256(raw).hexdigest(), json.dumps(points, allow_nan=False))
    if not found: raise ValueError("No curve tables found")
    with conn:
        conn.execute("DELETE FROM curve_tables")
        conn.executemany("INSERT INTO curve_tables VALUES (?,?,?,?,?)",
                         [(k,str(path),source_hash,sha,points) for k,(sha,points) in found.items()])
    return len(found)

def exact(points, level):
    result = [p["y"] for p in points if p["x"] == level]
    return result[0] if len(result) == 1 else None

def resolve(record, raw, tables):
    result = {}
    for tag in ("CVT0", "CVT1", "CVT2", "CVT3", "CVT4", "CVT5"):
        entries = [bytes.fromhex(f["hex"]) for f in record.get("fields", []) if f["tag"] == tag]
        if len(entries) != 1 or len(entries[0]) != 4: continue
        fid = int.from_bytes(entries[0], "little")
        curve = raw.get(fid, {})
        if curve.get("signature") != "CURV": continue
        paths = []
        for field in curve.get("fields", []):
            if field["tag"] in ("JASF", "CRVE"):
                try: paths.append(key(bytes.fromhex(field["hex"]).rstrip(b"\0").decode("ascii")))
                except (UnicodeError, ValueError): continue
        matches = sorted(set(p for p in paths if p in tables))
        if len(matches) == 1:
            p = matches[0]
            result[tag] = {"form_id":f"{fid:08X}", "path":p, **tables[p]}
    return result

def load(conn):
    return {r["path"]: {"points":json.loads(r["points"]), "sha256":r["file_sha256"],
                       "source":r["source"], "source_sha256":r["source_sha256"]}
            for r in conn.execute("SELECT * FROM curve_tables")}
