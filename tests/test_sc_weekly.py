"""South Carolina's weekly stocking table: a note under a water's name is no part of the name (Dec 21, 2026: the Chattooga's
delayed harvest stretch read as "Chattooga RiverThis delayed harvest area was stocked in collaboration with ...")."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import troutdata as T

NOTE = "This delayed harvest area was stocked in collaboration with Georgia Department of Natural Resources."
DH = "Chattooga River (Delayed Harvest)"
cases = {f"{DH}<br>{NOTE}": [DH], DH + NOTE: [DH], f"{DH}<br />\r\n   {NOTE}": [DH], "&nbsp;": [], "": [],
         "Big Eastatoee River, North Saluda River and Middle Saluda River": ["Big Eastatoee River", "North Saluda River", "Middle Saluda River"],
         "Chattooga River, East Fork of the Chattooga River, South Saluda River, Oconee State Park and Tall Pines WMA Pond":
             ["Chattooga River", "East Fork of the Chattooga River", "South Saluda River", "Tall Pines WMA Pond"],
         "Devil&#39;s Fork/Howard Creek (Delayed Harvest) and Cheohee Creek/Piedmont Tree Nursery (Delayed Harvest)":
             ["Devil's Fork/Howard Creek (Delayed Harvest)", "Cheohee Creek/Piedmont Tree Nursery (Delayed Harvest)"],
         "Chauga River and<br>Brasstown Creek": ["Chauga River", "Brasstown Creek"],
         "Chauga River,\r\n     Brasstown\r\n   Creek": ["Chauga River", "Brasstown Creek"],
         f"{DH}<br>{NOTE}<br>Chauga River": [DH, "Chauga River"]}
for cell, want in cases.items():
    got = T._sc_places(cell)
    assert got == want, (cell, got, want)
assert T._sc_name(DH) == "Chattooga River" and T._sc_name("East Fork of the Chattooga River") == "East Fork Chattooga River"
assert T._sc_name("Little Canebrake (Upper Eastatoee River)") == "Little Canebrake"
print("ok")
