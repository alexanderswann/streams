# Chapter 93 final rules that DEP's designated-use layer doesn't hold yet (seed)

`ch93_rules.csv`: the 98 stream entries of 56 Pa.B. 4034 (Pennsylvania Bulletin, July 11, 2026; rulemaking 7-583,
"Water Quality Standards; Class A Stream Redesignations"), adopted by the Environmental Quality Board on March 10, 2026
and in force on publication. Each went from CWF, TSF or WWF to High Quality Cold Water Fishes (HQ-CWF). Read
2026-12-25 at
https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-28/974.html
Six more rows are tributaries the rule's text names inside a basin it gives in part (Penns Creek, Saucon Creek).

Why it is here: DEP's Chapter 93 designated-use layer (gis.dep.pa.gov, DesignatedUseStreams_CH93) was last edited on
March 4, 2024 (its own edit dates, asked 2026-12-25). troutdata.py's `_pa_rules()` gives a stream the rule's use only
where it ranks above the layer's, so once DEP's layer holds the rule these rows change nothing.

Columns: rule; date (in force); stream; code (DEP's five-digit stream code: from the Class A Wild Trout stream
evaluation report behind the rule, checked against DEP's stream layer WQDS_StreamsHistoric, field WRDS); county;
drainage_list (the section 93.9 list, a to z); zone (what of the stream the rule covers: its whole basin, or from where
to where); was; now; line (whole: the coded line runs its full length inside the zone; part: only some of it does, or
some of its basin is left out, so the line alone doesn't say which reaches).

A new rule: add its rows with its own `rule`, `date` and `now`.

Licence: facts of a state regulation. The Bulletin's site asks that its pages not be reproduced for profit; none of its
text is kept here beyond stream names and zone limits.
