"""The satellite button on a phone (map_shell.js): one tap to the picture, one back to the background that was on."""
import os
SHELL = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_shell.js"), encoding="utf-8").read()
# the satellite button works the page's own switch, so that Map layers, the link and the saved view follow
assert 'find(r => r.value === "sat")' in SHELL and "sat).click(); look();" in SHELL
print("test_satellite_button: ok")
