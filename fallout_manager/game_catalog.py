"""Conservative, single-master catalog builder. Unresolved rules never grant compatibility.

Field definitions refer to TES5Edit Core/wbDefinitionsFO76.pas. This is a partial
reader; records outside the supported layouts remain available in raw_records.
"""
import json
import math
import re
import struct
from . import curves, range_model

def fields(record, tag):
    return [bytes.fromhex(f["hex"]) for f in record.get("fields", []) if f["tag"] == tag]

def words(record, tag):
    result = []
    for data in fields(record, tag):
        if len(data) % 4:
            raise ValueError("Malformed form ID array")
        result.extend(x[0] for x in struct.iter_unpack("<I", data))
    return result

def first(record, tag):
    values = fields(record, tag)
    return values[0] if values else b""

def ident(fid):
    return f"esm:{fid:08X}"

def weapon_stats(record):
    # DNAM layout in xEdit for form versions >= 201 (all preceding gates enabled).
    data = first(record, "DNAM")
    if record.get("form_version", 0) < 201 or len(data) < 130:
        return {}
    u16 = lambda off: struct.unpack_from("<H", data, off)[0]
    f32 = lambda off: struct.unpack_from("<f", data, off)[0]
    return {"damage": u16(81), "$CAPACITY": u16(64), "weight": f32(73),
            "range": f32(28), "attack_delay_seconds": f32(36),
            "$APCost": f32(126)}

def armor_stats(record, raw):
    data = first(record, "DATA")
    stats = {}
    if len(data) >= 8:
        stats["weight"] = struct.unpack_from("<f", data, 4)[0]
    damage = first(record, "DAMA")
    stride = 12 if record.get("form_version", 0) >= 152 else 8
    if len(damage) % stride:
        return stats
    for off in range(0, len(damage), stride):
        dtype, amount = struct.unpack_from("<II", damage, off)
        name = raw.get(dtype, {}).get("editor_id", "")
        if re.search(r"physical|ballistic", name, re.I):
            stats["physical_resistance"] = amount
    return stats

def mod_header(record):
    data = first(record, "DATA")
    if record.get("form_version", 0) < 107 or len(data) < 20:
        return None
    form_type = data[10:14]
    point = struct.unpack_from("<I", data, 16)[0]
    return form_type, point

def pair_filters(record, tag):
    out = []
    for data in fields(record, tag):
        if len(data) % 12:
            raise ValueError("Malformed legendary filter")
        out.extend(struct.iter_unpack("<III", data))
    return out

def mod_effects(record):
    data = first(record, "DATA")
    if record.get("form_version", 0) < 192 or len(data) < 20:
        return [], True
    count = struct.unpack_from("<I", data, 4)[0]
    if count > (len(data) - 20) // 24:
        return [], True
    props = data[len(data)-count*24:] if count else b""
    form_type = data[10:14]
    names = ({3:"range", 4:"attack_delay_seconds", 12:"$CAPACITY",
              28:"damage", 30:"weight", 79:"$APCost"}
             if form_type == b"WEAP" else {4:"weight"} if form_type == b"ARMO" else {})
    effects, unresolved = [], bool(struct.unpack_from("<I", data, 0)[0])
    for off in range(0, len(props), 24):
        value_type, function = props[off], props[off+4]
        prop = struct.unpack_from("<H", props, off+8)[0]
        step = struct.unpack_from("<I", props, off+20)[0]
        if prop not in names or value_type not in (0, 1) or step:
            unresolved = True
            continue
        value = struct.unpack_from("<i" if value_type == 0 else "<f", props, off+12)[0]
        if not math.isfinite(value):
            unresolved = True
            continue
        if function in (0, 2):
            effects.append({"stat":names[prop], "op":"set" if function == 0 else "add", "value":value})
        else:
            # MUL+ADD and conditional/curve values need further validation.
            unresolved = True
    return effects, unresolved

