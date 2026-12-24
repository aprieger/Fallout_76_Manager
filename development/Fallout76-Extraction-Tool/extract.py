#!/usr/bin/env python3
"""Create a compact read-only Fallout 76 research bundle using Python's standard library."""
import argparse
import hashlib
import json
import os
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

SCRIPT_VERSION = "1.0.0"
SIGS = {b"WEAP", b"ARMO", b"OMOD", b"KYWD", b"CURV", b"AMMO", b"PROJ", b"EXPL",
        b"ENCH", b"MGEF", b"PERK", b"COBJ", b"LGDI", b"FLST", b"DMGT", b"AVIF"}
LIMIT = 128 * 1024 * 1024
PREFIX = "misc/curvetables/json/"

def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1024 * 1024): h.update(block)
    return h.hexdigest()

def read_exact(f, n):
    value = f.read(n)
    if len(value) != n: raise ValueError("Unexpected end of file")
    return value

def subrecords(body):
    i, extended = 0, None
    while i < len(body):
        if i + 6 > len(body): raise ValueError("Truncated subrecord header")
        sig, size = struct.unpack_from("<4sH", body, i)
        i += 6
        if sig == b"XXXX":
            if size != 4 or extended is not None or i + 4 > len(body):
                raise ValueError("Invalid extended subrecord")
            extended = struct.unpack_from("<I", body, i)[0]
            i += 4
            continue
        if extended is not None:
            size, extended = extended, None
        if i + size > len(body): raise ValueError("Truncated subrecord")
        yield sig.decode("ascii", "replace"), body[i:i+size]
        i += size
    if extended is not None: raise ValueError("Dangling extended subrecord")

def records(path):
    total = path.stat().st_size
    with path.open("rb") as f:
        def walk(end):
            while f.tell() < end:
                start = f.tell()
                if end - start < 24: raise ValueError("Truncated record header")
                header = read_exact(f, 24)
                sig, size = struct.unpack_from("<4sI", header)
                if sig == b"GRUP":
                    stop = start + size
                    if size < 24 or stop > end: raise ValueError("Invalid group size")
                    yield from walk(stop)
                    continue
                if size > end - f.tell(): raise ValueError("Record extends beyond group")
                if sig not in SIGS:
                    f.seek(size, 1)
                    continue
                if size > LIMIT: raise ValueError("Record exceeds size limit")
                flags, form = struct.unpack_from("<II", header, 8)
                body = read_exact(f, size)
                if flags & 0x40000:
                    if len(body) < 4: raise ValueError("Invalid compressed record")
                    expected = struct.unpack_from("<I", body)[0]
                    if expected > LIMIT: raise ValueError("Expanded record exceeds size limit")
                    d = zlib.decompressobj()
                    body = d.decompress(body[4:], LIMIT + 1)
                    if not d.eof or len(body) != expected: raise ValueError("Invalid compressed record")
                fields = [{"tag": tag, "hex": data.hex()} for tag, data in subrecords(body)]
                editor = next((bytes.fromhex(x["hex"]).rstrip(b"\0").decode("utf-8","replace")
                               for x in fields if x["tag"] == "EDID"), "")
                yield {"form_id":f"{form:08X}", "signature":sig.decode("ascii"),
                       "editor_id":editor, "flags":flags,
                       "form_version":struct.unpack_from("<H",header,20)[0],
                       "payload_sha256":hashlib.sha256(body).hexdigest(), "fields":fields}
            if f.tell() != end: raise ValueError("Group boundary mismatch")
        yield from walk(total)

def ba2_curves(path):
    with path.open("rb") as f:
        magic, version, kind, count, names = struct.unpack("<4sI4sIQ", read_exact(f,24))
        if magic != b"BTDX" or kind != b"GNRL" or version != 1:
            raise ValueError("Unsupported BA2 format. Extract the archive with B.A.E. and provide the extracted folder.")
        if count > 2_000_000: raise ValueError("Invalid BA2 entry count")
        index = []
        for _ in range(count):
            row = struct.unpack("<I4sIIQIII", read_exact(f,36))
            index.append((row[4],row[5],row[6]))
        f.seek(names)
        for off, packed, size in index:
            n = struct.unpack("<H",read_exact(f,2))[0]
            name = read_exact(f,n).decode("utf-8","replace").replace("\\","/")
            if not name.casefold().startswith(PREFIX) or not name.casefold().endswith(".json"): continue
            pos = f.tell()
            if max(packed,size) > LIMIT: raise ValueError("BA2 entry exceeds size limit")
            f.seek(off)
            data = read_exact(f,packed or size)
            if packed:
                d = zlib.decompressobj()
                data = d.decompress(data,LIMIT+1)
                if not d.eof or len(data) != size: raise ValueError("Unsupported BA2 compression or truncated entry")
            yield name[len(PREFIX):], data
            f.seek(pos)

