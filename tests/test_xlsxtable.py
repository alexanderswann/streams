"""scripts/xlsxtable.py reads an .xlsx without openpyxl as pandas' reader gives it (2026-12-25).
Run: .venv/bin/python tests/test_xlsxtable.py"""
import io, os, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd
import xlsxtable

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
def book(sheets, shared=(), pr=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {NS} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">{pr}<sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1)) + "</sheets></workbook>")
        # the files are not in the sheets' order: only the relationships say which is which
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Target="worksheets/s{99 - i}.xml"/>' for i in range(1, len(sheets) + 1)) + "</Relationships>")
        z.writestr("xl/sharedStrings.xml", f"<sst {NS}>" + "".join(f"<si>{s}</si>" for s in shared) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {NS}><numFmts><numFmt numFmtId="170" formatCode="yyyy\\-mm"/><numFmt numFmtId="171" formatCode="0.0&quot; days&quot;"/></numFmts>'
                   '<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="170"/><xf numFmtId="171"/></cellXfs></styleSheet>')
        for i, rows in enumerate(sheets.values(), 1):
            z.writestr(f"xl/worksheets/s{99 - i}.xml", f"<worksheet {NS}><sheetData>{rows}</sheetData></worksheet>")
    return b.getvalue()

shared = ["<t>Site</t>", "<t>Date</t>", "<t>Count</t>", "<r><t>Ab</t></r><r><t>rams</t></r><rPh><t>x</t></rPh>"]
one = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c><c r="E1" t="s"><v>2</v></c></row>'
       '<row r="2"><c r="A2" t="s"><v>3</v></c><c r="B2" s="1"><v>45115</v></c><c r="C2"><v>12</v></c><c r="E2" s="3"><v>1.5</v></c></row>'
       '<row r="4"><c r="A4" t="inlineStr"><is><t>B 7</t></is></c><c r="B4" s="2"><v>45115.5</v></c><c r="C4" t="b"><v>1</v></c></row>'
       '<row r="5"><c r="A5" s="1"/></row>')
b = book({"First": '<row r="1"><c r="A1"><v>7</v></c></row>', "Data": one}, shared)
bad = []
def chk(name, got, want):
    if got != want:
        bad.append(name); print(f"FAIL  {name}: {got!r}, not {want!r}")

t = xlsxtable.table(b, "Data")
chk("the header row names the columns, blank and repeated names as pandas gives them", list(t), ["Site", "Date", "Count", "Unnamed: 3", "Count.1"])
chk("a row left out of the file is an empty row, empty rows at the end are dropped", len(t), 3)
chk("rich text without its phonetic guide; inline text", [t.Site[0], t.Site[2]], ["Abrams", "B 7"])
chk("dates by the cell's format, built in or the workbook's own", [t.Date[0], t.Date[2]], [pd.Timestamp("2023-07-08"), pd.Timestamp("2023-07-08 12:00")])
chk("numbers whole and not (a format whose quoted text says days is no date)", [t.Count[0], t["Count.1"][0]], [12, 1.5])
chk("true and false", t.Count[2], True)
chk("an empty cell is missing", bool(pd.isna(t.Site[1])), True)
x = xlsxtable.tables(b, text=True)
chk("every sheet by name", list(x), ["First", "Data"])
chk("as text", [x["Data"].Count[0], x["Data"].Site[0]], ["12", "Abrams"])
chk("rows left out after the header", len(xlsxtable.table(b, "Data", skiprows=[1, 2])), 1)
chk("no name: the first sheet", list(xlsxtable.table(b)), [7])
chk("the 1904 calendar", xlsxtable.table(book({"D": one}, shared, '<workbookPr date1904="1"/>'), 0).Date[0], pd.Timestamp("2027-07-09"))
try:
    xlsxtable.table(b, "Nope"); chk("a sheet that isn't there", "read", "ValueError")
except ValueError as e:
    chk("a sheet that isn't there is named", "Nope" in str(e) and "Data" in str(e), True)
for f in os.listdir(os.path.join(os.path.dirname(xlsxtable.__file__))):
    if f.endswith(".py") and f != "xlsxtable.py" and "pd.read_excel(" in open(os.path.join(os.path.dirname(xlsxtable.__file__), f)).read():
        chk(f"no step calls pandas' read_excel (needs openpyxl): {f}", True, False)
print("test_xlsxtable:", "FAIL" if bad else "ok"); sys.exit(bool(bad))
