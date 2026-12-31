"""What the agencies say of their own access sites, trailheads and parking today: closed and why, the season, the hours, the fee, a permit,
whose land it is, and what kind of site. 02e_access.py makes the points and keeps a few of these words; most were lost on the way (the Oregon
Marine Board marks 59 of its sites closed and says why, the Forest Service 61: no card said so, 2026-12-30). 11c_land.py calls save() after
its own work, 06_map.py reads the file (accesssites.py) and joins it to the points by place and name.

  layers   LAYERS: an agency's own list, one row a source of the points: where it is, which fields, and a function that turns a record into
           words. A code is decoded there (Washington's "CT", Oregon forestry's 1): an ArcGIS service answers GeoJSON with codes, not words
  pages    PAGES: an agency's page of closures with a table, read on each build (North Carolina's boating and fishing areas). It outranks the
           agency's own layer, which went on saying OPEN for all of them
  parks    the National Park Service's alerts (closuresources.closed_places()): the trailheads, launches and lots an alert says are closed, for the
           points of that name in the park whichever list they are from (two of Shenandoah's stood open through a closure, 2026-12-30)
  table    data/access_rules.csv: the pages in prose, read by hand, a row a place, in the columns of data/falls_rules.csv: kind, words, source,
           url, read, and ask_days after which audit/scripts/falls_rules.py lists it to be asked again. `until`: the day it ends by itself

A record of words, every part left out where the source says nothing (an empty field is no word: never "no closure"):
  k      in (closed: no way in), ask (only guests, members, permit holders), care (something else to know), as placerules.py has them
  t      the sentence; u, d, z: its address, the day it was read, the day it ends
  season, hours, fee ("no" or words), permit
  own    the agency's own site ("agency"), another public body's ("public"), private land ("private"), or None where not said
  body   the owner's name, only of a public body, a company or a trust (body()): never a person's
  type   the kind of site, where the source's own field says it better than 02e's guess
  made   a point the list's makers worked out, no site ("stocked": Virginia's inventory put one on each stocked stretch)
  drop   no public access site at all (a wish list, a lot for staff)
Every request says who asks, one at a time; a layer that can't be read leaves its sites as 02e has them (netfetch.py's last good copy first)."""
import csv, datetime, glob, html, json, os, re, time

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}


def s_(v):
    """A clean string without markup, or None. A field's filler ("None", "<Null>", "N/A") is nothing."""
    if v is None or isinstance(v, float) and v != v:
        return None
    v = re.sub(r"<(?:br|/p|/li)[^>]*>", ". ", str(v))
    v = re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", v))).replace(" .", ".").strip(" .;\u00a0")
    v = re.sub(r"(?:\. ?)+(?=\. )|(?<=\.)\.+", "", v)
    return None if not v or re.fullmatch(r"(?i)none|null|<?null>?|n/?a|no|unknown|no response|-+", v) else v


def first(v, n=220):
    """The first sentences of a text, whole ones, up to n characters."""
    v = s_(v)
    if not v or len(v) <= n:
        return v and v + "."
    out = ""
    for p in re.split(r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\bSt\.)(?<!\bMt\.) ", v):
        if out and len(out) + len(p) > n:
            break
        out = f"{out} {p}".strip()
    return out if len(out) <= n + 60 else out[:n].rsplit(" ", 1)[0] + " ..."


def said(v):
    """An agency's capitals in small letters."""
    v = s_(v)
    return v[:1] + v[1:].lower() if v and v.upper() == v else v


MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|spring|summer|fall|autumn|winter|memorial day|labor day)"


def season(v):
    """An opening season in words, or None: "Open year-round" is no season, nor a year long gone's ("2023 Season")."""
    v = first(v, 120)
    if v and re.fullmatch(rf"(?:(?:early|mid|late|first of|end of)[- ])?{MONTH}(?: \d{{1,2}})?\.?", v, re.I):
        return f"Opens {'' if re.search(r'[0-9]', v) else 'in '}{v.rstrip('.')}"
    if not v or not re.search(rf"\b{MONTH}\b|\bseason", v, re.I) or not re.search(r"\b(?:open|opens|close[ds]?|closures?|until|through|to|best)\b|\w ?[-\u2013] ?\w", v, re.I) or re.search(r"\b(?:year[- ]?(?:a)?round|yearlong|all year)\b", v, re.I) and not re.search(r"campground|clos|snow", v, re.I):
        return None
    y = [int(x) for x in re.findall(r"\b(20\d\d)\b", v)]
    return None if y and max(y) < datetime.date.today().year else re.sub(r"\bvarry\b", "vary", v.rstrip("."))


