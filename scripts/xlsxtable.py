"""An .xlsx workbook's sheets as tables, from the zip alone: the build machines' venv has no openpyxl, so pandas'
read_excel stops there with an ImportError (2026-12-25: the Great Smoky Mountains 2023 insect samples and the survey
files kept as .xlsx were left out of every build with one NOTE).

    table(path or bytes, sheet=None, skiprows=(), text=False)   one sheet (a name, a position; None = the first)
    tables(path or bytes, text=False)                           {sheet name: table}

The first row gives the column names. A cell reads as pandas' reader gives it: a number (whole ones as int), a date where
the cell is formatted as one, else text; an empty cell is missing. text=True: every cell as text (dtype=str)."""
import io, re, zipfile
import xml.etree.ElementTree as ET
import pandas as pd

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_DATE_FMT = set(range(14, 23)) | {45, 46, 47}          # Excel's built-in date and time formats


def _date_styles(z):
    """The cell styles (positions in cellXfs) that show a date."""
    if "xl/styles.xml" not in z.namelist():
        return set()
    r = ET.fromstring(z.read("xl/styles.xml"))
    own = {int(f.get("numFmtId")) for f in r.iter(_M + "numFmt")
           if re.search(r"[ymdhs]", re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or "").lower())}
    xf = r.find(_M + "cellXfs")
    return {i for i, x in enumerate(xf if xf is not None else []) if int(x.get("numFmtId") or 0) in _DATE_FMT | own}


def _cell(c, ss, dates, text, epoch):
    kind, v = c.get("t"), c.find(_M + "v")
    if kind == "inlineStr":
        return "".join(x.text or "" for x in c.iter(_M + "t")) or None
    if v is None or v.text is None or kind == "e":
        return None
    if kind == "s":
        return ss[int(v.text)] or None
    if kind == "str":
        return v.text
    if kind == "b":
        return str(v.text == "1") if text else v.text == "1"
    x = float(v.text)
    if int(c.get("s") or 0) in dates:
        t = (epoch + pd.to_timedelta(round(x * 86400), unit="s"))
        return str(t) if text else t
    x = int(x) if x == int(x) else x
    return str(x) if text else x


def _rows(z, member, ss, dates, text, epoch):
    out, at = [], 0
    for row in ET.fromstring(z.read(member)).iter(_M + "row"):
        n = int(row.get("r") or at + 1)
        out += [[] for _ in range(n - at - 1)]          # rows with nothing in them are not in the file
        cells, col = {}, 0
        for c in row.findall(_M + "c"):
            if c.get("r"):
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    col = col * 26 + ord(ch) - 64
            else:
                col += 1
            cells[col - 1] = _cell(c, ss, dates, text, epoch)
        out.append([cells.get(i) for i in range(max(cells) + 1)] if cells else [])
        at = n
    return out


def _table(rows, skiprows):
    rows = [r for i, r in enumerate(rows) if i not in set(skiprows)]
    while rows and not any(v is not None for v in rows[-1]):
        rows.pop()
    if not rows:
        return pd.DataFrame()
    w = max(map(len, rows))
    names, seen = [], {}
    for i, n in enumerate(rows[0] + [None] * (w - len(rows[0]))):
        n = f"Unnamed: {i}" if n is None else n
        k = seen[n] = seen.get(n, -1) + 1
        names.append(f"{n}.{k}" if k else n)
    return pd.DataFrame([r + [None] * (w - len(r)) for r in rows[1:]], columns=names)


def _open(src):
    z = zipfile.ZipFile(io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else src)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():          # a phonetic guide (rPh) is not the cell's text
        ss = ["".join(t.text or "" for t in [*si.findall(_M + "t"), *(t for r in si.findall(_M + "r") for t in r.findall(_M + "t"))])
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(_M + "si")]
    target = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    book = ET.fromstring(z.read("xl/workbook.xml"))
    pr = book.find(_M + "workbookPr")
    epoch = pd.Timestamp("1904-01-01" if pr is not None and pr.get("date1904") in ("1", "true") else "1899-12-30")
    where = {}
    for s in book.find(_M + "sheets"):
        t = target[s.get(_R + "id")]
        where[s.get("name")] = t.lstrip("/") if t.startswith("/") else "xl/" + t
    return z, ss, _date_styles(z), epoch, where


def tables(src, text=False):
    z, ss, dates, epoch, where = _open(src)
    return {n: _table(_rows(z, m, ss, dates, text, epoch), ()) for n, m in where.items() if m in z.namelist()}


def table(src, sheet=None, skiprows=(), text=False):
    z, ss, dates, epoch, where = _open(src)
    if isinstance(sheet, str) and sheet not in where:
        raise ValueError(f"no sheet named {sheet!r} (it has {', '.join(where)})")
    name = sheet if isinstance(sheet, str) else list(where)[sheet or 0]
    return _table(_rows(z, where[name], ss, dates, text, epoch), skiprows)
