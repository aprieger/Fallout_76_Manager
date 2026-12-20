import argparse
import json
from pathlib import Path
from . import db, esm, normalize, game_catalog, ba2, curves

def main():
    p = argparse.ArgumentParser(description="Import local Fallout 76 data")
    p.add_argument("--db", default="fallout.sqlite")
    sub = p.add_subparsers(dest="command", required=True)
    raw = sub.add_parser("extract", help="Index raw plugin records into SQLite")
    raw.add_argument("file")
    raw.add_argument("--strings", help="Matching .strings localization file")
    raw.add_argument("--strings-ba2", help="Version 1 GNRL BA2 containing a STRINGS file")
    raw.add_argument("--strings-entry", help="Internal BA2 path to the STRINGS file")
    cat = sub.add_parser("catalog", help="Upsert normalized simulator catalog")
    cat.add_argument("file")
    norm = sub.add_parser("normalize", help="Build catalog using verified record field mappings")
    norm.add_argument("mapping")
    norm.add_argument("--output", help="Also write normalized JSON to this path")
    build = sub.add_parser("build-catalog", help="Build a partial catalog from indexed ESM records")
    build.add_argument("--source", default="SeventySix.esm")
    build.add_argument("--output")
    curve = sub.add_parser("import-curves", help="Import curves from Startup BA2 or extracted directory")
    curve.add_argument("path")
    args = p.parse_args()
    conn = db.connect(args.db)
    # CLI workflows can alter raw records, curves or catalog in separate
    # steps. Do not let an earlier snapshot describe a partially changed DB.
    with conn:
        conn.execute("UPDATE catalog_snapshots SET active=0 WHERE active=1")
    if args.command == "import-curves":
        print(f"Imported {curves.import_curves(conn, args.path)} curve tables")
    elif args.command == "catalog":
        db.import_catalog(conn, json.loads(Path(args.file).read_text(encoding="utf-8-sig")))
        print("Catalog imported")
    elif args.command == "build-catalog":
        document = game_catalog.build(conn, args.source)
        db.import_catalog(conn, document)
        live = {r["id"] for r in document["records"]}
        stale = [r["id"] for r in db.catalog(conn)
                 if r["id"].startswith("esm:") and r.get("source") == args.source and r["id"] not in live]
        with conn:
            conn.executemany("DELETE FROM catalog WHERE id=?", [(key,) for key in stale])
        if args.output:
            Path(args.output).write_text(json.dumps(document, indent=2), encoding="utf-8")
        print(f"Upserted {len(document['records'])} catalog records")
    elif args.command == "normalize":
        mapping = json.loads(Path(args.mapping).read_text(encoding="utf-8-sig"))
        document = normalize.build(conn, mapping)
        db.import_catalog(conn, document)
        if args.output:
            Path(args.output).write_text(json.dumps(document, indent=2), encoding="utf-8")
        print(f"Imported {len(document['records'])} mapped records")
    else:
        path = Path(args.file)
        if args.strings_ba2:
            if not args.strings_entry or args.strings:
                p.error("--strings-ba2 requires --strings-entry and cannot be combined with --strings")
            strings = esm.parse_strings(ba2.read_entry(args.strings_ba2, args.strings_entry))
        else:
            strings = esm.read_strings(args.strings) if args.strings else {}
        count = 0
        with conn, path.open("rb") as f:
            conn.execute("DELETE FROM raw_records WHERE source=?", (path.name,))
            for record in esm.records(f, strings):
                conn.execute("INSERT OR REPLACE INTO raw_records VALUES (?,?,?,?)",
                    (path.name, record["form_id"], record["signature"], json.dumps(record)))
                count += 1
        print(f"Indexed {count} records from {path.name}")
    with conn:
        db.snapshot_catalog(conn, {"origin":"cli:" + args.command, "game_build":None,
                                   "load_order":None, "extractor_revision":None})
    conn.close()

if __name__ == "__main__":
    main()