# ---- whose land: only the name of a body, never a person's ----
_PUBLIC = re.compile(r"\b(?:county|counties|city|town|twon|township|twp|borough|boro|village|state|national|federal|u\.? ?s\.? |us(?:fs|fws|ace|acoe|da)?|usda|army|corps?|coe|dept|department|division|bureau|commission|commision|authority|"
                     r"district|port of|metro|tva|tennessee valley|blm|nps|dnr|dcnr|dcr|dgif|dwr|wrc|vdot|dot|doh|wvdoh|wvdnr|wvsp|wvsf|wvca|scprt|scdnr|pgc|pfbc|f&w|wildlife|forestry|forest service|park service|public works|"
                     r"parks? (?:and|&)|university|school|tribes?|board of|cpw|sjwd|sjwrd|water (?:district|commission|department)|conservation district)\b", re.I)
_BODY = re.compile(r"\b(?:energy|power|electric|hydro\w*|railroad|railway|csx|norfolk southern|ppl|aep|pacificorp|georgia.pacific|inc|llc|corp|company|co\.|conservancy|trust|foundation|association|assoc|authority|utilities|waterworks|"
                   r"greenway|watershed council)\b", re.I)
_NAMES = {"coe": "Army Corps of Engineers", "usace": "Army Corps of Engineers", "usacoe": "Army Corps of Engineers", "usfs": "Forest Service", "nps": "National Park Service", "tva": "Tennessee Valley Authority", "vdot": "Virginia Department of Transportation",
          "wvdoh": "West Virginia Division of Highways", "doh": "West Virginia Division of Highways", "nc dot": "North Carolina Department of Transportation", "scprt": "South Carolina State Parks", "pgc": "Pennsylvania Game Commission",
          "aep": "Appalachian Power", "appalacian power": "Appalachian Power", "csx": "CSX railroad", "ga power": "Georgia Power", "dcnr": "Pennsylvania DCNR", "metro": "Metro (Portland)", "ppl": "PPL", "wvca": "West Virginia Conservation Agency"}


def body(owner):
    """(own, name): the kind of owner a list gives, and its name where it is a body; a person's name is only "private"."""
    v = s_(owner)
    if not v or re.search(r"no file|unknown", v, re.I):
        return None, None
    if re.match(r"(?i)private", v):
        return "private", None
    n = _NAMES.get(v.lower(), v)
    n = re.sub(r"(?i)^(?:u\.? ?s\.? )(?=forest service)", "", n)
    if n.lower() in ("city", "county", "town", "state"):
        return "public", None
    if n.upper() == n and len(n) > 5:
        n = " ".join(w if w in ("NC", "WRC", "US", "LLC", "II", "SC") else w.capitalize() for w in n.split())
        n = re.sub(r"\b(Of|And|The)\b", lambda m: m[0].lower(), n)
    if _PUBLIC.search(v) or v.lower() in _NAMES and not _BODY.search(n):
        return "public", n
    if _BODY.search(n) or v.lower() in _NAMES:
        return "private", re.sub(r"(?i)[, ]+(?:inc|llc)\b\.?", "", n.split(",")[0])
    return "private", None


def words(**k):
    return {a: b for a, b in k.items() if b not in (None, "", False)}


def own(owner, agency):
    """The three owner words, `agency` a pattern of the source's own names."""
    if s_(owner) and re.search(agency, owner, re.I):
        return dict(own="agency")
    o, n = body(owner)
    return dict(own=o, body=n)


def yes(v):
    return bool(re.fullmatch(r"(?i)\s*(?:y|yes|true|1)\s*", str(v if v is not None else "")))


# ---- the Forest Service (its two lists of recreation sites) ----
WHY = {"DAMAGED DURING NATURAL DISASTER": "damaged in a natural disaster", "INSUFFICIENT RESOURCES": "the Forest Service has no means to run it", "UNMITIGATED HAZARDOUS CONDITIONS": "hazards there are not dealt with yet",
       "PLANNED FOR DECOMMISSIONING": "it is to be given up", "EVALUATE FOR FUTURE USE": "its future is being decided"}


FS_CLOSED = "The Forest Service lists it as closed."