def build(conn, source):
    rows = conn.execute("SELECT data FROM raw_records WHERE source=?", (source,))
    raw = {r["form_id"]: r for row in rows for r in [json.loads(row[0])]}
    if not raw:
        raise ValueError("Extract this source first")
    tables = curves.load(conn)
    bases, mods = {}, {}
    for fid, r in raw.items():
        sig = r["signature"]
        if sig in ("WEAP", "ARMO") and not (r["flags"] & 4):
            if not r.get("name") or not first(r, "FULL"):
                continue
            keywords = set(words(r, "KWDA"))
            keyword_names = [raw.get(k, {}).get("editor_id", "") for k in keywords]
            pa = sig == "ARMO" and any(re.search(r"armor.*power|power.*armor", n, re.I) for n in keyword_names)
            kind = "weapon" if sig == "WEAP" else "power_armor" if pa else "armor"
            stats = weapon_stats(r) if sig == "WEAP" else armor_stats(r, raw)
            bases[fid] = {"id":ident(fid), "kind":kind, "name":r["name"],
                         "stats":stats, "source_form_id":f"{fid:08X}",
                         "source":source, "curve_links":curves.resolve(r, raw, tables),
                         "keywords":keywords, "signature":sig,
                         "points":set(words(r, "APPR"))}
        elif sig == "OMOD":
            mods[fid] = r
    # Recognize slots established by the default WEAP template, including
    # slots contributed by default attachments rather than the base APPR.
    for base in bases.values():
        if base["kind"] != "weapon":
            continue
        try:
            for root_id in range_model.default_roots(raw[int(base["source_form_id"], 16)]):
                root = raw.get(root_id)
                if root is not None:
                    slot, _, _ = range_model.parse_mod(root)
                    if slot:
                        base["points"].add(slot)
        except range_model.Unsupported:
            pass
    output = []
    for base in bases.values():
        output.append({k:v for k,v in base.items() if k not in ("keywords","signature","points")})
    targets = {}
    # Ordinary mods with an explicit matching attachment point. Complex
    # association/filter/dependency rules are deliberately excluded.
    for fid, r in mods.items():
        if r["flags"] & (0x10 | 0x80 | 0x100 | 0x200 | 4):
            continue
        header = mod_header(r)
        if not header or not header[1] or words(r, "FNAM") or any(words(r, "DNAM")) or any(words(r, "ENAM")) or any(field.get("tag") in ("XNAM", "VMAD") for field in r.get("fields", [])):
            continue
        required_keywords = words(r, "MNAM")
        # Only the one-keyword case is interpreted here. More complex filters
        # remain excluded until their semantics are independently validated.
        if len(required_keywords) > 1:
            continue
        form_type, point = header
        for bid, base in bases.items():
            if (base["signature"].encode() == form_type and point in base["points"]
                and (not required_keywords or required_keywords[0] in base["keywords"])):
                targets.setdefault((fid, "mod", f"point:{point:08X}"), set()).add(base["id"])
    def members(fid, seen=None):
        seen = set() if seen is None else seen
        if fid in seen: return set()
        seen.add(fid)
        if fid in bases: return {fid}
        r = raw.get(fid, {})
        if r.get("signature") != "FLST": return set()
        result = set()
        for child in words(r, "LNAM"):
            result.update(members(child, seen))
        return result
    for r in raw.values():
        if r["signature"] != "LGDI" or any(words(r, "ENAM")):
            continue
        lists = words(r, "ANAM")
        pairs = first(r, "BNAM")
        if len(lists) != 1 or len(pairs) % 8:
            continue
        eligible = members(lists[0])
        try:
            includes, excludes = pair_filters(r, "CNAM"), pair_filters(r, "DNAM")
        except ValueError:
            continue
        by_slot = {}
        for slot, mid in struct.iter_unpack("<II", pairs):
            by_slot.setdefault(slot, []).append(mid)
        for slot, entries in by_slot.items():
            if slot > 3: continue
            for index, mid in enumerate(entries):
                mod = mods.get(mid, {})
                if not mod or not (mod["flags"] & 0x10): continue
                header = mod_header(mod)
                if not header or header[0] not in (b"WEAP", b"ARMO"): continue
                # Filters reference an index relative to the first entry in
                # this star slot. Reject the whole slot on invalid references.
                if any(s == slot and idx >= len(entries) for s,idx,kw in includes + excludes):
                    continue
                inc = [kw for s,idx,kw in includes if s == slot and idx == index]
                exc = [kw for s,idx,kw in excludes if s == slot and idx == index]
                for bid in eligible:
                    base = bases[bid]
                    if base["signature"].encode() != header[0]: continue
                    if inc and not any(kw in base["keywords"] for kw in inc): continue
                    if any(kw in base["keywords"] for kw in exc): continue
                    targets.setdefault((mid, "legendary", str(slot+1)), set()).add(base["id"])
    for (fid, kind, slot), ids in targets.items():
        r = mods[fid]
        effects, unresolved = mod_effects(r)
        output.append({"id":f"{ident(fid)}:{kind}:{slot}", "kind":kind,
                       "name":r.get("name") or r["editor_id"], "slot":slot,
                       "targets":sorted(ids), "effects":effects, "effects_unresolved":unresolved,
                       "slot_label": (raw.get(int(slot.split(":")[1], 16), {}).get("editor_id") or slot)
                           if kind == "mod" else f"Legendary star {slot}",
                       "source_form_id":f"{fid:08X}", "source":source})
    return {"schema":1, "version":source, "records":output}
