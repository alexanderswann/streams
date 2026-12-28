#!/usr/bin/env python3
"""2026-12-25: a survey row without a creek's name has no name, not "nan" (3,440 records of or_cascades' map said "ODFW
survey record 2017, nan").   .venv/bin/python tests/test_survey_water_text.py"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import surveyfiles as sf

assert [sf._text(v) for v in (None, np.nan, pd.NA, pd.NaT, "", " ", "nan", "Null", "Tanner Creek", 12)] == [""] * 8 + ["Tanner Creek", "12"]
t = pd.DataFrame(dict(la=[45.0, 45.1, 45.2], lo=[-122.0, -122.1, -122.2], yr=[2017, 2017, 2018], sp=["Rainbow trout"] * 3,
                      w=["Tanner Creek", np.nan, None]))
sf._table = lambda s, b: t.copy()
r = sf.samples(dict(key="x", type="csv", lat_field="la", lon_field="lo", year_field="yr", species_field="sp", water_field="w"),
               (-123, 44, -121, 46))
assert len(r) == 3 and sorted(r.water) == ["", "", "Tanner Creek"], r
print("test_survey_water_text: ok")