def fee_words(charged, text):
    """A fee as a card says it: "$5 per vehicle per day", "yes", "no", or None."""
    t = s_(text) or ""
    m = re.search(r"\$ ?\d+(?:\.\d\d)?(?:(?: ?/ ?| per | a )(?:vehicle|car|person|rider|operator|paddleboat|boat|day))+", t, re.I)
    if m and not re.search(r"\bfree\b", t, re.I):
        return re.sub(r" ?/ ?| a (?=day|vehicle|car)", " per ", m[0].replace("$ ", "$"))
    if yes(charged):
        return "yes"
    if re.match(r"(?i)no fees?\b|none$|free\b", t) or str(charged).strip().upper() == "N" and (not t or re.match(r"(?i)no ", t)):
        return "no"
    return "yes" if re.search(r"(?i)\bpass (?:is )?required\b|\bfee (?:is )?required\b", t) else None


def shut_words(text):
    """A sentence of a source's remarks that says the place can't be reached or is closed, or None."""
    for p in re.split(r"(?<=[.!?;]) ", s_(text) or ""):
        if re.search(r"\binaccessible\b|\b(?:site|trailhead|trail|ramp|area|road|bridge|lot|launch|access)\b[^.]{0,60}\bclosed\b|^(?:temporarily )?closed\b", p, re.I) and not re.search(r"\bclosed to\b|\bdogs?\b", p, re.I):
            return p.strip()
    return None


def usfs_site(r):
    st, why = (r.get("seasonal_operational_status") or "").upper(), WHY.get((r.get("op_status_reason") or "").strip().upper())
    camp = "CAMP" in (r.get("site_type") or "").upper()          # (its fee is for the night)
    out = words(own="agency", fee=None if camp else fee_words(r.get("fee_charged"), r.get("fee_description")), season=season(r.get("season_description")) or season(r.get("open_season")) or season(r.get("operational_hours")),
                hours=hours(r.get("operational_hours")))
    if re.search(r"(?i)no longer exists|should be deleted", r.get("operational_hours") or ""):
        return {**out, "k": "in", "t": "No longer there: the Forest Service's own list says so."}
    if st.startswith("CLOSED FOR SEASON"):
        return {**out, "k": "care", "t": "Closed for the season."}          # (a winter closure: the day it was read stands under it)
    if st.startswith("CLOSED"):
        return {**out, "k": "in", "t": f"Closed: {why}." if why else FS_CLOSED}
    if re.fullmatch(r"(?i)\s*closed\W*", r.get("operational_hours") or ""):
        return {**out, "k": "in", "t": FS_CLOSED}
    x = shut_words(r.get("restrictions")) or shut_words(r.get("operational_hours"))
    if x:
        now = re.search(r"\binaccessible\b", x, re.I) and not re.search(r"\bmay\b", x, re.I)
        return {**out, "k": "in" if now else "care", "t": first(x, 200)}
    return out


def usfs_page(r):
    st = (r.get("openstatus") or "").lower()
    span = " to ".join(x for x in (s_(r.get("open_season_start")), s_(r.get("open_season_end"))) if x) if s_(r.get("open_season_end")) else r.get("open_season_start")
    out = words(own="agency", fee=fee_words(None, r.get("feedescription")), season=season(span), hours=hours(r.get("operational_hours")), u=s_(r.get("recareaurl")))
    if st in ("closed", "temporarily closed"):
        return {**out, "k": "in", "t": "Closed for now." if st.startswith("temp") else FS_CLOSED}
    if st == "not cleared":
        return {**out, "k": "care", "t": "Not cleared yet: trees may lie across it."}
    return out


def hours(v):
    """Hours of the day, or None: "Open 24 hours" and a campground's check-in say nothing."""
    v = (s_(v) or "").replace("oevernight", "overnight")
    if not v or len(v) > 90 or not re.search(r"(?i)sunrise|sunset|dawn|dusk|\d ?[ap]\.?m|day use only", v) or re.search(r"(?i)24 ?hours|check[- ]?in", v):
        return None
    return re.sub(r"([ap]\.m)$", r"\1.", re.sub(r"(?i)^day use only[:;]? (?:open )?", "Day use only, ", v[:1].upper() + v[1:]))


