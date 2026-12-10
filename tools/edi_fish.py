#!/usr/bin/env python3
"""Convert 8 downloaded EDI fish study packages into one table of fish samples.

Reads only local files (the unpacked packages beside their zips) and writes, in
this script's folder:
  edi_fish_samples.csv  one row per sample (site/reach or lake x year)
  edi_fish_limits.csv   "end of fish" upstream limits (H.J. Andrews AS011)
  edi_fish_report.md    per-package notes and sanity checks

Run:  <venv>/bin/python -I edi_fish.py [--src DIR] [--out DIR]

The package files are treated as data only: nothing in them is executed
(edi.577.2 ships an R script; it is not read or run).
"""
import argparse
import csv
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import pandas as pd
from pyproj import Transformer

SRC = Path('/Volumes/Extreme/Claude/Fishing/downloads/edi')
OUT = Path(__file__).resolve().parent

SAMPLE_COLS = ['package', 'site', 'water', 'lat', 'lon', 'year', 'species', 'full',
               'lake', 'credit', 'licence']
LIMIT_COLS = ['package', 'site', 'water', 'lat', 'lon', 'year', 'what', 'credit', 'licence']

# ---------------------------------------------------------------- names
# Common names (AFS) used only when the package's EML gives no common name
# for a scientific name.  Keys are corrected scientific names, lower case.
SCI_COMMON = {
    'ambloplites rupestris': 'rock bass',
    'campostoma anomalum': 'central stoneroller',
    'clinostomus funduloides': 'rosyside dace',
    'cottus bairdii': 'mottled sculpin',
    'cottus beldingi': 'paiute sculpin',
    'etheostoma blennoides': 'greenside darter',
    'hypentelium nigricans': 'northern hog sucker',
    'luxilus coccogenis': 'warpaint shiner',
    'nocomis micropogon': 'river chub',
    'notropis leuciodus': 'tennessee shiner',
    'notropis lutipinnis': 'yellowfin shiner',
    'oncorhynchus clarkii clarkii': 'coastal cutthroat trout',
    'oncorhynchus mykiss': 'rainbow trout',
    'percina evides': 'gilt darter',
    'rhinichthys cataractae': 'longnose dace',
    'salmo trutta': 'brown trout',
    'salvelinus fontinalis': 'brook trout',
    'semotilus atromaculatus': 'creek chub',
}
# Genus-only identifications.
GENUS_COMMON = {
    'etheostoma': 'unidentified darter',
    'notropis': 'unidentified shiner',
    'oncorhynchus': 'unidentified trout',
    'cottus': 'unidentified sculpin',
}
# Misspellings found in the Coweeta EMLs (3006, 3047) -> accepted names.
SCI_FIX = {
    'clinstomus': 'clinostomus', 'nigracans': 'nigricans', 'coccoogenis': 'coccogenis',
    'leuciodes': 'leuciodus', 'semoltis': 'semotilus', 'evades': 'evides',
    'bairdi': 'bairdii', 'oncorhyncus': 'oncorhynchus',
}
# One spelling per fish across packages.
COMMON_ALIAS = {
    'northern hogsucker': 'northern hog sucker',
    'redbreast': 'redbreast sunfish',
    'bluegill sunfish': 'bluegill',
    'fatlip minnow': 'fatlips minnow',
    'unknown cyprinid': 'unidentified minnow',
}
NON_FISH_GENERA = {'ascaphus', 'dicamptodon', 'plethodon', 'rana', 'rhyacotriton',
                   'cambarus', 'thamnophis', 'pseudacris', 'anaxyrus', 'bufo', 'taricha'}
NON_FISH_WORDS = re.compile(r'crayfish|salamander|frog|toad|newt|snake|shrimp', re.I)


def fix_sci(s):
    s = re.sub(r'\s+', ' ', str(s)).strip().lower().rstrip('.')
    s = re.sub(r'\s+(sp|spp)\.?$', '', s)
    return ' '.join(SCI_FIX.get(w, w) for w in s.split())


class Namer:
    """Turns a package's species code/name into one lower-case common name."""

    def __init__(self, eml_common):
        self.eml_common = {fix_sci(k): v.lower() for k, v in eml_common.items()}
        self.used_builtin = set()
        self.kept_sci = set()

    def from_sci(self, sci, common=None):
        """Return (name, is_fish) or (None, False) when it is not a fish."""
        sci_f = fix_sci(sci) if sci else ''
        genus = sci_f.split()[0] if sci_f else ''
        text = f'{sci or ""} {common or ""}'
        if genus in NON_FISH_GENERA or NON_FISH_WORDS.search(text):
            return None, False
        if common:
            c = re.sub(r'\s+', ' ', common).strip().lower()
            return COMMON_ALIAS.get(c, c), True
        if sci_f in self.eml_common:
            return COMMON_ALIAS.get(self.eml_common[sci_f], self.eml_common[sci_f]), True
        if sci_f in SCI_COMMON:
            self.used_builtin.add(f'{sci} -> {SCI_COMMON[sci_f]}')
            return SCI_COMMON[sci_f], True
        if len(sci_f.split()) == 1 and sci_f in GENUS_COMMON:
            self.used_builtin.add(f'{sci} -> {GENUS_COMMON[sci_f]}')
            return GENUS_COMMON[sci_f], True
        self.kept_sci.add(sci_f)
        return sci_f, True


