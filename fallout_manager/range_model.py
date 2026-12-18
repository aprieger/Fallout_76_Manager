"""Evidence-scoped displayed range estimates from weapon templates and OMODs."""
import json
import math
import struct

FACTOR = 0.0468
SOURCE = "SeventySix.esm"
class Unsupported(ValueError):
    pass

def field(record, tag):
    return [bytes.fromhex(x["hex"]) for x in record.get("fields", []) if x["tag"] == tag]

def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]

def default_roots(record):
    candidates = [b for b in field(record, "OBTS") if len(b) >= 18 and b[14] == 1]
    if len(candidates) != 1:
        raise Unsupported("Default attachment template is missing or ambiguous")
    data = candidates[0]
    count, props = struct.unpack_from("<II", data)
    if data[15] or props or struct.unpack_from("<h", data, 12)[0] != -1 or data[8] or data[10]:
        raise Unsupported("Default template uses unsupported conditions or properties")
    offset = 18
    if len(data) != offset + count * 7:
        raise Unsupported("Unsupported default template layout")
    roots = []
    for i in range(count):
        pos = offset + i * 7
        if data[pos+4:pos+7] != b"\0\0\1":
            raise Unsupported("Default template has optional or conditional attachments")
        roots.append(u32(data, pos))
    return roots

def parse_mod(record):
    if record.get("signature") != "OMOD" or record.get("form_version", 0) < 192:
        raise Unsupported("Unsupported attachment record or version")
    if any(field(record, tag) for tag in ("ENAM", "DNAM", "FNAM", "XNAM", "VMAD")):
        raise Unsupported("Attachment has conditions or dependencies")
    data = field(record, "DATA")
    if len(data) != 1 or len(data[0]) < 28:
        raise Unsupported("Attachment data is missing")
    b = data[0]
    if b[10:14] != b"WEAP":
        raise Unsupported("Unsupported attachment collection")
    count, props = struct.unpack_from("<II", b)
    pos = 20
    try:
        parents = u32(b, pos)
        pos += 4 + parents * 4
        items = u32(b, pos)
        pos += 4 + items * 8
        if items or pos + count * 7 + props * 24 != len(b):
            raise Unsupported("Unsupported attachment layout")
        children = []
        for i in range(count):
            off = pos + i * 7
            if b[off+4:off+7] != b"\0\0\1":
                raise Unsupported("Attachment includes optional or conditional choices")
            children.append(u32(b, off))
        pos += count * 7
        operations = []
        for i in range(props):
            off = pos + i * 24
            value_type, function = b[off], b[off+4]
            prop = struct.unpack_from("<H", b, off+8)[0]
            if prop in (31,):
                continue
            # Magic and actor-value effects can change range indirectly.
            if prop in (65, 94) or prop > 114:
                raise Unsupported("Attachment contains an effect with unknown range behavior")
            if prop != 3:
                continue
            value, second = struct.unpack_from("<ff", b, off+12)
            curve = u32(b, off+20)
            if value_type != 1 or function not in (0, 1, 2) or second != 0 or curve or not math.isfinite(value):
                raise Unsupported("Unsupported or curve-driven range operation")
            operations.append({"function":function, "value":value})
        return u32(b, 16), children, operations
    except (IndexError, struct.error):
        raise Unsupported("Malformed attachment data")

def estimate(conn, base, mods):
    def get(fid):
        row = conn.execute("SELECT data FROM raw_records WHERE source=? AND form_id=?", (SOURCE, fid)).fetchone()
        if not row: raise Unsupported(f"Missing game record {fid:08X}")
        return json.loads(row[0])
    result = {"status":"unsupported","estimate":None,"blockers":[],"operations":[]}
    try:
        if base.get("kind") != "weapon" or not str(base.get("id", "")).startswith("esm:"):
            raise Unsupported("Range estimation requires extracted weapon records")
        fid = int(base["id"][4:], 16)
        weapon = get(fid)
        if weapon.get("signature") != "WEAP" or weapon.get("form_version",0) < 201:
            raise Unsupported("Unsupported weapon record or version")
        if any(field(weapon, tag) for tag in ("CNAM", "NNAM", "EITM")):
            raise Unsupported("Weapon has an unsupported template or embedded effect")
        dnam = field(weapon, "DNAM")
        if len(dnam) != 1 or len(dnam[0]) < 69:
            raise Unsupported("Weapon range field is missing")
        raw = struct.unpack_from("<f", dnam[0], 28)[0]
        if not math.isfinite(raw) or raw <= 0 or dnam[0][68] != 9:
            raise Unsupported("Range estimate is limited to supported ranged weapons")
        roots = default_roots(weapon)
        slots = {}
        for root in roots:
            slot, _, _ = parse_mod(get(root))
            if slot and slot in slots:
                raise Unsupported("Default attachments share a slot")
            if slot: slots[slot] = root
        selected_roots = []
        for mod in mods:
            if mod.get("kind") == "legendary":
                raise Unsupported("Selected legendary effect has not been checked for range")
            if mod.get("kind") != "mod" or not mod.get("source_form_id"):
                raise Unsupported("Selected attachment has no game record")
            selected = int(mod["source_form_id"], 16)
            slot, _, _ = parse_mod(get(selected))
            if not slot or slot not in slots:
                raise Unsupported("Selected attachment cannot be mapped to a default slot")
            slots[slot] = selected
            selected_roots.append(selected)
        selected_by_slot = {parse_mod(get(fid))[0]:fid for fid in selected_roots}
        chosen = [selected_by_slot.get(parse_mod(get(root))[0],root) for root in roots]
        active, seen, operations = set(), set(), []
        def walk(mid):
            if mid in active: raise Unsupported("Cyclic attachment links")
            if mid in seen: raise Unsupported("Shared attachment appears multiple times")
            if len(seen) >= 500: raise Unsupported("Too many linked attachments")
            active.add(mid)
            rec = get(mid)
            _, children, ops = parse_mod(rec)
            for op in ops:
                operations.append({"form_id":f"{mid:08X}", "editor_id":rec.get("editor_id", ""), **op})
            for child in children: walk(child)
            active.remove(mid)
            seen.add(mid)
        for root in chosen: walk(root)
        if len(operations) > 1:
            raise Unsupported("Multiple range operations require verified ordering")
        adjusted = raw
        if operations:
            op = operations[0]
            if op["function"] == 0: adjusted = op["value"]
            elif op["function"] == 1: adjusted = raw * (1 + op["value"])
            else: adjusted = raw + op["value"]
        if not math.isfinite(adjusted) or adjusted < 0:
            raise Unsupported("Invalid adjusted range")
        result.update(status="estimated", raw_max=raw, adjusted_max=adjusted,
                      factor=FACTOR, estimate=adjusted*FACTOR, operations=operations,
                      notes=["Experimental 0.0468 conversion; archive overrides and runtime behavior are unverified."])
    except (Unsupported, ValueError, KeyError) as exc:
        result["blockers"].append(str(exc))
    return result
