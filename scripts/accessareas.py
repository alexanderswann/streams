"""Land the public may use beyond PAD-US, for 11c_land.py: the agencies' own layers of their fishing and wildlife
lands, the access easements of the MAPLand Act, and the states' programs that open private land to the public
(walk-in and access leases), as holdings in PAD-US's own fields (the user's "everything" rule, 2026-12-10; inventory
gaps #13 and #19, ledger access-closures/ledger.csv in the overview's notes).

Each entry of SOURCES is one ArcGIS polygon layer: the states it serves ("US": every map), its filter, and a function
of a feature's attributes (a dict) giving its PAD-US fields, or None to leave it out:
  FeatClass  "Fee" (the agency owns it) or "Easement" (the land's owner keeps it; the agency or the public holds a
             right on it: an access easement, a walk-in or access lease)
  Own_Type, Mang_Type, Own_Name, Mang_Name   PAD-US's codes (FED, STAT, LOC, NGO, PVT; USFS, NPS, SFW ...)
  Loc_Own, Loc_Mang, Unit_Nm, EsmtHldr, EHoldTyp   the names it shows
  Pub_Access "OA" open, "RA" open with rules (a permit, a season, on foot), "UK" not said
  Des_Tp     PAD-US's designation code when one fits, else None
11c_land.py adds them to PAD-US's holdings; where they overlap, its own rule decides (the most public first, fee before
easement, then the named, then the smaller), so a holding PAD-US already has keeps PAD-US's words unless the agency's
own layer is the smaller, more exact one. A layer that can't be read is its last good copy, else left out with a note.
"""
import re
import numpy as np, shapely