def clean_species(names):
    """Sorted unique names; 'unidentified X' dropped when an X is identified."""
    names = {n for n in names if n}
    out = set()
    for n in names:
        if n.startswith('unidentified '):
            grp = n.split(' ', 1)[1]
            if grp == 'minnow':
                pat = re.compile(r'dace|shiner|chub|stoneroller|minnow')
            elif grp == 'fish':
                pat = re.compile(r'.')
            else:
                pat = re.compile(re.escape(grp))
            if any(pat.search(m) for m in names if not m.startswith('unidentified ')):
                continue
        out.add(n)
    return ', '.join(sorted(out))


# ---------------------------------------------------------------- EML
def tag(e):
    return e.tag.split('}')[-1]


def txt(e):
    return re.sub(r'\s+', ' ', ''.join(e.itertext())).strip() if e is not None else ''


def kids(e, name):
    return [c for c in e if tag(c) == name]


def kid(e, name):
    k = kids(e, name)
    return k[0] if k else None


class Eml:
    def __init__(self, path):
        self.path = path
        self.root = ET.parse(path).getroot()
        self.ds = kid(self.root, 'dataset')
        self.package = self.root.get('packageId')

    def attr_codes(self, attr_name, table_object=None):
        """codeDefinitions of an attribute (first table that has it, or the named one)."""
        for dt in self.root.iter():
            if tag(dt) != 'dataTable':
                continue
            if table_object:
                obj = next((txt(o) for o in dt.iter() if tag(o) == 'objectName'), '')
                if obj != table_object:
                    continue
            for a in dt.iter():
                if tag(a) == 'attribute' and txt(kid(a, 'attributeName')).strip() == attr_name:
                    out = {}
                    for c in a.iter():
                        if tag(c) == 'codeDefinition':
                            out[txt(kid(c, 'code')).strip()] = txt(kid(c, 'definition'))
                    return out
        return {}

    def attr_def(self, attr_name):
        for a in self.root.iter():
            if tag(a) == 'attribute' and txt(kid(a, 'attributeName')).strip() == attr_name:
                return txt(kid(a, 'attributeDefinition'))
        return ''

    def attr_defs(self, table_object):
        for dt in self.root.iter():
            if tag(dt) != 'dataTable':
                continue
            obj = next((txt(o) for o in dt.iter() if tag(o) == 'objectName'), '')
            if obj == table_object:
                return {txt(kid(a, 'attributeName')): txt(kid(a, 'attributeDefinition'))
                        for a in dt.iter() if tag(a) == 'attribute'}
        return {}

    def boxes(self):
        """(description, west, east, north, south) for every element holding boundingCoordinates."""
        out = []
        for e in self.root.iter():
            b = kid(e, 'boundingCoordinates')
            if b is None:
                continue
            v = {t: float(txt(kid(b, t + 'BoundingCoordinate'))) for t in ('west', 'east', 'north', 'south')}
            out.append((txt(kid(e, 'geographicDescription')), v['west'], v['east'], v['north'], v['south']))
        return out

    def taxa_common(self):
        out = {}
        for tc in self.root.iter():
            if tag(tc) != 'taxonomicClassification':
                continue
            rank = txt(kid(tc, 'taxonRankName')).lower()
            if rank in ('species', 'subspecies'):
                cn = kids(tc, 'commonName')
                if cn:
                    out[txt(kid(tc, 'taxonRankValue'))] = txt(cn[0])
        return out

    def methods(self):
        return txt(kid(self.ds, 'methods'))

    def doi(self):
        for a in kids(self.ds, 'alternateIdentifier'):
            m = re.search(r'10\.\d{4,}/\S+', txt(a))
            if m:
                return m.group(0)
        return None

    def credit(self):
        names = []
        for c in kids(self.ds, 'creator'):
            ind = kid(c, 'individualName')
            if ind is not None:
                given = [txt(g) for g in kids(ind, 'givenName')]
                sur = txt(kid(ind, 'surName'))
                ini = ''.join(w[0] + '.' for g in given for w in re.split(r'[\s.]+', g) if w)
                names.append((sur, ini))
            else:
                org = txt(kid(c, 'organizationName'))
                if org:
                    names.append((org, None))
        parts = []
        for i, (sur, ini) in enumerate(names):
            if ini is None:
                parts.append(sur)
            elif i == 0:
                parts.append(f'{sur}, {ini}')
            else:
                parts.append(f'{ini} {sur}')
        who = parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + (', and ' if len(parts) > 2 else ' and ') + parts[-1]
        year = txt(kid(self.ds, 'pubDate'))[:4]
        title = txt(kid(self.ds, 'title')).rstrip('.')
        ver = self.package.rsplit('.', 1)[-1]
        where = f'https://doi.org/{self.doi()}' if self.doi() else f'Package ID {self.package}'
        return f'{who}. {year}. {title} ver {ver}. Environmental Data Initiative. {where}'

    def rights(self):
        return txt(kid(self.ds, 'intellectualRights'))

    def licence(self):
        lic = kid(self.ds, 'licensed')
        ident = txt(kid(lic, 'identifier')) if lic is not None else ''
        text = (ident + ' ' + self.rights()).lower()
        if 'cc0' in text or 'publicdomain/zero' in text:
            return 'CC0'
        m = re.search(r'cc-by-(\d\.\d)|licenses/by/(\d\.\d)', text)
        if m:
            return f'CC BY {m.group(1) or m.group(2)}'
        r = self.rights().strip()
        return r if len(r) <= 120 else r[:117] + '...'