# ---- the states ----
def osmb(r):
    o = own(r.get("owner"), r"marine board")
    typ = {"Hand Carry Boat Launch": "hand launch", "Boat Slide": "hand launch", "Trailered Boat Launch": "boat ramp"}.get(s_(r.get("launch_type")))
    out = words(season=season(r.get("operating_dates")), hours=hours(r.get("operating_hours")), fee="yes" if yes(r.get("USEFEE")) else None, type=typ, **o)
    p = first(r.get("operating_dates"), 160)
    if p and re.search(r"(?i)\bpermit required\b", p):
        out["permit"], out["season"] = p, None
    st, note = s_(r.get("oa_status")), first(r.get("oa_note"), 240)
    if st == "Closed":
        # its note can say more than the word: "Mongold Day use is open", "Hand launch is available", "Paddlecraft may launch from shore"
        part = note and re.search(r"(?i)\b(?:is|remains?|will remain) (?:now )?open\b|\bhand launch is available\b|\bpaddlecraft (?:may|can)\b", note)
        said_ = note if note and re.search(r"(?i)\bclos", note) else f"Closed. {note or ''}".strip()
        # "closed for the season", "closed for winter": a season's word, true of the day it was read (its card says which), no closure that shuts the ramp in July
        winter = re.search(r"(?i)\bfor (?:the )?(?:season|winter)\b", said_)
        due = r.get("oa_antopendt")
        if isinstance(due, (int, float)) and not re.search(r"\b20\d\d\b", said_):
            said_ += f" It is expected to open {datetime.datetime.fromtimestamp(due / 1000, datetime.timezone.utc):%B %Y}."
        out.update(k="care" if part or winter else "in", t=said_)
    elif st == "Update" and note:
        out.update(k="care", t=note)
    return words(**out)


def ncwrc(r):
    return words(**own(r.get("Owner"), r"^\s*nc wrc\b"))


def twra(r):
    com, mon = first(r.get("Comments"), 160), s_(r.get("ClosedMonths"))
    out = words(fee="yes" if yes(r.get("AccessFee")) else "no" if r.get("AccessFee") == "No" else None, **own(r.get("Owner"), r"twra"))
    if mon and re.search(rf"(?i)\b{MONTH}\b", mon):
        out["season"] = "Closed " + re.sub(r"(?i)^closed ", "", mon)
    if com and re.search(r"(?i)paying campers? only|must be a paying camper", com):
        out.update(k="ask", t="Only for the campground's paying guests.")
    elif com and re.search(r"(?i)no public (?:boat )?ramp", com):
        out.update(k="ask", t="A private marina without a public ramp: ask there first.")
    elif com and re.search(r"(?i)no longer a (?:marina|access)", com):
        out.update(k="in", t="Closed: no longer an access.")
    elif com and re.match(r"(?i)destroyed\b", com):
        out.update(k="in", t="Destroyed by Hurricane Helene's flood in 2024.")
    elif com and re.search(r"(?i)\bprivate property\b", com):
        out.update(k="care", t="On private property that the public uses for now: respect any sign.")
    elif com and re.search(r"(?i)bridge destroyed", com):
        out.update(k="care", t="The bridge was destroyed by Hurricane Helene's flood (Sept 2024); the ramp can still be used.")
    return words(**out)


def pfbc(r):
    o = s_(r.get("OWNERSHIP")) or ""
    out = words(**(dict(own="private", body=body(r.get("OWNER"))[1]) if o.startswith("Private") else dict(own="agency") if o == "PFBC" else own(r.get("OWNER") if s_(r.get("OWNER")) not in (None, "Private") else o, r"^pfbc$")))
    if yes(r.get("FEE")):
        out["fee"] = "yes"
    elif r.get("FEE") == "N":
        out["fee"] = "no"
    if yes(r.get("PIER")) and not yes(r.get("RAMP")):
        out["type"] = "fishing pier"
    return out


def gadnr(r):
    st = s_(r.get("Status")) or ""
    out = words(fee="yes" if yes(r.get("Fee")) else "no" if r.get("Fee") == "N" else None, **own(r.get("Owner"), r"^(?:ga )?dnr\b"))
    return {**out, "k": "in", "t": "Closed."} if st == "Closed" else out


def wa_dnr(r):
    st = {"CP": "Closed for good.", "CT": "Closed for now.", "Closed - Permanent": "Closed for good.", "Closed - Temporary": "Closed for now."}.get(s_(r.get("SITE_STATUS")))
    if s_(r.get("SITE_STATUS")) in ("P", "Planned"):
        return {"drop": "planned, not built"}
    return words(own="agency", permit="Discover Pass needed on the vehicle", k=None if not st else "care" if "season" in st else "in", t=st)


def odf(r):
    st = {"1": "Closed for the season.", "2": "Closed for forest work."}.get(str(r.get("facilitystatus")))
    return words(own="agency", season={"1": "Mid-May to early October", "2": "April to October"}.get(str(r.get("season"))), k=None if not st else "care" if "season" in st else "in", t=st)


