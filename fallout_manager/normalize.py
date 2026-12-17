"""Build a catalog from explicit, version-specific mappings of indexed records."""
import json
import struct

FORMATS = {"u8":"<B", "u16":"<H", "u32":"<I", "i32":"<i", "f32":"<f"}

def build(conn, mapping):
    source = mapping["source"]
    records = []
    for spec in mapping["records"]:
        form_id = spec["form_id"]
        if isinstance(form_id, str):
            form_id = int(form_id, 0)
        row = conn.execute("SELECT data FROM raw_records WHERE source=? AND form_id=?",
                           (source, form_id)).fetchone()
        if not row:
            raise ValueError(f"Missing form {form_id:#x}")
        raw = json.loads(row[0])
        item = {k:v for k,v in spec.items() if k not in ("form_id","stats")}
        item["name"] = item.get("name") or raw["name"]
        item["source_form_id"] = f"0x{form_id:08X}"
        item["stats"] = {}
        for key, field in spec.get("stats", {}).items():
            if isinstance(field, (int,float)):
                item["stats"][key] = field
                continue
            candidates = [f for f in raw["fields"] if f["tag"] == field["tag"]]
            index = field.get("index", 0)
            if index < 0 or index >= len(candidates):
                raise ValueError(f"Missing {field['tag']} for {form_id:#x}")
            fmt = FORMATS[field["type"]]
            try:
                value = struct.unpack_from(fmt, bytes.fromhex(candidates[index]["hex"]), field.get("offset",0))[0]
            except struct.error as exc:
                raise ValueError(f"Invalid field mapping for {form_id:#x}: {key}") from exc
            item["stats"][key] = value
        records.append(item)
    return {"schema":1,"version":mapping.get("version",source),"records":records}