# ---------------------------------------------------------------- helpers
def title_case(s):
    small = {'of', 'the', 'and', 'at', 'on', 'in'}
    words = re.sub(r'\s+', ' ', str(s)).strip().split(' ')
    return ' '.join(w if (i and w.lower() in small) else (w[:1].upper() + w[1:]) for i, w in enumerate(words) if w)


def creek_name(definition):
    """First 'Xxx Creek' (optionally '... east/west tributary') in a code definition."""
    m = re.search(r"((?:[A-Z][\w']*\s)*?[A-Z][\w']*\s(?:Creek|Branch|Fork|River)"
                  r"(?:\s(?:east|west)\stributary)?)", definition)
    if not m:
        return ''
    return title_case(re.sub(r'^(?:Upper|Lower|Middle)\s+', '', m.group(1)))


def utm_zone(lon):
    return int(math.floor((lon + 180) / 6)) + 1


def read_table(path, sep):
    for enc in ('utf-8', 'latin-1'):
        try:
            return pd.read_csv(path, sep=sep, encoding=enc, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise RuntimeError(path)


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def kml_points(path):
    t = Path(path).read_text(encoding='utf-8', errors='replace')
    out = {}
    for pm in re.findall(r'<Placemark>(.*?)</Placemark>', t, re.S):
        n = re.search(r'<name>(.*?)</name>', pm)
        c = re.search(r'<Point>\s*<coordinates>\s*([-\d.]+),([-\d.]+)', pm, re.S)
        if n and c:
            out[n.group(1).strip()] = (float(c.group(2)), float(c.group(1)))
    return out


def midpoint(pts):
    pts = [p for p in pts if p and p[0] is not None]
    if not pts:
        return None, None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


class Samples:
    """Collects samples keyed by (site, year)."""

    def __init__(self):
        self.d = {}

    def add(self, site, year, water='', lat=None, lon=None, full=True, species=()):
        k = (str(site), int(year))
        s = self.d.setdefault(k, {'water': water, 'lat': lat, 'lon': lon, 'full': full, 'species': set()})
        s['species'].update(species)
        if full is False:
            s['full'] = False
        return s


# ---------------------------------------------------------------- packages
def pkg_cwt_3100(eml, d, namer, notes):
    site = read_table(d / '3100_Site-Data_1_0.TXT', '\t')
    fish = read_table(d / '3100_Fish_Data_1_0.TXT', '\t')
    sect = read_table(d / '3100_Section_Data_1_0.TXT', '\t')
    box = eml.boxes()[0]
    zone = utm_zone((box[1] + box[2]) / 2)
    tr = Transformer.from_crs(f'EPSG:{26900 + zone}', 'EPSG:4326', always_xy=True)
    sites = {}
    for _, r in site.iterrows():
        pts = []
        for p in ('Downstream', 'Upstream'):
            e, n = num(r[f'{p}_E_UTM']), num(r[f'{p}_N_UTM'])
            if e and n:
                lo, la = tr.transform(e, n)
                pts.append((la, lo))
        lat, lon = midpoint(pts)
        nm = r['Site_Name'].strip()
        w = re.sub(r'^(L|U)_', '', nm)
        w = re.sub(r'_?WTSD_\d+$', '', w)
        w = re.sub(r'\bCrk\b', 'Creek', w.replace('_', ' '))
        w = re.sub(r'\bTrib\b', 'Tributary', w)
        sites[r['Site'].strip()] = (title_case(w), lat, lon, nm)
    S = Samples()
    for _, r in sect.iterrows():
        sid = r['Site'].strip()
        w, la, lo, _ = sites[sid]
        S.add(sid, r['Year'], w, la, lo)
    skipped = defaultdict(int)
    for _, r in fish.iterrows():
        sid = r['Site'].strip()
        w, la, lo, _ = sites[sid]
        raw = r['Species'].strip()
        s = S.add(sid, r['Year'], w, la, lo)
        if not raw or raw.lower() == 'no fish':
            skipped[raw or '(blank)'] += 1
            continue
        name, isfish = namer.from_sci(None, common=raw.replace('_', ' '))
        if isfish:
            s['species'].add(name)
    notes['coords'] = (f'Site-Data UTM easting/northing (handheld GPS), midpoint of the downstream and upstream reach ends '
                       f'(one end where the other is NaN). The EML gives no zone or datum: zone {zone}N taken from the '
                       f'EML bounding box ({box[1]:.2f} to {box[2]:.2f} E), datum assumed NAD83 (EPSG:{26900 + zone}).')
    notes['full_why'] = ('true: EML methods say fishes "in each channel unit at each study reach were sampled" with backpack '
                         'electrofishers and seines, "identified to species and measured"; the data hold '
                         f'{fish["Species"].str.strip().replace("", pd.NA).dropna().nunique()} distinct species labels.')
    notes['left_out'] = (f'Rows with blank species ({skipped.get("(blank)", 0)}) or "No Fish" ({skipped.get("No Fish", 0)}) '
                         'add no species; site-years from Section_Data without fish rows are kept as "no fish" samples. '
                         'Sample seasons/sessions and channel units within a year are merged.')
    return S


COWEETA_KML_PAIRS = {
    # Placemarks are unnamed numbered points, two per site (reach ends).  The pairs
    # were assigned from the code definitions (positions along Ball Creek, which
    # flows NE to the Shope Fork confluence, cross-checked with 3100's L_Ball_Crk
    # UTM point at weir 9).
    'knb-lter-cwt.3006.1': {'CC2': ('326', '327'), 'LBC': ('328', '329'), 'UBC': ('330', '331')},
    'knb-lter-cwt.3047.13': {'CC': ('425', '426'), 'BCB': ('423', '424'), 'BCA': ('421', '422')},
}


def pkg_cwt_grossman(eml, d, namer, notes, data_file, kml_file, site_col, species_col, site_attr):
    df = read_table(d / data_file, '\t')
    codes = eml.attr_codes(species_col)
    site_defs = eml.attr_codes(site_attr, data_file) or eml.attr_codes(site_attr)
    pts = kml_points(d / kml_file)
    S = Samples()
    unknown = defaultdict(int)
    for _, r in df.iterrows():
        sid = r[site_col].strip()
        y = int(r['Year'])
        y = y + 1900 if y < 100 else y
        a, b = COWEETA_KML_PAIRS[eml.package][sid]
        lat, lon = midpoint([pts.get(a), pts.get(b)])
        s = S.add(sid, y, creek_name(site_defs.get(sid, '')), lat, lon)
        code = r[species_col].strip()
        if code not in codes:
            unknown[code or '(blank)'] += 1
            continue
        name, isfish = namer.from_sci(codes[code])
        if isfish:
            s['species'].add(name)
    notes['coords'] = ('KML placemarks (WGS84), two numbered points per site; midpoint of the pair. The KML names are '
                       'numbers only, so the site-to-pair match is inferred from the site definitions and positions '
                       '(listed in the script). No UTM in this package.')
    notes['left_out'] = ('Codes not defined in the EML, left out of species: ' +
                         (', '.join(f'{k} ({v} fish)' for k, v in sorted(unknown.items())) or 'none') +
                         '. Scientific names in the EML are misspelt in places (Clinstomus, nigracans, coccoogenis, '
                         'leuciodes, Semoltis, evades); corrected before naming.')
    return S


def pkg_cwt_3006(eml, d, namer, notes):
    S = pkg_cwt_grossman(eml, d, namer, notes, 'CWT_POP_3006_1_0.TXT', '3006.kml', 'Site', 'Species', 'Site')
    notes['full_why'] = ('true: EML methods: "Three passes were performed at each site", block nets at both ends, '
                         'backpack electrofisher; every fish captured is recorded by species.')
    return S


def pkg_cwt_3047(eml, d, namer, notes):
    S = pkg_cwt_grossman(eml, d, namer, notes, '3047_fish_data_1_0.TXT', '3047.kml', 'Creek_location',
                         'Fish_species', 'Creek_location')
    notes['full_why'] = ('true: EML methods: "A (three-pass survey with removal) was performed at each site. Fish were '
                         'identified, measured and weighed"; all species captured are in the data.')
    return S


def pkg_edi_704(eml, d, namer, notes):
    f = next(p for p in d.glob('Peeks_Creek*.csv') if not p.name.startswith('._'))
    df = read_table(f, ',')
    site_def = eml.attr_def('Site')
    creeks = {}
    for m in re.finditer(r'\b([A-Z]{2}) - ([A-Z][^(,]*?)(?: \(([-\d.]+), ([-\d.]+)\))?(?=,|$|\.)', site_def):
        creeks[m.group(1)] = (title_case(m.group(2).strip()), num(m.group(3)), num(m.group(4)))
    # Peeks Creek itself is the package's geographic coverage box.
    pc_box = next(b for b in eml.boxes() if 'Peeks' in b[0])
    w, _, _ = creeks.get('PC', ('Peeks Creek', None, None))
    creeks['PC'] = (w, (pc_box[3] + pc_box[4]) / 2, (pc_box[1] + pc_box[2]) / 2)
    defs = eml.attr_defs(f.name)
    cols = [c for c in df.columns if c not in ('Site', 'Comments') and not c.endswith('_raw')]
    S = Samples()
    left = set()
    raw_only = []
    for _, r in df.iterrows():
        code, yy = r['Site'][:2], int(r['Site'][2:])
        year = yy + (1900 if yy >= 50 else 2000)
        w, la, lo = creeks[code]
        s = S.add(code, year, w, la, lo)
        for c in cols:
            dens, raw = num(r[c]), num(r.get(c + '_raw'))
            if not ((dens or 0) > 0 or (raw or 0) > 0):
                continue
            if not (dens or 0) > 0:
                raw_only.append(f"{r['Site']} {c}")
            m = re.match(r'(.*?)\s*\((.*?)\)', defs[c])
            name, isfish = namer.from_sci(m.group(2), common=m.group(1))
            if isfish:
                s['species'].add(name)
            else:
                left.add(m.group(1))
    notes['coords'] = ('Decimal degrees: reference creeks from the "Site" attribute definition (lat, long given in the '
                       'text); Peeks Creek from the EML geographic coverage box (midpoint). No datum stated (taken as '
                       'WGS84). Site id = the 2-letter creek code; the year comes from the code\'s last two digits.')
    notes['full_why'] = ('true: EML methods: "single-pass electrofishing ... following an Index of Biotic Integrity (IBI) '
                         'protocol"; "All fish and crayfish captured were ... counted, identified to species". Single '
                         'pass, so rare species can be missed.')
    notes['left_out'] = (f'Crayfish columns ({", ".join(sorted(left))}). A species counts as present when its density '
                         'or raw count is above 0; present by raw count only (density 0 or NaN): ' + (', '.join(raw_only) or 'none') +
                         '. The EML box covers Peeks Creek only, so the reference creeks fall outside it in the check.')
    return S


def pkg_and_5484(eml, d, namer, notes, limits):
    raw = pd.read_csv(d / 'AS01101_v3.csv', dtype=str, keep_default_na=False)
    hist = pd.read_csv(d / 'AS01104_v3.csv', dtype=str, keep_default_na=False)
    site = pd.read_csv(d / 'AS01103_v3.csv', dtype=str, keep_default_na=False)
    codes = eml.attr_codes('SPECIES', 'AS01101_v3.csv')
    stream_defs = eml.attr_codes('STREAM', 'AS01101_v3.csv')
    site_defs = {k.replace(' ', ''): v for k, v in eml.attr_codes('SITE', 'AS01101_v3.csv').items()}
    code_defs = eml.attr_codes('SITE_CODE', 'AS01101_v3.csv')
    loc = {r['SITE_CODE']: (num(r['LATITUDE']), num(r['LONGITUDE'])) for _, r in site.iterrows()}

    def water(r):
        w = stream_defs.get(r['STREAM'], r['STREAM'] + ' Creek')
        return w + ' Tributary' if 'tributary' in code_defs.get(r['SITE_CODE'], '') else w

    S = Samples()
    nonfish = set()
    for tbl in (hist, raw):
        for _, r in tbl.iterrows():
            sid = r['SITE'].replace(' ', '')
            la, lo = loc.get(r['SITE_CODE'], (None, None))
            s = S.add(sid, r['YEAR'], water(r), la, lo)
            if tbl is raw:
                name, isfish = namer.from_sci(codes[r['SPECIES']])
                if isfish:
                    s['species'].add(name)
                else:
                    nonfish.add(f"{r['SPECIES']} ({codes[r['SPECIES']]})")
    notes['coords'] = ('AS01103 LATITUDE/LONGITUDE in decimal degrees: "latitude at most downstream point of reach, '
                       'interpreted from Garmin handheld data interpreted using GIS" (adjusted onto 2014 lidar flowlines). '
                       'No UTM.')
    notes['full_why'] = ('true: EML methods: block nets at both ends, then "electroshocking and capture of individuals" '
                         'by mark-recapture or depletion; all aquatic vertebrates (trout, sculpin, amphibians) recorded.')
    notes['left_out'] = ('Non-fish codes: ' + ', '.join(sorted(nonfish)) + '. Visits and mark/recapture days within a '
                         'year are merged. Sample rows come from the sampling history (AS01104) as well, so site-years '
                         'with amphibians only are kept as "no fish" samples.')

    # ---- end of fish
    eof = defaultdict(dict)
    for sid, dfn in site_defs.items():
        m = re.match(r'(\w+?)_HW_(BELOW|ABOVE)_EOF$', sid)
        if m:
            eof[m.group(1)][m.group(2)] = (sid, dfn)
    years = defaultdict(set)
    for tbl in (hist, raw):
        for _, r in tbl.iterrows():
            years[r['SITE'].replace(' ', '')].add(int(r['YEAR']))
    code_of = {r['SITE'].replace(' ', ''): r['SITE_CODE'] for _, r in site.iterrows()}
    stream_of = {r['SITE'].replace(' ', ''): r for _, r in site.iterrows()}
    eof_notes = []
    for stream, parts in sorted(eof.items()):
        below, above = parts.get('BELOW'), parts.get('ABOVE')
        if not below:
            continue
        pt_site = above[0] if above else below[0]
        la, lo = loc.get(code_of.get(pt_site), (None, None))
        yrs = sorted(years[below[0]] | (years[above[0]] if above else set()))
        what = 'upper limit of fish distribution ("end of fish", upstream-most cutthroat trout)'
        if 'barrier' in below[1] or (above and 'barrier' in above[1]):
            what += ' at a hard barrier'
        r = stream_of[below[0]]
        limits.append({'package': eml.package, 'site': below[0], 'water': water(r), 'lat': la, 'lon': lo,
                       'year': yrs[-1], 'what': what})
        # fish counted in each reach per year, for the report
        def fishcount(sid):
            sub = raw[raw['SITE'].str.replace(' ', '') == sid]
            sub = sub[sub['SPECIES'].map(lambda c: namer.from_sci(codes[c])[1])]
            return dict(sub.groupby('YEAR').size())
        eof_notes.append((stream, below, above, yrs, fishcount(below[0]), fishcount(above[0]) if above else {}))
    notes['eof'] = eof_notes
    return S


def pkg_and_4027(eml, d, namer, notes):
    fish = pd.read_csv(d / 'AS00601_v10.csv', dtype=str, keep_default_na=False)
    hab = pd.read_csv(d / 'AS00602_v8.csv', dtype=str, keep_default_na=False)
    codes = eml.attr_codes('SPECIES', 'AS00601_v10.csv')
    site_defs = eml.attr_codes('SITECODE', 'AS00601_v10.csv')
    boxes = {b[0].strip().lower(): b for b in eml.boxes()}
    loc = {}
    for code, dfn in site_defs.items():
        b = boxes.get(dfn.strip().lower())
        loc[code] = ((b[3] + b[4]) / 2, (b[1] + b[2]) / 2) if b else (None, None)
    S = Samples()
    nonfish, blank = set(), 0
    for tbl in (hab, fish):
        for _, r in tbl.iterrows():
            sc = r['SITECODE']
            s = S.add(sc, r['YEAR'], creek_name(site_defs.get(sc, '')) or 'Mack Creek', *loc[sc])
            if tbl is fish:
                c = r['SPECIES'].strip()
                if not c:
                    blank += 1
                    continue
                name, isfish = namer.from_sci(codes[c])
                if isfish:
                    s['species'].add(name)
                else:
                    nonfish.add(f'{c} ({codes[c]})')
    notes['coords'] = ('Per-reach bounding boxes in the EML sampling description, matched to the SITECODE definitions '
                       '(e.g. "Mack Creek Clear Cut Forest, lower reach"); midpoint of each box. Decimal degrees, '
                       'no UTM.')
    notes['full_why'] = ('true (decided from the EML; differs from the brief\'s example): "Each 50 m sub-reach is then '
                         'sampled with two-pass electrofishing. All vertebrates captured are measured and weighed", inside '
                         'block nets. The study\'s purpose is cutthroat trout, but the method takes every vertebrate; '
                         'coastal cutthroat trout is the only fish in these reaches (the rest are giant and torrent '
                         'salamanders). So a sample with only cutthroat is a whole-community result, not a targeted one.')
    notes['left_out'] = (f'Non-fish: {", ".join(sorted(nonfish))}. {blank} rows with no species ("not sampled", "DRY", '
                         '"JAM" unit notes). Habitat-only reach-years would count as "no fish".')
    return S


def pkg_and_5330(eml, d, namer, notes):
    fish = pd.read_csv(d / 'AS01001.csv', dtype=str, keep_default_na=False)
    codes = eml.attr_codes('SPECIES', 'AS01001.csv')
    site_defs = eml.attr_codes('SITE', 'AS01001.csv')
    S = Samples()
    nonfish = set()
    for _, r in fish.iterrows():
        sid = f"{r['SITE']}_{r['REACH_TYPE']}"
        s = S.add(sid, r['DATE'][:4], creek_name(site_defs.get(r['SITE'], '')))
        name, isfish = namer.from_sci(codes[r['SPECIES']])
        if isfish:
            s['species'].add(name)
        else:
            nonfish.add(f"{r['SPECIES']} ({codes[r['SPECIES']]})")
    notes['coords'] = ('none: the EML has only one box for all 9 streams and no per-site coordinates, so lat/lon are '
                       'blank. Site id = SITE + "_" + REACH_TYPE (OG old-growth / SG second-growth riparian).')
    notes['full_why'] = ('true: EML methods: "Fish and salamanders were collected using a backpack electroshocker", block '
                         'nets at both ends; single-pass mark-recapture (multi-pass depletion at Mack Creek); trout and '
                         'sculpin both recorded.')
    notes['left_out'] = (f'Non-fish: {", ".join(sorted(nonfish))}. Invertebrate, habitat, wood and pool tables (AS01002-5) '
                         'not used. Most HJA reaches here look like the same 2014 reaches as knb-lter-and.5484.4 (LO701/LO703, MR404, MCT_E, '
                         'MCT_W vs L701_*, L703_*, M404_*, MCTE_*, MCTW_*), but the package does not say so, so no '
                         'coordinates were borrowed; Cook and Fritz Creeks are outside the HJA. MACK has no fish rows here (the EML says Mack Creek data came from the LTER study, '
                         'i.e. knb-lter-and.4027).')
    return S


def pkg_edi_577(eml, d, namer, notes):
    survey = pd.read_csv(d / 'Survey.csv', dtype=str, keep_default_na=False)
    fish = pd.read_csv(d / 'Fish.csv', dtype=str, keep_default_na=False)
    lake = pd.read_csv(d / 'Lake.csv', dtype=str, keep_default_na=False)
    codes = eml.attr_codes('fish_species', 'Fish.csv')
    site_codes = eml.attr_codes('site_code_nbr', 'Survey.csv')
    caught = defaultdict(set)
    for _, r in fish.iterrows():
        name, isfish = namer.from_sci(None, common=codes[r['fish_species']])
        caught[(r['lake_id'], r['survey_date'])].add(name)
    S = Samples()
    dropped = defaultdict(int)
    unid = defaultdict(int)
    for _, r in survey.iterrows():
        pres, sc, kind = r['actual_fish_presence'], r['site_code_nbr'], r['fish_survey_type']
        if pres not in ('Yes', 'No'):
            dropped['fish presence not recorded'] += 1
            continue
        if sc in ('3', '5'):
            dropped[f'site code {sc} ({site_codes.get(sc, "")})'] += 1
            continue
        year = int(r['survey_date'].split('/')[-1])
        sp = caught.get((r['lake_id'], r['survey_date']), set())
        if pres == 'Yes' and not sp:
            sp = {'unidentified fish'}
            unid[kind if kind in ('Net', 'Visual') else 'method not recorded'] += 1
        s = S.add(r['lake_id'], year, '', None, None, full=(kind == 'Net'), species=sp)
    has_xy = [c for c in lake.columns
              if re.search(r'(^|_)(lat|lon|latitude|longitude|utm|easting|northing|x|y|coord\w*)(_|$)', c, re.I)]
    notes['coords'] = ('none: Lake.csv has no coordinate columns (' + (', '.join(has_xy) or 'checked: none') +
                       '); the EML says "Specific spatial information has been omitted from this dataset due to '
                       'management restrictions and location of endangered species". Site = the 5-digit lake_id; '
                       'water left blank (no lake names in the package).')
    notes['full_why'] = ('per survey: gill-net surveys (fish_survey_type "Net") -> true, every fish in the net recorded '
                         'to species; visual surveys -> false, they record fish presence only. EML methods defer to the '
                         'attached protocol PDF (not parsed).')
    notes['left_out'] = ('Surveys dropped: ' + ', '.join(f'{k}: {v}' for k, v in sorted(dropped.items())) +
                         '. Fish present but no species caught (species "unidentified fish"): ' +
                         ', '.join(f'{k} {v}' for k, v in sorted(unid.items())) +
                         '. Amphibian, zooplankton, substrate and stream tables not used. The R script is not read or run.')
    return S


PACKAGES = [
    ('knb-lter-cwt.3100.14', pkg_cwt_3100, False),
    ('edi.704.2', pkg_edi_704, False),
    ('knb-lter-cwt.3006.1', pkg_cwt_3006, False),
    ('knb-lter-cwt.3047.13', pkg_cwt_3047, False),
    ('knb-lter-and.5484.4', pkg_and_5484, False),
    ('knb-lter-and.4027.17', pkg_and_4027, False),
    ('knb-lter-and.5330.3', pkg_and_5330, False),
    ('edi.577.2', pkg_edi_577, True),
]

# Expected areas for the sanity check (lat_min, lat_max, lon_min, lon_max).
EXPECT = {
    'coweeta basin': (35.00, 35.10, -83.50, -83.40),
    'h.j. andrews': (44.15, 44.30, -122.30, -122.05),
    'peeks creek': (35.115, 35.13, -83.30, -83.28),
}


def fmt(v, nd=6):
    return '' if v is None else f'{v:.{nd}f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', type=Path, default=SRC)
    ap.add_argument('--out', type=Path, default=OUT)
    a = ap.parse_args()
    rows, limits, report = [], [], []
    for pkg, fn, is_lake in PACKAGES:
        d = a.src / pkg
        eml = Eml(d / f'{pkg}.xml')
        assert eml.package == pkg, (eml.package, pkg)
        namer = Namer(eml.taxa_common())
        notes = {}
        lim = []
        S = fn(eml, d, namer, notes, lim) if fn is pkg_and_5484 else fn(eml, d, namer, notes)
        credit, licence = eml.credit(), eml.licence()
        prow = []
        for (site, year), s in sorted(S.d.items(), key=lambda kv: (kv[0][0].zfill(8), kv[0][1])):
            prow.append({'package': pkg, 'site': site, 'water': s['water'], 'lat': fmt(s['lat']),
                         'lon': fmt(s['lon']), 'year': year, 'species': clean_species(s['species']),
                         'full': 'true' if s['full'] else 'false', 'lake': 'true' if is_lake else 'false',
                         'credit': credit, 'licence': licence})
        rows += prow
        for l in lim:
            l.update(lat=fmt(l['lat']), lon=fmt(l['lon']), credit=credit, licence=licence)
        limits += lim
        report.append((pkg, eml, namer, notes, prow, credit, licence))

    with open(a.out / 'edi_fish_samples.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, SAMPLE_COLS)
        w.writeheader()
        w.writerows(rows)
    with open(a.out / 'edi_fish_limits.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, LIMIT_COLS)
        w.writeheader()
        w.writerows(limits)
    write_report(a.out / 'edi_fish_report.md', report, rows, limits)
    print(f'{len(rows)} samples, {len(limits)} limits -> {a.out}')


def write_report(path, report, rows, limits):
    L = ['# EDI fish packages -> edi_fish_samples.csv', '',
         'Generated by `edi_fish.py` from the unpacked packages in `/Volumes/Extreme/Claude/Fishing/downloads/edi/`. '
         'One row per site (or lake) and year; visits, passes, channel units and mark/recapture days within a year '
         'are merged. `species` = fish only (crayfish, salamanders, frogs left out), lower-case common names, '
         'sorted; "" = sampled with no fish. "unidentified X" (genus-level or unknown fish) is dropped when an X is '
         'identified in the same sample.', '',
         '**Credits:** none of the 8 EMLs carries a `<citation>` element, so `credit` is assembled in the EDI '
         'portal\'s citation style from the EML\'s own creators, pubDate, title, package revision and DOI (Coweeta '
         'packages have no DOI in their EML; the package ID is given instead).', '',
         '## Summary', '',
         '| package | rows | sites | years | species | rows with coordinates | full | licence |',
         '|---|---|---|---|---|---|---|---|']
    for pkg, eml, namer, notes, prow, credit, licence in report:
        df = pd.DataFrame(prow)
        sp = {s for x in df.species for s in x.split(', ') if s}
        yrs = f'{df.year.min()}-{df.year.max()} ({df.year.nunique()})'
        full = ', '.join(f'{k}: {v}' for k, v in df.full.value_counts().items())
        L.append(f'| {pkg} | {len(df)} | {df.site.nunique()} | {yrs} | {len(sp)} | {(df.lat != "").sum()} | {full} | {licence} |')
    allsp = pd.DataFrame(rows)
    L += ['', f'Total: {len(rows)} sample rows, {(allsp.lat != "").sum()} with coordinates; '
          f'{len(limits)} end-of-fish limits.', '']
    for pkg, eml, namer, notes, prow, credit, licence in report:
        df = pd.DataFrame(prow)
        sp = sorted({s for x in df.species for s in x.split(', ') if s})
        L += [f'## {pkg}', '', f'*{txt(kid(eml.ds, "title"))}*', '',
              f'- Rows {len(df)}, sites {df.site.nunique()}, years {df.year.min()}-{df.year.max()} '
              f'({df.year.nunique()} distinct), species {len(sp)}; no-fish samples {(df.species == "").sum()}.',
              f'- Species: {", ".join(sp)}.',
              f'- Coordinates: {notes["coords"]}',
              f'- Full community: {notes["full_why"]}',
              f'- Licence: **{licence}**. Rights text (start): "{eml.rights()[:200]}{"..." if len(eml.rights()) > 200 else ""}"',
              f'- Credit: {credit}',
              f'- Left out / caveats: {notes["left_out"]}']
        if namer.used_builtin:
            L.append('- Common names not given in the EML, taken from the script\'s AFS table: '
                     + '; '.join(sorted(namer.used_builtin)) + '.')
        if namer.kept_sci:
            L.append('- Kept as scientific names (no common name known): ' + ', '.join(sorted(namer.kept_sci)) + '.')
        L.append('- Sanity: ' + sanity(eml, df))
        if pkg in COWEETA_KML_PAIRS:
            L.append('- Cross-check of the inferred KML pairs: ' + nearest_3100(df, rows) + '.')
        if 'eof' in notes:
            L += ['', '### End of fish (edi_fish_limits.csv)', '',
                  'The data give the limit through paired SITE codes, defined in the EML as:']
            for stream, below, above, yrs, fb, fa in notes['eof']:
                L.append(f'- `{below[0]}` = "{below[1]}"; `{above[0] if above else "-"}` = "{above[1] if above else ""}". '
                         f'Surveyed {", ".join(map(str, yrs))}. Fish counted below: '
                         f'{", ".join(f"{k}: {v}" for k, v in sorted(fb.items())) or "none"}; above: '
                         f'{", ".join(f"{k}: {v}" for k, v in sorted(fa.items())) or "none"}.')
            L += ['', 'The EML sampling description: "the upstream most location of cutthroat trout was noted several '
                  'years and an additional site 30-50 m above the end of fish was sampled". The limit point is the '
                  'GIS-checked downstream end of the above-EOF reach (AS01103), i.e. within about 100-160 ft above the '
                  'last fish; the year is the latest survey. The field net coordinates in AS01104 were not used: several '
                  'are copied between reaches and years (e.g. Mack 2017 below/above share one top-net point). The point '
                  'moved between years (a 2016 note: "found at 2015 EOF (above 2016 EOF)"), and fish were caught in '
                  'the above-EOF reach once (Lookout 2016), so treat each point as approximate.']
        L.append('')
    Path(path).write_text('\n'.join(L), encoding='utf-8')


def nearest_3100(df, rows):
    ref = [(float(r['lat']), float(r['lon']), r['site'], r['water']) for r in rows
           if r['package'] == 'knb-lter-cwt.3100.14' and r['lat']]
    out = []
    for _, r in df.drop_duplicates('site').iterrows():
        la, lo = float(r.lat), float(r.lon)
        dist = [(math.hypot((la - a) * 111320, (lo - b) * 111320 * math.cos(math.radians(la))), s, w)
                for a, b, s, w in ref]
        m, s, w = min(dist)
        out.append(f'{r.site} is {m * 3.28084:,.0f} ft from 3100 site {s} ({w})')
    return '; '.join(out)


def sanity(eml, df):
    pts = df[df.lat != ''][['lat', 'lon']].astype(float).drop_duplicates()
    if pts.empty:
        return 'no coordinates to check.'
    out = []
    boxes = eml.boxes()
    if boxes:
        box = boxes[0]
        w, e, n, s = box[1], box[2], box[3], box[4]
        tol = 0.01
        inside = ((pts.lat.between(s - tol, n + tol)) & (pts.lon.between(w - tol, e + tol))).sum()
        out.append(f'{inside}/{len(pts)} distinct points inside the EML bounding box '
                   f'({s:.3f}-{n:.3f} N, {w:.3f}-{e:.3f} E, with 0.01 deg slack)')
    else:
        out.append('the EML has no bounding box to check against')
    out.append(f'points span {pts.lat.min():.4f}-{pts.lat.max():.4f} N, {pts.lon.min():.4f}-{pts.lon.max():.4f} E')
    for name, (a, b, c, dd) in EXPECT.items():
        k = (pts.lat.between(a, b) & pts.lon.between(c, dd)).sum()
        if k:
            out.append(f'{k} in the expected {name} area ({a}-{b} N, {c}-{dd} E)')
    return '; '.join(out) + '.'


if __name__ == '__main__':
    main()
