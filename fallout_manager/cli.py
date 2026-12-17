import argparse
import json
from pathlib import Path
from . import db, esm, normalize

def main():
    p = argparse.ArgumentParser(description="Import local Fallout 76 data")
    p.add_argument("--db", default="fallout.sqlite")
    sub = p.add_subparsers(dest="command", required=True)
    raw = sub.add_parser("extract", help="Index raw plugin records into SQLite")
    raw.add_argument("file")
    raw.add_argument("--strings", help="Matching .strings localization file")
    cat = sub.add_parser("catalog", help="Upsert normalized simulator catalog")
    cat.add_argument("file")
    norm = sub.add_parser("normalize", help="Build catalog using verified record field mappings")
    norm.add_argument("mapping")
    norm.add_argument("--output", help="Also write normalized JSON to this path")
    args = p.parse_args()
    conn = db.connect(args.db)
    if args.command == "catalog":
        db.import_catalog(conn, json.loads(Path(args.file).read_text(encoding="utf-8-sig")))
        print("Catalog imported")
    elif args.command == "normalize":
        mapping = json.loads(Path(args.mapping).read_text(encoding="utf-8-sig"))
        document = normalize.build(conn, mapping)
        db.import_catalog(conn, document)
        if args.output:
            Path(args.output).write_text(json.dumps(document, indent=2), encoding="utf-8")
        print(f"Imported {len(document['records'])} mapped records")
    else:
        path = Path(args.file)
        strings = esm.read_strings(args.strings) if args.strings else {}
        count = 0
        with conn, path.open("rb") as f:
            conn.execute("DELETE FROM raw_records WHERE source=?", (path.name,))
            for record in esm.records(f, strings):
                conn.execute("INSERT OR REPLACE INTO raw_records VALUES (?,?,?,?)",
                    (path.name, record["form_id"], record["signature"], json.dumps(record)))
                count += 1
        print(f"Indexed {count} records from {path.name}")
    conn.close()

if __name__ == "__main__":
    main()