VA_TABLES = {"Stocked_Trout_Reaches": "stocked", "Stocked_Trout_Lakes_featNHDWaterbody": "stocked", "Lake_Centroids_featNHDWaterbody": "stocked", "publicFishingAreas_DNR_200204_ll83": "stocked"}


def vadcr(r):
    """Virginia's inventory of 2021 puts many lists together. Of the stocked trout water and some West Virginia fishing water it has no site,
    only a stretch: "access point generated" is a point its makers put on the creek, on private land as often as not."""
    if (r.get("use_why") or "").startswith("access point generated"):
        return {"made": "stocked" if r.get("src_table") in VA_TABLES else "stretch"}
    return {}


def vtp(r):
    a = (s_(r.get("Access")) or "").lower()
    return words(own="agency", season={"seasonal": "Open part of the year only", "winter": "Open in winter only"}.get(a))


L = []                # (source as the points name it, states, layer, fields, the name's field, words, where)


def layer(src, states, url, name, fn, fields="*", where="1=1"):
    L.append(dict(src=src, states=states, url=url, name=name, fn=fn, fields=fields, where=where))


EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW"
layer("USFS", "US", f"{EDW}/EDW_RecInfraRecreationSites_02/MapServer/0", ("public_site_name", "site_name"), usfs_site,
      "site_name,public_site_name,site_type,seasonal_operational_status,op_status_reason,open_season,season_description,operational_hours,fee_charged,fee_description,restrictions",
      "development_status='EXISTING' AND site_type IN ('TRAILHEAD','FISHING SITE','BOATING SITE','CAMPGROUND','GROUP CAMPGROUND','CAMPING AREA','HORSE CAMP','PICNIC SITE','GROUP PICNIC SITE','DAY USE AREA','SWIMMING SITE')")
layer("USFS", "US", f"{EDW}/EDW_RecreationOpportunities_01/MapServer/0", ("recareaname",), usfs_page, "recareaname,recareaurl,openstatus,open_season_start,open_season_end,operational_hours,feedescription",
      "markeractivity IN ('Trailhead','Boating - Motorized','Boating - Non-Motorized','Lake and Pond Fishing','River and Stream Fishing')")
layer("Oregon State Marine Board", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Boating_Access_Sites_OA/FeatureServer/0", ("name",), osmb,
      "name,owner,manager,operating_dates,operating_hours,facility_type,launch_type,USEFEE,oa_status,oa_note,oa_antopendt")
for _u, _n in (("NCWRC_Boating_Access_Areas_view/FeatureServer/0", "BAA_Name"), ("NCWRC_Public_Fishing_Areas_view/FeatureServer/0", "PFA_Name")):
    layer("NCWRC", "NC", f"https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/{_u}", (_n,), ncwrc, f"{_n},Water_Access,Site_Status,Owner")
layer("TWRA", "TN", "https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/AllAccessSites/FeatureServer/0", ("Name",), twra, "Name,Owner,Manager,AccessFee,OpenYearRound,ClosedMonths,Comments")
layer("PFBC", "PA", "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/Access/MapServer/0", ("ACC_NAME",), pfbc, "ACC_NAME,RAMP,PIER,OWNER,OWNERSHIP,FEE")
layer("Georgia DNR", "GA", "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/WRD_Water_Access_Points/FeatureServer/0", ("Name",), gadnr, "Name,Fee,Status,Owner")
layer("SCDNR", "SC", "https://services.arcgis.com/acgZYxoN5Oj8pDLa/arcgis/rest/services/South_Carolina_Public_Water_Access_PUBLIC_VIEW/FeatureServer/0", ("WaterAccessName",),
      lambda r: words(fee="yes" if re.search(r"(?i)\bfee\b", r.get("Comments") or "") else None, **own(r.get("Owner"), r"scdnr|department of natural resources")), "WaterAccessName,Owner,Comments")
