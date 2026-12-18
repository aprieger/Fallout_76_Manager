import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from . import db, inventory, sim

STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_BODY = 32 * 1024 * 1024

def serve(database, host, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, content_type="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/state":
                with db.connect(database) as conn:
                    self.reply(200, {"inventory": db.inventory(conn), "catalog": db.catalog(conn)})
            elif path in ("/", "/app.js", "/style.css"):
                file = STATIC / ("index.html" if path == "/" else path[1:])
                self.reply(200, file.read_bytes(), mimetypes.guess_type(file)[0] or "text/plain")
            else:
                self.reply(404, {"error": "Not found"})

        def do_POST(self):
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc != self.headers.get("Host"):
                self.reply(403, {"error": "Cross-origin request rejected"})
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= MAX_BODY:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                path = urlparse(self.path).path
                with db.connect(database) as conn:
                    if path == "/api/inventory":
                        items = inventory.parse_inventory(data["text"])
                        if not items:
                            raise ValueError("No supported equipment found; existing inventory preserved")
                        db.save_inventory(conn, items)
                        self.reply(200, {"count": len(items)})
                    elif path == "/api/catalog":
                        db.import_catalog(conn, data)
                        self.reply(200, {"count": len(data["records"])})
                    elif path == "/api/simulate":
                        bases = {"inventory:" + str(x["id"]): x for x in db.inventory(conn)}
                        catalog = {x["id"]: x for x in db.catalog(conn)}
                        base = catalog.get(data.get("base")) or bases.get(str(data.get("base")))
                        if not base:
                            raise ValueError("Unknown base item")
                        mods = []
                        slots = set()
                        for key in data.get("mods", []):
                            mod = catalog.get(key)
                            if not mod or mod["kind"] not in ("mod", "legendary"):
                                raise ValueError("Unknown mod")
                            if base.get("id") not in mod["targets"]:
                                raise ValueError("Mod is not compatible with base")
                            slot = (mod["kind"], mod["slot"])
                            if slot in slots:
                                raise ValueError("Duplicate mod slot")
                            slots.add(slot)
                            mods.append(mod)
                        self.reply(200, {"stats": sim.calculate(base, mods), "partial": any(m.get("effects_unresolved", False) for m in mods)})
                    elif path == "/api/kind":
                        kind = data["kind"]
                        if kind not in inventory.KINDS:
                            raise ValueError("Invalid kind")
                        row = conn.execute("SELECT data FROM inventory WHERE id=?", (data["id"],)).fetchone()
                        if not row: raise ValueError("Unknown item")
                        item = json.loads(row[0])
                        item["kind"] = kind
                        conn.execute("UPDATE inventory SET data=? WHERE id=?", (json.dumps(item), data["id"]))
                        self.reply(200, {"ok": True})
                    else:
                        self.reply(404, {"error": "Not found"})
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                self.reply(400, {"error": str(exc)})
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Fallout 76 Manager at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="fallout.sqlite")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    serve(args.db, args.host, args.port)

if __name__ == "__main__":
    main()
