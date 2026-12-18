"""Read individual files from supported version-1 general BA2 archives."""
import struct
import zlib

LIMIT = 128 * 1024 * 1024

def iter_entries(path):
    with open(path, "rb") as f:
        header = f.read(24)
        if len(header) != 24:
            raise ValueError("Truncated BA2 header")
        magic, version, kind, count, names_offset = struct.unpack("<4sI4sIQ", header)
        if magic != b"BTDX" or version != 1 or kind != b"GNRL":
            raise ValueError("Only version 1 GNRL BA2 archives are supported")
        if count > 2_000_000:
            raise ValueError("Invalid BA2 entry count")
        entries = []
        for _ in range(count):
            data = f.read(36)
            if len(data) != 36: raise ValueError("Truncated BA2 records")
            _, _, _, _, offset, packed, size, _ = struct.unpack("<I4sIIQIII", data)
            entries.append((offset, packed, size))
        f.seek(names_offset)
        for entry in entries:
            size_bytes = f.read(2)
            if len(size_bytes) != 2: raise ValueError("Truncated BA2 name table")
            length = struct.unpack("<H", size_bytes)[0]
            raw = f.read(length)
            if len(raw) != length: raise ValueError("Truncated BA2 name")
            name = raw.decode("utf-8", "replace").replace("\\", "/")
            if not name.casefold().startswith("misc/curvetables/json/") or not name.casefold().endswith(".json"):
                continue
            position = f.tell()
            offset, packed, size = entry
            if max(packed, size) > LIMIT: raise ValueError("BA2 entry too large")
            f.seek(offset)
            payload = f.read(packed or size)
            if len(payload) != (packed or size): raise ValueError("Truncated BA2 entry")
            if packed:
                decoder = zlib.decompressobj()
                payload = decoder.decompress(payload, LIMIT + 1)
                if not decoder.eof or len(payload) != size:
                    raise ValueError("Unsupported or invalid BA2 compression")
            yield name, payload
            f.seek(position)

def read_entry(path, name):
    # Localization entries are not limited to the curve-table directory.
    with open(path, "rb") as f:
        header = f.read(24)
        if len(header) != 24:
            raise ValueError("Truncated BA2 header")
        magic, version, kind, count, names_offset = struct.unpack("<4sI4sIQ", header)
        if magic != b"BTDX" or version != 1 or kind != b"GNRL" or count > 2_000_000:
            raise ValueError("Only version 1 GNRL BA2 archives are supported")
        entries = []
        for _ in range(count):
            row = f.read(36)
            if len(row) != 36: raise ValueError("Truncated BA2 records")
            _, _, _, _, offset, packed, size, _ = struct.unpack("<I4sIIQIII", row)
            entries.append((offset, packed, size))
        f.seek(names_offset)
        for offset, packed, size in entries:
            b = f.read(2)
            if len(b) != 2: raise ValueError("Truncated BA2 name table")
            n = struct.unpack("<H", b)[0]
            raw = f.read(n)
            if len(raw) != n: raise ValueError("Truncated BA2 name")
            if raw.decode("utf-8", "replace").replace("\\", "/").casefold() != name.replace("\\", "/").casefold():
                continue
            if max(packed, size) > LIMIT: raise ValueError("BA2 entry too large")
            f.seek(offset)
            payload = f.read(packed or size)
            if len(payload) != (packed or size): raise ValueError("Truncated BA2 entry")
            if packed:
                decoder = zlib.decompressobj()
                payload = decoder.decompress(payload, LIMIT + 1)
                if not decoder.eof or len(payload) != size: raise ValueError("Unsupported or invalid BA2 compression")
            return payload
    raise ValueError("BA2 entry not found: " + name)
