# The creek card: every line and button, and where it stands

The user said "Yes, build it" to the shorter creek card on December 30, 2026: four short answers first (Trout? Can I fish it? This season?
How far?), everything else one tap away, nothing lost. This is the list of everything the card can show. `tests/test_creek_card.py` builds a
card with every one of them on it and looks for each at its place; a new row in the popup without a line here fails the test.

Places:
- **head**: always in sight, at the top
- **over the answers**: always in sight, between the head and the four rows: what can hurt somebody
- **Trout?**, **Can I fish it?**, **This season?**, **How far?**: behind that row, one tap away; the row itself says it in short
- **under the answers**, **button**, **under the buttons**: always there, in this order below the four rows
- **section: name**: the folded section of that name, one tap away
- **foot**: the last line of the card

## The popup's rows

| Line | From | Place |
|---|---|---|
| Wild score | map_score.js | section: Why it scores |
| Stocked score | map_score.js | section: Stocked water |
| Next stocking | map_score.js | section: Stocked water |
| Notice | map_score.js | section: Stocked water |
| Stocking | map_score.js | section: Stocked water |
| Delayed harvest | map_score.js | section: Stocked water |
| Best time | map_calendar.js | section: Best time |
| Spawning | map_calendar.js | section: Trout |
| Oxygen | map_calendar.js | section: Water |
| Specs | map_specs.js | section: Water |
| Summer flow | map3d.html | section: Water |
| NHD flow | map3d.html | section: Water |
| Water quality | map3d.html | section: Water |
| Sun | map3d.html | section: Water |
| Bedrock | map3d.html | section: Water |
| Drains | map3d.html | section: Water |
| Soil | map3d.html | section: Water |
| Access | map3d.html | section: Getting there |
| Route | map_routes.js | section: Getting there |
| Who can fish here | map_public.js | section: Who can fish here |
| Trout | map3d.html | section: Trout |
| Species | map_filter.js | section: Trout |
| Water class | map3d.html | section: Trout |
| Fish barrier downstream | map3d.html | section: Trout |
| Heat | map3d.html | This season? |
| Fire | map3d.html | Trout? |
| Notes | map3d.html | Can I fish it? |

A row nobody has named here goes to the section "More details".

## The other lines and buttons

| Line | From | Place |
|---|---|---|
| the score's badge | map_shell.js | head |
| the creek's name | map3d.html | head |
| its drainage and river | map3d.html | head |
| what it flows into, where the line above doesn't say it | map_specs.js | head |
| Ahead of so many creeks | map_score.js | head |
| the likeliest kinds of trout | map_kinds.js | head |
| the agency's name of the section | map_facts.js | head |
| high water today, big water, look before you wade | map_today.js | over the answers |
| a dam upstream that people work | 06_map.py, Notes | over the answers |
| a debris-flow hazard after a fire | 06_map.py, Fire | over the answers |
| are trout proven here | map_shell.js proofWords | Trout? |
| water too acid for trout, or on the state's impaired list | map_shell.js | Trout? |
| a built or buried channel, scored down | 06_map.py, Notes | Trout? |
| land closed to entry, closed areas and rules, with their source | map3d.html shutLine | Can I fish it? |
| a fishing closure or permit of this stretch | 06_map.py fr | Can I fish it? |
| whose land it is | map_shell.js landWords | Can I fish it? |
| ask first, stay on the public side, check who owns it | map_shell.js landWords | Can I fish it? |
| the permit or pass its land asks for, with its source | map_places.js permits | Can I fish it? |
| wilderness, critical habitat, other owners, public stream bed | 06_map.py, Notes | Can I fish it? |
| seasons and catch limits aren't on this map | map_shell.js | Can I fish it? |
| the usual for this half-month, the best hours | map_calendar.js | This season? |
| what hatches and what to fish with | map_calendar.js | This season? |
| drive, bike and hike with their minutes and miles | map_shell.js trip | How far? |
| roads closed to cars, gates, private roads on the way | map_places.js wayRoads | How far? |
| a road or area on the way closed by the season | map_places.js wayLines | How far? |
| check the walk in: part of it crosses other land | map_shell.js walkWords | How far? |
| How is it today? and today's numbers | map_today.js | under the answers |
| Save | map_saved.js | button |
| where and why it is saved, once it is | map_saved.js | under the buttons |
| Route | map_shell.js | button |
| Share | map_shell.js | button |
| Profile | map_shell.js | button |
| Similar | map_specs.js | button |
| Directions | map_shell.js goHtml | under the buttons |
| the closed place where the way in starts | map_places.js startLine | under the buttons |
| no creek profile here | map3d.html | under the buttons |
| What you are likely to find | map_kinds.js | section: What you are likely to find |
| the stream type | map_facts.js | section: Water |
| Fish history | map_facts.js | section: Fish history |
| River section | map_facts.js | section: River section |
| Log a trip, ask a landowner | map_triplog.js | section: Log a trip, ask a landowner |
| Something wrong or missing here? | map_report.js | foot |

While the map is coloured by today ("Today" in the colour key), today's numbers stand over the four answers, as they stood over the season's line.

## The rows' words

`scripts/map_rows.js` holds them. A row says nothing that the text behind it doesn't say:
- never "no" where nothing is on record: "No survey here that we know of";
- never "you may fish here": what we know is whose land it is ("Public land.");
- a closure, military land, a fishing rule or a permit comes first; what doesn't fit on two lines is said to be there ("; more");
- no green beside a warning of high water;
- the dot never says more than the word next to it, and "not known" is an empty ring.
