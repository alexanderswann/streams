"""Tennessee's trout streams by its water use rule (Rule 0400-40-04, one table for each river basin: a stream, which miles of it, and
an X under each use; TS trout stream, NRTS naturally reproducing trout stream; inventory row TN-b4c40705). For the card's state water
class (troutdata._class_waters), as South Carolina's trout classes are: no score reads it.

The rule gives no map. A stream is put on NHD's creek of its name in the basin's hydrologic units; its miles are counted from the creek's
mouth, as the rule counts them. Left out, and said in the log: a stream with no name, a name the map hasn't got there, a name that is two
creeks where nothing says which, and a stretch told by a place instead of miles.
"""
import html, math, re
import shapely
from shapely.ops import substring

PAGE = "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-0400-40-04-.{}"       # (Justia's copy refuses programs)
# the rule's basins in eastern Tennessee and USGS's hydrologic units of them. The Tennessee River from the Hiwassee up is in the
# upper basin by the rule, in Chickamauga's unit by USGS
BASINS = {"07": ("0602", "0603", "0315"), "08": ("06010201", "06010202", "06010203", "06010204", "06020001"),
          "09": ("06010205", "06010206", "06010207", "06010208"), "10": ("06010105", "06010106", "06010107", "06010108"),
          "11": ("06010101", "06010102", "06010103", "06010104")}
HEAD = ["STREAM", "DESCRIPTION", "DOM", "IWS", "FAL", "REC", "LWW", "IRR", "NAV", "TS", "NRTS"]
LABEL = {"NRTS": "Naturally reproducing trout stream (Tennessee water use class)", "TS": "Trout stream (Tennessee water use class)"}
MILE = 1609.344
SHORT = 0.9          # a creek whose lines don't join into one (a lake, an island) has its miles counted only where this much of it does


def rows(page):
    """[(stream, description, "NRTS" or "TS")] of a page of the rule; ValueError where the table is not the one we know."""
    t, out = re.search(r"(?s)<table.*?</table>", page), []
    cells = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"(?s)<t[dh].*?</t[dh]>", r)]
             for r in re.findall(r"(?s)<tr.*?</tr>", t.group(0) if t else "")]
    if not cells or cells[0] != HEAD:
        raise ValueError(f"the rule's table has other columns: {cells[0] if cells else 'no table'}")
    for c in cells[1:]:
        if len(c) == len(HEAD) and (c[9] or c[10]):
            out.append((c[0], c[1], "NRTS" if c[10] else "TS"))
    return out


def miles(said):
    """(from, to) in miles above the mouth, to None at the head, of "Mile 4.5 to 7.9", "Mile 0.0 to Origin" or "Upper 7 miles" (from -7);
    None where the words give a place. Up to the state line is up to the head here: a stretch is cut at Tennessee's line anyway."""
    said = re.sub(r"(?i)\bong[il]n\b", "Origin", re.sub(r"(?i)\bmile (\d+) (\d)\b", r"Mile \1.\2", said))      # (the page's scan: "Mile 0 0 to Ongin")
    if re.fullmatch(r"(?i)\s*tennessee portion\s*", said):
        return 0.0, None
    m = re.search(r"(?i)\bmile (\d+(?:\.\d+)?)[^;]*? to (?:mile )?(?:(\d+(?:\.\d+)?)|origin\b|[^;(]*\bline\b|[^;(]*\(mile (\d+(?:\.\d+)?)\))",
                  said.split(";")[-1])
    if m:
        return float(m[1]), float(m[2] or m[3]) if m[2] or m[3] else None
    u = re.fullmatch(r"(?i)\s*upper (\d+(?:\.\d+)?) miles?\s*", said)
    return (-float(u[1]), None) if u else None


def into(said):
    """The creek a stream flows into, where the rule says it to tell two of a name apart ("At Clinch River (Mile 75.0); ...")."""
    m = re.match(r"(?i)\s*(?:at\s+)?([A-Z][^;(]*?)\s*(?:\(mile [\d.]+\)|mile [\d.]+)\s*;", said)
    return m[1] if m else ""


def full(name):
    """A stream's name without its other name in brackets."""
    return re.sub(r"\s*\(.*?\)", "", name).strip()


def spine(creek):
    """A creek as one line, drawn downstream: its longest piece and those that meet it end to end (NHD's lines of one creek can lie in
    two that touch: the West Prong of the Little Pigeon's 20 and 9 miles)."""
    if creek.geom_type == "LineString":
        return creek
    left = sorted(creek.geoms, key=lambda g: -g.length)
    c = list(left.pop(0).coords)
    on = True
    while on:
        on = False
        for g in left:
            q = list(g.coords)
            if math.dist(q[-1][:2], c[0][:2]) < 1:
                c = q + c
            elif math.dist(q[0][:2], c[-1][:2]) < 1:
                c = c + q
            else:
                continue
            left.remove(g)
            on = True
            break
    return shapely.LineString([p[:2] for p in c])


def piece(creek, at, whole):
    """The miles `at` of a creek, None where they can't be counted. whole: the creek's mouth is on the map."""
    a, b = at
    if a == 0 and b is None:
        return creek
    line = spine(creek)
    if line.length < SHORT * creek.length:
        return None
    if a < 0:                               # (the upper miles: counted from the head)
        return substring(line, 0, -a * MILE)
    if not whole or a * MILE >= line.length:
        return None
    return substring(line, max(0.0, line.length - (line.length if b is None else b * MILE)), line.length - a * MILE)