def folder_curves(path):
    root = path / "misc" / "curvetables" / "json"
    if not root.is_dir(): root = path
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() == ".json" and not p.is_symlink():
            yield p.relative_to(root).as_posix(), p.read_bytes()

def safe_curve_name(name):
    name = name.replace("\\","/").lower()
    if name.startswith(PREFIX): name = name[len(PREFIX):]
    if not name or ":" in name or any(p in ("",".","..") for p in name.split("/")):
        raise ValueError("Unsafe curve path")
    return name

def build(esm, source, output, version=None):
    if not esm.is_file(): raise ValueError("SeventySix.esm was not found")
    if not source.exists(): raise ValueError("Curve archive or folder was not found")
    if output.exists(): raise ValueError("Output file already exists. Choose a different filename.")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="f76-research-",suffix=".tmp",dir=output.parent,delete=False) as tmp:
            temp_path = Path(tmp.name)
        counts, matches, curve_count, seen, curve_hashes = {}, [], 0, set(), {}
        print("Hashing ESM and reading game records. This may take several minutes.",flush=True)
        esm_hash = file_hash(esm)
        with zipfile.ZipFile(temp_path,"w",zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
            with z.open("records.jsonl","w",force_zip64=True) as out:
                for r in records(esm):
                    sig=r["signature"]
                    counts[sig]=counts.get(sig,0)+1
                    if sig=="WEAP" and any(x in r["editor_id"].lower() for x in ("10mm","flamer","drill","autogrenade")):
                        matches.append({"form_id":r["form_id"],"editor_id":r["editor_id"]})
                    out.write((json.dumps(r,separators=(",",":"),ensure_ascii=True)+"\n").encode())
            if not counts.get("WEAP"): raise ValueError("No weapon records found. Check the ESM file.")
            print("Collecting curve tables.",flush=True)
            iterator = folder_curves(source) if source.is_dir() else ba2_curves(source)
            for name,data in iterator:
                name = safe_curve_name(name)
                if name in seen: raise ValueError("Duplicate curve path: "+name)
                if len(data) > 8*1024*1024: raise ValueError("Curve file too large: "+name)
                obj = json.loads(data.decode("utf-8-sig"))
                if not isinstance(obj,dict) or "curve" not in obj: continue
                seen.add(name)
                curve_hashes[name] = hashlib.sha256(data).hexdigest()
                z.writestr("curves/"+name,data)
                curve_count += 1
            if not curve_count: raise ValueError("No curve tables found. Select the extracted JSON folder or Startup BA2.")
            manifest={"schema":"fallout76-research-bundle/1","script_version":SCRIPT_VERSION,
                      "game_version":version or None,"esm":{"filename":esm.name,"sha256":esm_hash},
                      "curves":{"source_type":"folder" if source.is_dir() else "ba2",
                                "archive_sha256":None if source.is_dir() else file_hash(source),
                                "count":curve_count,"file_sha256":curve_hashes,"precedence":"not verified"},
                      "record_counts":counts,"example_name_matches":matches,
                      "notes":["All records of selected types are included; not all are player weapons or obtainable.",
                               "Raw subrecords are evidence, not validated runtime calculations.",
                               "No inventory, account name, installation paths, or game binary files are included.",
                               "Archive overrides, load order and version are not automatically verified."]}
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
        os.replace(temp_path,output)
        temp_path = None
        print(f"Created {output} ({output.stat().st_size / 1024 / 1024:.1f} MB)")
        print(f"Saved {sum(counts.values())} records and {curve_count} curve tables.")
    finally:
        if temp_path is not None: temp_path.unlink(missing_ok=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--esm",type=Path,required=True)
    parser.add_argument("--curves",type=Path,required=True,help="Startup BA2 or B.A.E. extracted folder")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--game-version",help="Optional game version, copied into manifest")
    args=parser.parse_args()
    try: build(args.esm,args.curves,args.out,args.game_version)
    except (OSError,ValueError,struct.error,json.JSONDecodeError,RecursionError) as e:
        print("Extraction failed:",e,file=sys.stderr)
        return 1
    return 0

if __name__=="__main__": sys.exit(main())
