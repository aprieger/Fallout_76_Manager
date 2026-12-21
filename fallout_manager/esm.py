"""Read Bethesda 24-byte plugin records. Preserve undecoded subrecords for inspection."""
import struct
import zlib

INTEREST = {b"WEAP", b"ARMO", b"OMOD", b"KYWD", b"COBJ", b"AVIF", b"STAT", b"GLOB", b"LGDI", b"FLST", b"DMGT", b"CURV", b"AMMO", b"PROJ", b"EXPL", b"ENCH", b"MGEF", b"PERK", b"LVLI", b"CNDF", b"ENTM"}
MAX_RECORD = 128 * 1024 * 1024

def subrecords(data):
    pos, extended = 0, None
    while pos < len(data):
        if pos + 6 > len(data):
            raise ValueError("Truncated subrecord header")
        sig, size = struct.unpack_from("<4sH", data, pos)
        pos += 6
        if sig == b"XXXX":
            if size != 4 or pos + 4 > len(data):
                raise ValueError("Invalid XXXX")
            extended = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            continue
        size = extended if extended is not None else size
        extended = None
        if pos + size > len(data):
            raise ValueError("Truncated subrecord")
        yield sig.decode("ascii", "replace"), data[pos:pos+size]
        pos += size

def records(stream, strings=None):
    strings = strings or {}
    def walk(end=None):
        while end is None or stream.tell() < end:
            start = stream.tell()
            header = stream.read(24)
            if not header and end is None:
                return
            if len(header) != 24:
                raise ValueError("Truncated record header")
            sig, size = struct.unpack_from("<4sI", header)
            if sig == b"GRUP":
                stop = start + size
                if size < 24 or (end is not None and stop > end):
                    raise ValueError("Invalid group length")
                yield from walk(stop)
                continue
            flags, form_id = struct.unpack_from("<II", header, 8)
            if end is not None and stream.tell() + size > end:
                raise ValueError("Record exceeds group")
            if sig not in INTEREST:
                stream.seek(size, 1)
                continue
            if size > MAX_RECORD:
                raise ValueError("Record too large")
            body = stream.read(size)
            if len(body) != size:
                raise ValueError("Truncated record")
            if flags & 0x00040000:
                if len(body) < 4:
                    raise ValueError("Invalid compressed record")
                expected = struct.unpack_from("<I", body)[0]
                if expected > MAX_RECORD:
                    raise ValueError("Expanded record too large")
                decoder = zlib.decompressobj()
                body = decoder.decompress(body[4:], MAX_RECORD + 1)
                if len(body) != expected or not decoder.eof:
                    raise ValueError("Invalid compressed record size")
            fields, editor, name = [], "", ""
            has_base_name = False
            for tag, value in subrecords(body):
                fields.append({"tag": tag, "hex": value.hex()})
                if tag == "EDID":
                    editor = value.rstrip(b"\0").decode("utf-8", "replace")
                if tag == "FULL" and not has_base_name:
                    # Later FULL subrecords may be embedded object-template names.
                    # An unresolved first FULL must never be replaced by those names.
                    has_base_name = True
                    if len(value) == 4:
                        name = strings.get(struct.unpack("<I", value)[0], "")
                    else:
                        name = value.rstrip(b"\0").decode("utf-8", "replace")
            yield {"form_id": form_id, "signature": sig.decode(), "editor_id": editor,
                   "name": name or editor, "flags": flags, "form_version": struct.unpack_from("<H", header, 20)[0], "fields": fields}
    yield from walk()

def read_strings(path):
    with open(path, "rb") as f:
        data = f.read()
    return parse_strings(data)

def parse_strings(data):
    if len(data) < 8:
        raise ValueError("Invalid STRINGS file")
    count, size = struct.unpack_from("<II", data)
    start = 8 + count * 8
    if start + size > len(data):
        raise ValueError("Invalid STRINGS directory")
    out = {}
    for i in range(count):
        key, offset = struct.unpack_from("<II", data, 8 + i*8)
        if offset >= size:
            raise ValueError("Invalid STRINGS offset")
        out[key] = data[start+offset:start+size].split(b"\0", 1)[0].decode("utf-8", "replace")
    return out
