import argparse
import json
import mimetypes
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from . import db, inventory, sim, curves, refresh, range_model, trace, attachment_evidence, eligibility_trace

STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_BODY = 32 * 1024 * 1024

def serve(database, host, port):
    initial = db.connect(database)
    initial.close()
    manager = refresh.RefreshManager(database)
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
            if path == "/api/refresh":
                self.reply(200, manager.response())
            elif path == "/api/state":
                try:
                    conn = db.connect(database, initialize=False)
                    try:
                        self.reply(200, {"inventory": db.inventory(conn), "catalog": db.catalog(conn),
                                         "provenance":db.provenance(conn), "configurations":db.configurations(conn)})
                    finally:
                        conn.close()
                except sqlite3.OperationalError:
                    self.reply(503, {"error": "Database temporarily busy. Please try again."})
            elif path in ("/", "/app.js", "/mod_search.js", "/style.css"):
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
                with db.connect(database, initialize=False) as conn:
                    if path == "/api/refresh":
                        saved = manager.response()["settings"]
                        folder = data.get("folder") or saved.get("folder")
                        if not folder: raise ValueError("Enter the Fallout 76 Data folder")
                        manager.start(folder, data.get("strings", saved.get("strings", "")))
                        self.reply(202, {"ok":True})
                    elif path == "/api/inventory":
                        items = inventory.parse_inventory(data["text"])
                        if not items:
                            raise ValueError("No supported equipment found; existing inventory preserved")
                        import_id = db.save_inventory(conn, items, data["text"])
                        self.reply(200, {"count": len(items), "import_id":import_id})
                    elif path == "/api/configuration":
                        saved_at = db.save_configuration(conn, data)
                        self.reply(200, {"confirmed_at":saved_at})
                    elif path == "/api/catalog":
                        db.import_catalog(conn, data, {"origin":"catalog_import", "game_build":None,
                                                       "load_order":None, "extractor_revision":None})
                        self.reply(200, {"count": len(data["records"])})
                    elif path == "/api/compatibility/observation":
                        observation_id=db.save_compatibility_observation(conn,data)
                        self.reply(200, {'id':observation_id,'status':'user_reported_attached'})
                    elif path == "/api/compatibility":
                        # Use one SQLite read snapshot for the catalog and all raw
                        # records, even if a refresh publishes concurrently.
                        conn.execute('BEGIN')
                        catalog = {x["id"]: x for x in db.catalog(conn)}
                        base = catalog.get(data.get("base"))
                        mod = catalog.get(data.get("mod"))
                        if not base or base.get("kind") not in ("weapon", "armor", "power_armor"):
                            raise ValueError("Unknown catalog base")
                        if not mod or mod.get("kind") not in ("mod", "legendary"):
                            raise ValueError("Unknown catalog mod")
                        result = attachment_evidence.inspect(conn, base, [mod])
                        item = result['selected'][0] if result['selected'] else {}
                        if item.get('slot_relation') == 'different_record_type':
                            status = 'structurally_incompatible'
                        elif base['id'] in mod.get('targets', []):
                            status = 'catalog_candidate_unverified'
                        else:
                            status = 'unknown'
                        details=eligibility_trace.inspect(conn,base,mod)
                        provenance=db.provenance(conn)
                        snapshot=provenance.get('catalog_snapshot')
                        snapshot_id=snapshot['id'] if snapshot else None
                        observations=db.compatibility_observations(conn,snapshot_id,base['id'],mod['id'])
                        conn.commit()
                        stored=db.save_compatibility_evidence(conn,snapshot_id,base['id'],mod['id'],
                            'structural-trace-1',status,{'attachment':result,'eligibility':details})
                        self.reply(200, {'status':status, 'evidence':result,
                                         'item_list_and_condition_trace':details,
                                         'provenance':provenance,
                                         'observations':observations,
                                         'evidence_storage':{'saved':stored,'snapshot_id':snapshot_id,
                                             'revision':'structural-trace-1',
                                             'scope':'base_and_mod_only_no_selected_configuration'},
                                         'note':'Record checks do not confirm actual game crafting rules.'})
                    elif path in ("/api/simulate", "/api/trace"):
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
                                raise ValueError("Mod is not in this base's supported catalog target list; compatibility may be unknown or incompatible")
                            slot = (mod["kind"], mod["slot"])
                            if slot in slots:
                                raise ValueError("Duplicate mod slot")
                            slots.add(slot)
                            mods.append(mod)
                        if path == "/api/trace":
                            level = data.get("level")
                            if type(level) is not int or not 1 <= level <= 1000:
                                raise ValueError("Level must be an integer from 1 to 1000")
                            result = trace.build(conn, base, mods, level)
                            item_id = data.get("inventory_reference_id")
                            if item_id is not None:
                                if type(item_id) is not int:
                                    raise ValueError("Invalid inventory reference")
                                observed = bases.get("inventory:" + str(item_id))
                                if not observed or observed.get("kind") != base.get("kind"):
                                    raise ValueError("Inventory reference missing or equipment category differs")
                                result["observed_card"] = {"item_id":item_id, "name":observed.get("name"),
                                    "level":observed.get("level"), "stats":observed.get("stats",{}),
                                    "mapping_status":"user_selected_comparison_only"}
                                result["configuration"]["inventory_mapping"] = "user_selected_comparison_only"
                                result["range"]["exported_display_range"] = observed.get("stats",{}).get("display_range_exported")
                                result["blockers"].append("Inventory reference is manually selected for comparison; base identity and installed mods are not verified.")
                            self.reply(200, result)
                            return
                        result = sim.result(base, mods)
                        result["contract_version"] = "result-1"
                        result["configuration"] = {"base_id":base.get("id"), "level":data.get("level"),
                                                    "selected_mod_ids":[mod.get("id") for mod in mods]}
                        result["base"].update({"id":base.get("id"), "name":base.get("name"),
                                               "kind":base.get("kind"), "source":base.get("source", "catalog")})
                        result["projected"]["evidence"] = {}
                        # Range uses native records, not normalized OMOD operations.
                        if base.get("kind") == "weapon":
                            range_result = range_model.estimate(conn, base, mods)
                            if range_result["status"] == "estimated":
                                result["projected"]["values"]["range_estimate"] = range_result["estimate"]
                                result["projected"]["fields"]["range_estimate"] = {
                                    "status":"partial", "reason":"Experimental conversion; archive overrides and runtime behavior are unverified.",
                                    "contributed":bool(range_result.get("operations"))}
                                result["base"]["fields"].setdefault("range_estimate", {
                                    "status":"missing", "reason":"No unmodified displayed-range estimate is available."})
                            else:
                                result["projected"]["fields"]["range_estimate"] = {
                                    "status":"unsupported", "reason":"Range estimate unavailable. " + " ".join(range_result.get("blockers", [])),
                                    "contributed":False}
                            result["projected"]["evidence"]["range"] = range_result
                        else:
                            range_result = None
                        level = data.get("level")
                        curve_result = None
                        if level is not None:
                            if type(level) is not int or not 1 <= level <= 1000:
                                raise ValueError("Level must be an integer from 1 to 1000")
                            link = base.get("curve_links", {}).get("CVT0")
                            if link:
                                point = curves.exact(link.get("points", []), level)
                                curve_result = {"status":"supported" if point is not None else "missing",
                                                "reason":"Exact recorded curve point; not asserted as a final stat." if point is not None else "No unique point is recorded for this level.",
                                                "level":level, "point":point, "form_id":link.get("form_id"),
                                                "path":link.get("path"), "source":link.get("source"),
                                                "source_sha256":link.get("source_sha256"), "file_sha256":link.get("sha256")}
                                if point is not None and base.get("kind") == "weapon":
                                    estimated_base = dict(base, stats=dict(base.get("stats", {}), damage=point))
                                    estimate = sim.result(estimated_base, mods)["projected"]["values"].get("damage")
                                    if estimate is not None:
                                        curve_result["damage_estimate"] = estimate
                                        curve_result["damage_estimate_status"] = "partial"
                            else:
                                curve_result = {"status":"missing", "reason":"No uniquely resolved CVT0 curve is linked to this base item.", "level":level}
                            result["projected"]["evidence"]["curve"] = curve_result
                        result["provenance"] = db.provenance(conn)
                        result["assumptions"] = ["Catalog effects and runtime conditions are incomplete.",
                                                  "Catalog snapshot metadata does not verify game build or archive load order."]
                        self.reply(200, result)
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
            except sqlite3.OperationalError:
                self.reply(503, {"error": "Database temporarily busy. Please try again."})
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
