#!/usr/bin/env python3
"""A small reader of Microsoft Access files (.mdb of Jet 3 and Jet 4: Access 97 to 2003), plain Python, nothing to install.
The file is data only: nothing in it (its queries, forms and macros) is run.

  db = AccessDB(path); db.tables() -> {name: rows as dicts, read when asked for}; db.table(name) -> [dict, ...]

A table's rows are checked against the count the file gives (which can lag a row or two behind): a page the reader can't
follow is an error, never a quietly shorter table. From the command line: accessdb.py FILE [TABLE] prints the tables, or a table as CSV.
"""
import csv
import datetime as dt
import struct
import sys

_FIXED = {2: "<B", 3: "<h", 4: "<i", 5: "<q", 6: "<f", 7: "<d", 8: "<d"}      # byte, int, long, money, single, double, date


class AccessDB:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.b = f.read()
        if self.b[4:19] not in (b"Standard Jet DB", b"Standard ACE DB"):
            raise ValueError(f"{path} is no Access file")
        self.v4 = self.b[0x14] >= 1
        self.size = 4096 if self.v4 else 2048
        self.at = {r["Name"]: r["Id"] & 0xFFFFFF for r in self._rows(2, "MSysObjects")
                   if r.get("Type") == 1 and r.get("Name") and not r["Name"].startswith("MSys")}

    def tables(self):
        return sorted(self.at)

    def table(self, name):
        return self._rows(self.at[name], name)

    # ---- pages
    def _page(self, n):
        return self.b[n * self.size:(n + 1) * self.size]

    @staticmethod
    def _u16(b, o):
        return struct.unpack_from("<H", b, o)[0]

    @staticmethod
    def _u32(b, o):
        return struct.unpack_from("<I", b, o)[0]

    def _columns(self, page):
        """(rows in the table, whether it has variable columns, its columns) from its definition page."""
        p = self._page(page)
        buf, nxt = bytearray(p), self._u32(p, 4)
        while nxt:
            q = self._page(nxt)
            buf += q[8:]
            nxt = self._u32(q, 4)
        b = bytes(buf)
        if self.v4:
            rows, nvar, ncol, nreal, o, step = (self._u32(b, 16), self._u16(b, 43), self._u16(b, 45), self._u32(b, 51), 63, 25)
        else:
            rows, nvar, ncol, nreal, o, step = (self._u32(b, 12), self._u16(b, 23), self._u16(b, 25), self._u32(b, 31), 43, 18)
        o += nreal * (12 if self.v4 else 8)
        cols = []
        for i in range(ncol):
            c = b[o + i * step:o + (i + 1) * step]
            num, var, flags, fix, size = ((self._u16(c, 5), self._u16(c, 7), c[15], self._u16(c, 21), self._u16(c, 23)) if self.v4
                                          else (self._u16(c, 1), self._u16(c, 3), c[13], self._u16(c, 14), self._u16(c, 16)))
            cols.append(dict(type=c[0], num=num, var=var, fixed=bool(flags & 1), at=fix, len=size))
        o += ncol * step
        for c in cols:
            n = self._u16(b, o) if self.v4 else b[o]
            o += 2 if self.v4 else 1
            c["name"] = b[o:o + n].decode("utf-16le" if self.v4 else "cp1252")
            o += n
        return rows, nvar, cols

    def _raw(self, page, i):
        """Row i of a data page: (its flags and offset, its bytes)."""
        p, t = self._page(page), 14 if self.v4 else 10
        off = self._u16(p, t + 2 * i)
        end = self.size if i == 0 else self._u16(p, t + 2 * i - 2) & 0x1FFF
        return off, p[off & 0x1FFF:end]

    # ---- values
    def _text(self, b):
        if not self.v4:
            return b.decode("cp1252", "replace")
        if b[:2] != b"\xff\xfe":
            return b.decode("utf-16le", "replace")
        out, small, i = "", True, 2         # "compressed unicode": one byte a letter, a zero byte switches to two and back
        while i < len(b):
            if b[i] == 0 and (small or (i + 1 < len(b) and b[i + 1] != 0)):
                small, i = not small, i + 1
            elif small:
                out, i = out + chr(b[i]), i + 1
            else:
                out, i = out + b[i:i + 2].decode("utf-16le", "replace"), i + 2
        return out

    def _memo(self, b):
        n = self._u32(b, 0)
        size = n & 0x3FFFFFFF
        if n & 0x80000000:
            return self._text(b[12:12 + size])
        row, page = b[4], int.from_bytes(b[5:8], "little")
        if n & 0x40000000:
            return self._text(self._raw(page, row)[1][:size])
        out = b""
        while page:
            d = self._raw(page, row)[1]
            row, page = d[0], int.from_bytes(d[1:4], "little")
            out += d[4:]
        return self._text(out[:size])

    def _value(self, kind, b):
        if kind in _FIXED:
            v = struct.unpack(_FIXED[kind], b[:struct.calcsize(_FIXED[kind])])[0]
            return v / 1e4 if kind == 5 else dt.datetime(1899, 12, 30) + dt.timedelta(days=v) if kind == 8 else v
        if kind == 10:
            return self._text(b)
        return self._memo(b) if kind == 12 else b.hex()

    def _record(self, row, nvar, cols):
        ncol = self._u16(row, 0) if self.v4 else row[0]
        nmask = (ncol + 7) // 8
        mask, end, var = row[-nmask:], len(row) - nmask, []
        if nvar and self.v4:
            var = [self._u16(row, end - 4 - 2 * i) for i in range(self._u16(row, end - 2) + 1)]
        elif nvar:
            jumps = (len(row) - 1) // 256
            js, add = [row[end - 2 - k] for k in range(jumps)], 0
            for i in range(row[end - 1] + 1):
                while add < len(js) and i >= js[add]:
                    add += 1
                var.append(row[end - 2 - jumps - i] + 256 * add)
        out = {}
        for c in cols:
            full = c["num"] < ncol and bool(mask[c["num"] // 8] >> (c["num"] % 8) & 1)
            if c["type"] == 1:                       # yes / no: the mask is the value
                out[c["name"]] = full
            elif not full or not c["fixed"] and c["var"] + 1 >= len(var):
                out[c["name"]] = None
            elif c["fixed"]:
                o = (2 if self.v4 else 1) + c["at"]
                out[c["name"]] = self._value(c["type"], row[o:o + max(c["len"], 8)])
            else:
                out[c["name"]] = self._value(c["type"], row[var[c["var"]]:var[c["var"] + 1]])
        return out

    def _rows(self, page, name):
        want, nvar, cols = self._columns(page)
        out = []
        for n in range(1, len(self.b) // self.size):
            p = self._page(n)
            if p[0] != 1 or self._u32(p, 4) != page:
                continue
            for i in range(self._u16(p, 12 if self.v4 else 8)):
                off, row = self._raw(n, i)
                if off & 0x8000:                     # deleted
                    continue
                if off & 0x4000:                     # moved: the row's place on another page
                    row = self._raw(int.from_bytes(row[1:4], "little"), row[0])[1]
                out.append(self._record(row, nvar, cols))
        if len(out) < want:
            raise ValueError(f"table {name}: {len(out)} rows read, the file says {want}")
        return out


if __name__ == "__main__":
    db = AccessDB(sys.argv[1])
    if len(sys.argv) > 2:
        got = db.table(sys.argv[2])
        w = csv.DictWriter(sys.stdout, list(got[0]) if got else [])
        w.writeheader()
        w.writerows(got)
    else:
        for t in db.tables():
            r = db.table(t)
            print(f"{t}: {len(r)} rows, {', '.join(r[0]) if r else ''}")
