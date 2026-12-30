"""pagecheck.py: a failed load from another host, which MapLibre writes to the console as an error, is the network's and not the page's; everything
else on the console stays the page's error. python tests/test_pagecheck.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "test_site"))
from pagecheck import outside  # noqa: E402

OWN = "127.0.0.1:18893"
AT = "\n    at http://127.0.0.1:18893/streams-test/lib/maplibre-gl-5.24.1/maplibre-gl.js:42:1"
TILE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/10/276/405.png"
net = [f"pt: AJAXError: Internal Server Error (500): {TILE}{AT}", f"AJAXError: Failed to fetch (0): {TILE}", f"Error: AJAXError: Not Found (404): {TILE}{AT}{AT}"]
page = [f"pt: AJAXError: Not Found (404): http://{OWN}/streams-test/smokies/map.pmtiles{AT}",       # a file of the site's own
        "TypeError: Cannot read properties of undefined (reading 'x')" + AT,                         # a fault in the page's code
        f"TypeError: no height\npt: AJAXError: Internal Server Error (500): {TILE}{AT}",             # a fault beside a failed load
        f"pt: AJAXError: Internal Server Error (500): {TILE} TypeError: x is not a function{AT}",
        f"could not draw {TILE}", "", "AJAXError: Bad (500): "]
for s in net:
    assert outside(s, OWN), s
for s in page:
    assert not outside(s, OWN), s
print(f"ok: {len(net)} failed loads of other hosts told from {len(page)} errors of the page")