def _s(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    v = re.sub(r"\s+", " ", str(v)).strip()
    return v or None


def _unit(v, leased=False):
    """A property's name, None where the layer's word is that it has none ("No official SCDNR property name", "Unnamed WMA") and, on leased
    land, where the name is its owner's (a family's trust, a bank, a firm)"""
    v = _s(v)
    return None if v is None or re.match(r"(?i)(no|not) .*\bnamed?\b|unnamed\b|unknown$|n/?a$|none$", v) or (
        leased and re.search(r"(?i)\b(trust|bank|family|estate|heirs|llc|l\.?p|inc|corp|company)\b", v)) else v


def _y(v):
    return bool(_s(v)) and bool(re.match(r"(?i)^(y|yes|true|1|open|public)$", _s(v)))


def H(feat, own, owner, unit, access="OA", mang=None, manager=None, holder=None, htype=None, des=None, own_code=None,
      mang_code=None, says=True, deal=None, right=None):
    """One holding's PAD-US fields. says: the layer itself speaks of the public's access (its field, or what it is a list of), so 11c_land.py
    hears it beside other records of the same ground; False where the access here is only what such land usually is. deal: an agreement by
    which the owner lets the public on, in words: no easement, and the agency neither owns nor holds the land. access "H": to hunters only.
    right: what an easement is in words, where no designation code says it ("a right of way")."""
    return dict(says=int(says), deal=deal, right=right, FeatClass=feat, Own_Type=own, Own_Name=own_code or ("PVT" if own == "PVT" else None), Loc_Own=owner,
                Mang_Type=mang or own, Mang_Name=mang_code, Loc_Mang=manager, Unit_Nm=unit, Pub_Access=access,
                EsmtHldr=holder, EHoldTyp=htype, Des_Tp=des, State_Nm=None)


def S(key, state, url, fields, fn, where="1=1", width=None):
    """width: for a layer of lines (an easement along a road or trail), the strip's width in metres, or a function of
    the feature's attributes giving it."""
    return dict(key=key, state=state, url=url, fields=fields, fn=fn, where=where, width=width)


def _kind(v):
    """An easement's kind as its layer names it, in a sentence: "Fishing Easements" -> "a fishing easement"."""
    v = (_s(v) or "").lower()
    return re.sub(r"s$", "", f"{'an' if v[0] in 'aeiou' else 'a'} {v}") if re.fullmatch(r"[a-z ]*easements?", v) else None


def _mapland(agency, code):
    def fn(r):
        rs = _s(r.get("RESTRICTIONS")) or _s(r.get("restrictions")) or ""
        adm = re.search(r"(?i)administrative|no public|agency use only", rs)
        return H("Easement", "PVT", None, _s(r.get("FEATURE_NAME")) or _s(r.get("feature_name")) or f"{agency} access easement",
                 access="UK" if adm else "OA", holder=agency, htype="FED", mang="FED", mang_code=code,
                 right="an easement for the agency's own use" if adm else "an access easement")
    return fn


SOURCES = [
    # ---- federal ----
    S("USFS MAPLand easements", "US", "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_MAPLandEasement_01/MapServer/0",
      "feature_name,restrictions", _mapland("U.S. Forest Service", "USFS")),
    S("NPS MAPLand easements", "US", "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/MAPLand_AccessEasement_py_NPS/FeatureServer/0",
      "FEATURE_NAME,RESTRICTIONS", _mapland("National Park Service", "NPS")),
    S("Reclamation MAPLand easements", "US", "https://services1.arcgis.com/ixD30sld6F8MQ7V5/arcgis/rest/services/MAPLand_Act_Easement_Areas/FeatureServer/0",
      "FEATURE_NAME,RESTRICTIONS", _mapland("Bureau of Reclamation", "BOR")),
    S("BLM MAPLand easement lines", "US", "https://gis.blm.gov/natlprograms/rest/services/recreation/BLM_Natl_MapLand/MapServer/0",
      "FEATURE_NAME,RESTRICTIONS", _mapland("Bureau of Land Management", "BLM"), width=20),
    # left out (2026-12-10 test): BLM's PLAD lines repeat its MAPLand lines (156 of 156 on or_cascades); the Forest
    # Service's rights-of-way are its own road rights across private land, not the public's access (1,246 strips there)
    S("TVA dispersed recreation lands", "US", "https://services.arcgis.com/w8auYAijfGK1Mydj/ArcGIS/rest/services/Dispersed_Recreation_Areas/FeatureServer/0",
      "RESERVOIR,REC_TYPE,RESTRICTED",
      lambda r: H("Fee", "FED", "Tennessee Valley Authority", f"{_s(r.get('RESERVOIR')) or 'TVA'} dispersed recreation land",
                  own_code="TVA")),            # RESTRICTED says only hunting and camping rules: open to fishing
    # ---- states ----
    S("BLM Wyoming public land access", "WY", "https://gis.blm.gov/wyarcgis/rest/services/Lands/BLM_WY_PublicLandAccessData_Polygon_HUB/FeatureServer/0",
      "SN_FULL,PRPRTY_INTRST_TYPE,ACS_RGHTS_TYPE",
      lambda r: H("Easement", "PVT", None, "BLM public access easement", holder="Bureau of Land Management", htype="FED",
                  mang="FED", mang_code="BLM", right="an access easement") if _s(r.get("ACS_RGHTS_TYPE")) == "Public" else None),
    S("BLM Oregon easements", "OR", "https://services1.arcgis.com/KbxwQRRfWyEYLgp4/arcgis/rest/services/BLM_OR_Easements_and_Rights_of_Way_Polygon_Hub/FeatureServer/1",
      "ESMTROW_NM,ESMTROW_TP,ACCESS_ESMTROW,RGT_HOLDER",
      # only a right that BLM holds on somebody else's land and that lets the public pass. The rest says nothing to a visitor: RROW and RWP are
      # logging companies' and BLM's right-of-way agreements for their own trucks (8,300 of 9,700 records; until 2026-12-30 the card called
      # that land "under a conservation easement"), and a private holder's (PVI) right of way is over BLM's land
      lambda r: H("Easement", "PVT", None, _s(r.get("ESMTROW_NM")) or "BLM easement",
                  access={"PUBLIC": "OA"}.get(_s(r.get("ACCESS_ESMTROW")), "RA"),
                  holder="Bureau of Land Management", htype="FED", mang="FED", mang_code="BLM",
                  right={"ESMT": "an access easement", "CNSC": "a conservation easement"}.get(_s(r.get("ESMTROW_TP")), "a right of way"))
      if _s(r.get("RGT_HOLDER")) == "BL" and _s(r.get("ESMTROW_TP")) not in ("RROW", "RWP") and _s(r.get("ACCESS_ESMTROW")) in ("PUBLIC", "MIXED") else None,
      where="RGT_HOLDER='BL' AND ESMTROW_TP NOT IN ('RROW','RWP') AND ACCESS_ESMTROW IN ('PUBLIC','MIXED')"),
    S("CDFW lands", "CA", "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds3092_fpu/FeatureServer/0",
      "Name,PROP_TYPE,ACCESS,CDFW_OWN",
      # CDFW_OWN "No": a conservation easement on somebody else's land, most of them closed (387 of 525). Until 2026-12-30 they were
      # filed as the state's own, and 34 sq mi of private land were drawn as public land, open to the public
      lambda r: H(*(("Fee", "STAT", "California Department of Fish and Wildlife") if _s(r.get("CDFW_OWN")) == "Yes" else ("Easement", "PVT", None)),
                  _s(r.get("Name")), access="XA" if re.search(r"(?i)closed|no public", _s(r.get("ACCESS")) or "") else
                  "OA" if re.search(r"(?i)open", _s(r.get("ACCESS")) or "") else "RA",
                  **(dict(own_code="SFW") if _s(r.get("CDFW_OWN")) == "Yes" else
                     dict(mang="STAT", mang_code="SFW", holder="California Department of Fish and Wildlife", htype="STAT", des="CONE")))),
    S("CT areas open for hunting", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/Connecticut_Open_for_Hunting_New_Schema/FeatureServer/0",
      "HuntAName,Property_Type,Hunt_Class",
      # Property_Type: private land open by agreement (Private, Permit-Required, Co-op) is an access right DEEP holds;
      # federal, water-utility and flood-control land is its owner's (PAD-US names them); the rest is the state's
      lambda r: (H("Easement", "PVT", None, _s(r.get("HuntAName")), access="H", deal="Open to hunters with a permit, on Connecticut DEEP's "
                   "list of hunting areas") if re.search(r"(?i)private|permit|co-op", _s(r.get("Property_Type")) or "")
                 else None if re.search(r"(?i)federal|MDC|flood", _s(r.get("Property_Type")) or "")
                 # (a list of hunting areas: that the state's own land is open to all is DEEP's property layer's to say, land_sources.csv)
                 else H("Fee", "STAT", "Connecticut Department of Energy and Environmental Protection", _s(r.get("HuntAName")), says=False))),
    S("CT DEEP encumbrances", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/DEEP_LAND_REGISTRY_ENCUMBRANCES_AGOLHost/FeatureServer/0",
      "Name,Type,GRANTEE,Public_Acc",
      lambda r: H("Easement", "PVT", None, _s(r.get("Name")),
                  access={"Public Access": "OA", "Limited Public Access": "RA"}.get(_s(r.get("Public_Acc")), "UK"),
                  holder=_s(r.get("GRANTEE")) or "Connecticut DEEP", htype="STAT", mang="STAT")),
    S("Georgia VPA leases", "GA", "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Active_Leases_Public_View/FeatureServer/0",
      "Type,WMA,Tract",
      lambda r: H("Easement", "PVT", None, _s(r.get("WMA")) or _s(r.get("Tract")) or "Public access lease", access="RA",
                  deal="Leased by Georgia DNR for the public's use, as a wildlife management area is")),
    S("Lake Lanier hunting zones", "GA", "https://services2.arcgis.com/sdTb0lsRURdKFejG/arcgis/rest/services/BufordDam_Hunting_public_view/FeatureServer/3",
      "CompartmentName,Access,Status",
      lambda r: H("Fee", "FED", "U.S. Army Corps of Engineers", _s(r.get("CompartmentName")) or "Lake Lanier public land",
                  access="RA", own_code="USACE", says=False)),
    S("IDFG Access Yes!", "ID", "https://gisportal-idfg.idaho.gov/hosting/rest/services/Hosted/Access_Yes_2026_public/FeatureServer/0",
      "generalarea,fishing,publishstatus,accessbegin,accessend",
      lambda r: H("Easement", "PVT", None, f"Access Yes! {_s(r.get('generalarea')) or ''}".strip(), access="RA" if str(_s(r.get("fishing"))) in ("1", "1.0", "Yes") else "H",
                  deal="Open to the public by its owner's agreement with Idaho Fish and Game (Access Yes!)" if str(_s(r.get("fishing"))) in ("1", "1.0", "Yes")
                  else "Open to hunters by its owner's agreement with Idaho Fish and Game (Access Yes!)")),
    S("IDL public access lands", "ID", "https://services2.arcgis.com/1cvrwLhZRFh3okEF/arcgis/rest/services/IDL_Public_Access/FeatureServer/0",
      "Access",
      lambda r: H("Fee", "STAT", "Idaho Department of Lands", "State endowment land",
                  access="OA" if _s(r.get("Access")) == "Yes" else "XA")),      # "No": no legal way in
    S("ODFW wildlife areas and A&H", "OR", "https://nrimp.dfw.state.or.us/arcgis/rest/services/ORHAM/ODFW_Wildlife_Areas/FeatureServer/0",
      "AreaName,TractName,LandTypeID,OpenAccess",
      lambda r: H("Fee", "STAT", "Oregon Department of Fish and Wildlife", _s(r.get("AreaName")),
                  access={"1": "OA", "2": "RA"}.get(str(r.get("OpenAccess") or "").split(".")[0], "UK"), own_code="SFW")),
    S("PFBC properties", "PA", "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/PFBC_Properties/MapServer/1",
      "PropertyName,LandRights,PrimaryWaterName,PrimaryUse",
      # LandRights: "Fee Title" and "Condemnation" are the Commission's land; easements and agreements are rights on
      # someone else's, open to the public where they are for fishing, boating or access
      lambda r: (H("Fee", "STAT", "Pennsylvania Fish and Boat Commission", _s(r.get("PropertyName")), own_code="SFW")
                 if re.search(r"(?i)fee|condemn", _s(r.get("LandRights")) or "") else
                 H("Easement", "PVT", None, _s(r.get("PropertyName")), holder="Pennsylvania Fish and Boat Commission",
                   htype="STAT", mang="STAT", right=_kind(r.get("LandRights")),
                   access="OA" if re.search(r"(?i)fish|boat|access", _s(r.get("LandRights")) or "") else "UK"))),
    S("PGC cooperative areas", "PA", "https://services1.arcgis.com/k8yxvICm95iIFicb/arcgis/rest/services/Cooperative_Wildlife_Management_Areas/FeatureServer/300",
      "cwma_name,cwma_status,cooperator",
      lambda r: H("Easement", "PVT", None, _s(r.get("cwma_name")) or "Cooperative wildlife management area", access="H",
                  deal="Open to hunters by its owner's agreement with the Pennsylvania Game Commission (a cooperative area)")
      if _s(r.get("cwma_status")) == "Active" else None),
    S("NC game lands", "NC", "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/gamelands_detail/FeatureServer/22",
      "GML_HAB,GML_OWN,GML_STATUS",
      # GML_STATUS is whose land it is: the Commission's own, another public owner's, or a private owner's (a power company, a land trust, a
      # family: no name here) who lets the Commission run it as a game land. Federal land is PAD-US's to say. A game land is public ground, for
      # hunting, trapping, inland fishing and the rest (its "Permit-only" is the hunt's: DuPont State Forest, open to all, is one)
      lambda r: (H("Fee", "STAT", "North Carolina Wildlife Resources Commission", f"{_s(r.get('GML_HAB'))} Game Land", access="OA", own_code="SFW")
                 if _s(r.get("GML_STATUS")) == "OWN" else
                 H("Fee", "STAT" if _s(r.get("GML_STATUS")) == "STATE" else "LOC", _s(r.get("GML_OWN")), f"{_s(r.get('GML_HAB'))} Game Land", access="OA",
                   manager="North Carolina Wildlife Resources Commission", mang="STAT", mang_code="SFW") if _s(r.get("GML_STATUS")) in ("STATE", "LOCGOV") else
                 H("Easement", "PVT", None, f"{_s(r.get('GML_HAB'))} Game Land", access="RA",
                   deal="Open to the public by its owner's agreement with the NC Wildlife Resources Commission (a game land)")),
      where="GML_TYPE='Game Land' AND GML_HAB IS NOT NULL AND GML_STATUS IN ('OWN','STATE','LOCGOV','PRV')"),
    S("NC Wildlife Commission land", "NC", "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/NCWRC_Owned_Lands_(Public_View)/FeatureServer/0",
      "Tract,Type",
      # Type: 207 a conservation area, 208 a conservation easement, 401 a boating access area, 402 a public fishing area, 501 to 504 depots,
      # hatcheries and offices (the game lands, 100 to 210, are the layer above)
      lambda r: (lambda t: H("Easement", "PVT", None, _s(r.get("Tract")), access="UK", holder="NC Wildlife Resources Commission", htype="STAT", mang="STAT", des="CONE")
                 if t == "208" else H("Fee", "STAT", "North Carolina Wildlife Resources Commission", _s(r.get("Tract")), own_code="SFW",
                                      access="OA" if t in ("401", "402") else "UK", says=t in ("401", "402")))(str(r.get("Type")).split(".")[0]),
      where="Type IN (207,208,401,402,501,502,503,504) AND Owner LIKE '%Wildlife%'"),
    S("SCDNR public lands", "SC", "https://services.arcgis.com/acgZYxoN5Oj8pDLa/arcgis/rest/services/DEV_-_SCDNR_Public_Lands_Viewer/FeatureServer/3",
      "PropertyName,PropertyOwner,PropertyType,PublicAccess",
      # "Own": DNR's land; "Leas": somebody else's, which DNR leases for the public's use (a power company's, a land trust's, a family's: no name
      # here). Land it leases of the state or the federal government is PAD-US's to say
      lambda r: (H("Fee", "STAT", "South Carolina Department of Natural Resources", _unit(r.get("PropertyName")), own_code="SFW",
                   access={"Open": "OA", "Closed": "XA"}.get(_s(r.get("PublicAccess")), "RA"))
                 if _s(r.get("PropertyType")) == "Own" else None if _s(r.get("PropertyType")) != "Leas" or
                 re.search(r"(?i)^U\.?S\.? |forestry|forest service|PRT|department|clemson|commission", _s(r.get("PropertyOwner")) or "US ") else
                 H("Easement", "PVT", None, _unit(r.get("PropertyName"), leased=True), access="RA", deal="Leased by South Carolina DNR for the public's use, as a wildlife management area is"))),
    S("SCDNR heritage preserves", "SC", "https://services.arcgis.com/acgZYxoN5Oj8pDLa/arcgis/rest/services/HeritagePreserves/FeatureServer/0",
      "NAME,HPtype",
      lambda r: H("Fee", "STAT", "South Carolina DNR", _s(r.get("NAME")), access="RA", own_code="SFW", says=False)),
    S("Tennessee recreation areas", "TN", "https://services1.arcgis.com/YuVBSS7Y1of2Qud1/arcgis/rest/services/Tennessee_Statewide_Recreation_Areas_Public/FeatureServer/0",
      "Name,Managing_Entity_Name,Managing_Entity_Level",
      lambda r: H("Fee", "STAT" if re.search(r"(?i)state", _s(r.get("Managing_Entity_Level")) or "") else
                  "FED" if re.search(r"(?i)federal", _s(r.get("Managing_Entity_Level")) or "") else "LOC",
                  _s(r.get("Managing_Entity_Name")), _s(r.get("Name")))),
    S("Vermont ANR lands", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/21",
      "ANRUnit,ANRUnitType,SOVInterest,ANRDept",
      lambda r: (H("Easement", "PVT", None, _s(r.get("ANRUnit")), access="UK", holder="State of Vermont (ANR)",
                   htype="STAT", mang="STAT") if _s(r.get("SOVInterest")) == "Easement"
                 else H("Fee", "STAT", "Vermont Agency of Natural Resources", _s(r.get("ANRUnit")), says=False)
                 if _s(r.get("SOVInterest")) == "Fee" else None)),         # the codes: Fee, Easement, ROW ...
    S("Vermont river corridor easements", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/Open_Data/OPENDATA_ANR_CADASTRAL_SP_NOCACHE_v2/MapServer/40",
      "NAME,SOVInterest",
      lambda r: H("Easement", "PVT", None, _s(r.get("NAME")) or "River corridor easement", access="UK",
                  holder="State of Vermont", htype="STAT", mang="STAT", right="a river corridor easement")),
    S("WDFW wildlife areas", "WA", "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/WP_RealEstate/WildlifeAreas/FeatureServer/0",
      "WildlifeAreaName,WildlifeAreaUnitName",
      lambda r: H("Fee", "STAT", "Washington Department of Fish and Wildlife",
                  _s(r.get("WildlifeAreaUnitName")) or _s(r.get("WildlifeAreaName")), own_code="SFW")),
    S("WDFW water and wildlife access", "WA", "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/WDFWPlaces_WLA/MapServer/0",
      "WLA_Name,WLAU_Name,AccessTypeDescription",
      lambda r: H("Fee", "STAT", "Washington Department of Fish and Wildlife", _s(r.get("WLAU_Name")) or _s(r.get("WLA_Name")),
                  access="OA" if _s(r.get("AccessTypeDescription")) == "Open" else
                  "XA" if re.search(r"(?i)closed", _s(r.get("AccessTypeDescription")) or "") else "RA",
                  own_code="SFW")),
    S("WVDNR fishing access lands", "WV", "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/PASPropertyBoundaries/FeatureServer/0",
      "Name,Ownership,Waterbody",
      # Ownership is the land's owner (DNR, a utility, a town, a person): DNR's own land is its holding; anyone else's
      # is a public fishing site by DNR's agreement, shown without the owner's name (the privacy rule)
      lambda r: (H("Fee", "STAT", "West Virginia DNR", _s(r.get("Name")), own_code="SFW")
                 if re.search(r"(?i)\bDNR\b|division of natural|state of w", _s(r.get("Ownership")) or "")
                 and not re.search(r"(?i)/DNR", _s(r.get("Ownership")) or "") else
                 H("Easement", "PVT", None, _s(r.get("Name")), deal="A public fishing site by its owner's agreement with West Virginia DNR"))),
    S("WGFD access easements", "WY", "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/PAA_Easements/FeatureServer/0",
      "PAA_Name,Type,Width,PublicView",
      lambda r: H("Easement", "PVT", None, f"{_s(r.get('PAA_Name')) or 'Public'} access easement ({(_s(r.get('Type')) or 'access').lower()})",
                  holder="Wyoming Game and Fish", htype="STAT", mang="STAT", right="an access easement")
      if _s(r.get("PublicView")) == "Public" and not re.match(r"(?i)administrative", _s(r.get("Type")) or "") else None,
      width=lambda r: max(float(r.get("Width") or 0) * 0.3048, 10.0)),
    S("WGFD public access areas", "WY", "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/PAA_Boundaries/FeatureServer/1",
      "PAA_Name,PublicView",
      lambda r: H("Easement", "PVT", None, f"{_s(r.get('PAA_Name'))} Public Access Area" if _s(r.get("PAA_Name")) else
                  "Public Access Area", deal="A Public Access Area of Wyoming Game and Fish, by its owner's agreement")
      if _s(r.get("PublicView")) == "Public" else None),
]


def holdings(states, read):
    """The SOURCES' holdings for `states` (and the federal ones), as one GeoDataFrame of PAD-US's fields. `read(url,
    fields, what, where)` is 11c_land.py's arcgis(): the features in the map's boxes, in its CRS."""
    import pandas as pd, geopandas as gpd
    parts = []
    for s in SOURCES:
        if s["state"] != "US" and s["state"] not in states:
            continue
        try:
            g = read(s["url"], s["fields"], s["key"], s["where"])
        except Exception as ex:          # a layer never read: left out with a note, not the step
            print(f"  NOTE land source unavailable: {s['key']} ({str(ex)[:80]})")
            continue
        if not len(g):
            continue
        recs = g.drop(columns="geometry").to_dict("records")
        rows = [s["fn"](r) for r in recs]
        keep = [i for i, x in enumerate(rows) if x]
        if not keep:
            continue
        geom = g.geometry.values[keep]
        if s["width"] is not None:       # an easement line: the strip along it (the map's CRS is in metres)
            w = [s["width"](recs[i]) if callable(s["width"]) else s["width"] for i in keep]
            geom = shapely.buffer(geom, np.asarray(w, float) / 2, cap_style="flat")
        d = gpd.GeoDataFrame([rows[i] for i in keep], geometry=geom, crs=g.crs).assign(src=s["key"])
        print(f"  land: {s['key']} {len(d)} holdings")
        parts.append(d)
    if not parts:
        return None
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=parts[0].crs)
