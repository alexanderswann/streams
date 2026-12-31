#!/usr/bin/env python3
"""Shenandoah NP's insect samples (benthic_files.shen): a visit is one sample, netted and reared adults are left out, pupae are marked (2026-12-30)."""
import os, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import benthic_files as F

V = "2016-04-18_A_1F002"
T = {"W_AISampling_data": ["SiteVisit_ID,REPLICATE,TAXON_CODE", f"{V},QT1,A", f"{V},QL,B", f"{V},QT2,A", f"{V},5,C", f"{V},6,C", "2017-05-01_A_9,QT1,A"],
     "R_SiteVisits": ["SiteVisit_ID,sDate,SITEID", f"{V},4/18/2016 0:00:00,1F002", "2017-05-01_A_9,5/1/2017 0:00:00,nowhere"],
     "W_AIzdd_Taxa": ["TAXON_CODE,Taxa_Name", "A,Epeorus sp.", "B,Baetidae", "C,Ephemera guttulata"],
     "R_zdd_Sites": ["SiteID,UTMX_E,UTMY_N", "1F002,741000,4303000", "unplaced,,"],
     "W_AI_Taxadata": ["SiteVisit_ID,TAXON_NAME,PUPAE", f"{V},Rhyacophila sp.,2", f"{V},Epeorus sp.,"]}
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "shen.zip")
    with zipfile.ZipFile(p, "w") as z:
        for n, r in T.items():
            z.writestr(f"x/SHEN_FISH_AQIN__{n}.txt", "\n".join(r) + "\n")
    out = list(next(x for x in F.DATASETS if x.key == "shen").read({"shen.zip": p}))
assert len(out) == 1, "a visit to a site without a place says nothing"
lon, lat, day, taxa, full = out[0]
assert -78.3 < lon < -78.1 and 38.8 < lat < 38.9 and full and (day.year, day.month, day.day) == (2016, 4, 18)
assert set(taxa) == {("Heptageniidae", "Epeorus", False), ("Baetidae", None, False), ("Rhyacophilidae", "Rhyacophila", True)}, taxa
# the Salmonfly Project's sites, from the table in the repo
o = list(next(x for x in F.DATASETS if x.key == "sfp").read({}))
assert len(o) == 15 and not any(x[4] for x in o), "found is said, missing is not"
big = [x for x in o if ("Pteronarcyidae", "Pteronarcys", False) in x[3]]
assert len(big) == 6 and all(-111.6 < x[0] < -110.4 and 43.1 < x[1] < 44 for x in o), "the giant salmonfly: Moose and Pritchard on the Snake, four sites down the Teton"
assert ("Hydropsychidae", None, False) in o[0][3]
print("test_shen_insects: ok")