layer("Virginia DWR", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Boating_Access_Locations/FeatureServer/0", ("SITENAME",), lambda r: words(**own(r.get("Owner"), r"^dwr$")), "SITENAME,Owner")
# its plan of places on the Shenandoah where an access could be bought or built: no public access, on private land (24 points shown as walk-in access)
layer("Virginia DWR", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/Projects/ShenandoahWatershedRiverAccess/FeatureServer/0", ("Location",), lambda r: {"drop": "a plan of places for a future access"}, "Location,Category")
layer("Virginia DCR", "VA", "https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/Aquatic_recreation_access_points/FeatureServer/0", ("src_name",), vadcr, "src_name,src_table,use_why")
layer("CT DEEP", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/Connecticut_DEEP_Boat_Launches/FeatureServer/0", ("LAUNCHNAME",), lambda r: {"own": "agency"}, "LAUNCHNAME,LAUNCHTYPE")
layer("WVDNR", "WV", "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/West_Virginia_Public_Fishing_Access_Sites/FeatureServer/28", ("SiteName",), lambda r: words(**own(r.get("Ownership"), r"wvdnr|wvsp|state park")), "SiteName,Ownership")
layer("CDFW", "CA", "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/FishingGuide/FeatureServer/0", ("Facility_Name",),
      lambda r: words(own="private" if r.get("Type_of_Ownership_Gov_or_Non") == "Private" else "public", body=body(r.get("Owner"))[1]), "Facility_Name,Owner,Type_of_Ownership_Gov_or_Non")
layer("DNREC", "DE", "https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Society/DE_Fishing_Access/FeatureServer/0", ("TIDAL_FISHING_ACCESS_AREAS", "GNIS_NAME"),
      lambda r: words(k="care" if r.get("RAMPS") == "Closed" else None, t="Its boat ramp is closed." if r.get("RAMPS") == "Closed" else None), "TIDAL_FISHING_ACCESS_AREAS,GNIS_NAME,FACILITY,PUBLICACCESS,RAMPS")
layer("Maryland DNR", "MD", "https://services.arcgis.com/njFNhDsUCentVYJW/arcgis/rest/services/Public_View_Angler_Access_Sites_/FeatureServer/0", ("Name_1",),
      lambda r: words(fee="yes" if yes(r.get("FeeRequire_1")) else None, permit="A use permit is needed" if yes(r.get("UsePermit_1")) else None, season=season(r.get("SeasonalOp_1"))), "Name_1,UsePermit_1,FeeRequire_1,SeasonalOp_1")
layer("WGFD", "WY", "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/PAA_Locations/FeatureServer/4", ("PAA_Name",),
      lambda r: words(own="agency", season=season(f"Open {r['AccessDates']}" if s_(r.get("AccessDates")) and not re.match(r"(?i)open", r["AccessDates"]) else r.get("AccessDates"))), "PAA_Name,AccessDates,Notes")
layer("Vermont F&W", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/2", ("AccessName",), lambda r: words(**own(r.get("Owner"), r"^(?:f&w|lease)$")), "AccessName,Owner,Manager")
layer("Vermont ANR", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFPR_WM_NOCACHE/MapServer/23", ("Name",), vtp, "Name,ANRUnit,Access")
layer("WA DNR", "WA", "https://gis.dnr.wa.gov/site2/rest/services/Recreation/DNR_Recreation_Sites/MapServer/0", ("NAME",), wa_dnr, "NAME,SITE_TYPE,SITE_STATUS")
layer("Oregon Department of Forestry", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Recreation_Inventory_Public_View/FeatureServer/2", ("name", "facilityname", "NAME"), odf)


def read_layer(x, bb, get=None):
    """[{src, name, lon, lat, w}] of one layer inside bb (lon0, lat0, lon1, lat1)."""
    import netfetch
    get = get or netfetch.request
    out, off = [], 0
    while True:
        r = get("GET", x["url"] + "/query", headers=UA, timeout=90, params=dict(where=x["where"], geometry=",".join(f"{v:.5f}" for v in bb), geometryType="esriGeometryEnvelope", inSR=4326,
                spatialRel="esriSpatialRelIntersects", outFields=x["fields"], outSR=4326, f="geojson", resultOffset=off, resultRecordCount=1000))
        j = r.json()
        if "features" not in j:
            raise RuntimeError(str(j)[:160])
        for f in j["features"]:
            p, g = f["properties"], f.get("geometry") or {}
            c = g.get("coordinates") or ()
            while c and isinstance(c[0], list):
                c = c[0]
            if len(c) >= 2:
                out.append([round(c[0], 6), round(c[1], 6), next((s_(p.get(n)) for n in x["name"] if s_(p.get(n))), None), p])
        off += len(j["features"])
        if not netfetch.more(j, len(j["features"]), 1000):
            return out
        time.sleep(1.5)


# ---- North Carolina's pages of closed boating and fishing areas ----
NC = "https://www.ncwildlife.gov/connect/ncwrc-operations-closings-and-alerts/"
PAGES = [("NCWRC", "NC", NC + "boating-access-area-full-and-partial-closings"), ("NCWRC", "NC", NC + "public-fishing-area-full-and-partial-closings")]


def cells(page):
    """The rows of a page's tables, each {its column's head (small letters): its text}."""
    t_ = lambda x: s_(x) or ""
    out = []
    for tab in re.findall(r"(?is)<table\b.*?</table>", page):
        rows = [[t_(c) for c in re.findall(r"(?is)<t[hd]\b[^>]*>(.*?)</t[hd]>", r)] for r in re.findall(r"(?is)<tr\b.*?</tr>", tab)]
        rows = [r for r in rows if any(r)]
        if len(rows) > 1:
            h = [c.lower() for c in rows[0]]
            out += [dict(zip(h, r)) for r in rows[1:] if len(r) == len(h)]
    return out


def closed_line(when_, why):
    """ "Closed until further notice: hurricane damage. Refer to Yancey County Parks & Recreation." from a table's dates and reason."""
    w = re.sub(r"(?i)\b(until) further notice\b", "until further notice", s_(when_) or "").strip()
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})\s*[-\u2013]\s*(.+)$", w)
    if m:
        w = f"since {datetime.date(int(m[3]), int(m[1]), int(m[2])):%B} {int(m[2])}, {m[3]}, {m[4]}"
    y = re.sub(r"\b(?:Damages?|Repairs?|Construction|Work|Conditions?|Levels?|Issues?)\b", lambda k: k[0].lower(), said(why) or "")
    y = y and (y[:1].lower() + y[1:] if not re.match(r"[A-Z]{2}|(?:Duke|The|US|U\.S)\b", y) else y)
    head = "Closed" if not w else f"Closed {w[:1].lower() + w[1:]}" if re.match(r"(?i)until|since|indefinite", w) else f"Closed: {w}" if not re.match(r"(?i)clos", w) else w
    return first(head + (f": {re.sub('^due to ', '', y)}" if y else ""), 240)


def _page(url, get=None):
    """The page's text; an error where it no longer holds a table of areas, so that a page built anew never reads as "nothing is closed"."""
    import netfetch
    r = (get or netfetch.request)("GET", url, headers=UA, timeout=60)
    r.raise_for_status()
    if not list(cells(r.text)):
        raise RuntimeError(f"{url}: no table of closed areas on the page")
    return r.text


def ncwrc_page(page):
    """[(name, county, words)] of one of those pages."""
    out = []
    for r in cells(page):
        g = lambda *ks: next((v for k, v in r.items() if any(q in k for q in ks) and v), None)
        name, why, when = g("area", "name", "site"), g("reason", "note", "comment", "detail", "description"), g("date", "closing", "closure", "status", "duration")
        if not name:
            continue
        part = re.search(r"(?i)\bpartial\b|\b(?:is|remains?) open\b|\bhand launch\b[^.]*\bopen\b", f"{when} {why}")
        out.append((name, g("county"), words(k="care" if part else "in", t=closed_line(when, why))))
    return out


def table(path=None):
    """data/access_rules.csv: the rows still in force (a day in `until` ends one by itself). A row is tied to the map in one of three ways: a place
    (lat, lon and near_m: the points of that name there, and the one at the very spot), a creek (`creek`: the reaches of that name there), or a
    piece of land (`land`: a pattern its holding's name on the land layer fits, "name @ owner"): all creeks, lakes and places in it. kind: in, ask,
    care (placerules.py), or permit: the permit, pass or fee the land asks for, a quiet line on the cards of its creeks (creekfacts.py "pm") and
    places; or land: a line on the land's own card alone. Every row with a `land` is said on that card too (11c_land.py, "Rules").
    state: the row holds in that state only (a national forest in two), asked at the creek or place; its words name the state, for the land's card.
    not_creek: a pattern of the creeks' names the row itself leaves out. Only an agency's own words go in, with their page and the day they were read;
    no prices (they change), no seasons or limits of fishing (the user, 2026-12-30), and a place no row fits is said nothing of."""
    out, p = [], path or f"{DATA}/access_rules.csv"
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["until"] and r["until"] < datetime.date.today().isoformat():
                    continue
                at = lambda k: float(r[k]) if r[k] else None
                w = dict(permit=r["words"]) if r["kind"] == "permit" else dict(k=r["kind"], t=r["words"], s=r["source"], u=r["url"], d=r["read"], z=r["until"])
                out.append(dict(src=r["source"], name=r["name"], lat=at("lat"), lon=at("lon"), read=r["read"], ask_days=r["ask_days"], url=r["url"], words=r["words"], kind=r["kind"], near=at("near_m") or 200.0,
                                creek=r.get("creek") or None, land=r.get("land") or None, state=r.get("state") or None, not_creek=r.get("not_creek") or None, w=words(**w)))
    return out


def of_land(name, owner, rows):
    """The rows of table() tied to a piece of land of this name and owner (either may be missing)."""
    said = f"{name or ''} @ {owner or ''}".lower()
    return [r for r in rows if r.get("land") and re.search(r["land"], said)]


def holding(L, p):
    """A land_data.js piece's name and owner."""
    s = L["s"]
    at = lambda k: s[p[k]] if isinstance(p.get(k), int) and p[k] < len(s) else ""
    return at("n"), at("o")


def rules_again(L, rows=None):
    """The rules on the land cards of a finished map (land_data.js, 11c_land.py) as data/access_rules.csv has them today: "ru" on each piece and
    their table, in place. What isn't from that file (an order that closes the piece) stays. Returns how many pieces have a rule of the file."""
    rows = [r for r in (table() if rows is None else rows) if r.get("land")]
    ours, old, new, n = {r["url"] for r in rows}, L.get("ru") or [], {}, 0
    for p in L["f"]:
        mine = [] if p.get("x") else [(r["words"], r["src"], r["url"], r["read"]) for r in of_land(*holding(L, p), rows)]
        kept = [tuple(old[i]) for i in p.get("ru") or [] if old[i][2] not in ours]
        n += bool(mine)
        ru = [new.setdefault(r, len(new)) for r in dict.fromkeys(mine + kept)]
        if ru:
            p["ru"] = ru
        else:
            p.pop("ru", None)
    L["ru"] = [list(r) for r in new]
    return n


def _asked(key, what, today):
    """The day `what` was read: today, or its last good copy's where the source failed and that was used."""
    import gzip, netfetch
    if not netfetch.asof(what):
        return today
    with gzip.open(f"{netfetch._dir()}/{key}.json.gz", "rt") as f:
        return json.load(f)["fetched"][:10]


def save(path, states, bb):
    """Everything the agencies of these states say inside bb, to `path`; a source that fails keeps its last good copy, else is left out."""
    import netfetch
    today, sites, closed = datetime.date.today().isoformat(), [], []
    for x in L:
        if x["states"] != "US" and x["states"] not in states:
            continue
        key = re.sub(r"\W+", "_", f"accesswords_{x['src']}_{x['url'].split('/services/')[-1]}").lower()
        try:
            what = f"what {x['src']} says of its access sites ({x['url'].split('/services/')[-1]})"
            rows, day = netfetch.last_good(key, lambda x=x: read_layer(x, bb), what), _asked(key, what, today)
        except Exception as e:
            netfetch.note(f"access words: {x['src']} not read ({netfetch.reason(e)}): its sites keep 02e's few words")
            continue
        sites += [dict(src=x["src"], lon=a, lat=b, name=n, w=w, **({"d": day} if day != today else {})) for a, b, n, p in rows if (w := x["fn"](p))]
        time.sleep(1)
    for src, st, url in PAGES:
        if st not in states:
            continue
        try:
            key, what = re.sub(r"\W+", "_", "accesspage_" + url.rsplit("/", 1)[-1]), f"{src}'s page of closed areas ({url.rsplit('/', 1)[-1]})"
            rows, day = netfetch.last_good(key, lambda u=url: _page(u), what), _asked(key, what, today)
        except Exception as e:
            netfetch.note(f"access words: {url} not read ({netfetch.reason(e)})")
            continue
        closed += [dict(src=src, name=n, county=c, w={**w, "u": url, "d": day}) for n, c, w in ncwrc_page(rows)]
    try:          # the parks' alerts: a trailhead, a launch, a lot named there as closed, whoever's list has the point (accesssites.join(): inside the park)
        import closuresources
        closed += [dict(src="NPS", park=x["park"], name=x["name"], county=None, w=words(k="in", t=x["t"], u=x["u"], d=today, z=x["z"])) for x in closuresources.closed_places(bb, datetime.datetime.now())]
    except Exception as e:
        netfetch.note(f"access words: the parks' alerts not read ({netfetch.reason(e)})")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dict(read=today, sites=sites, closed=closed), f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    print(f"what the agencies say of their access sites: {len(sites)} with words, {sum(s['w'].get('k') == 'in' for s in sites)} closed by their layers, {len(closed)} on pages of closures")
