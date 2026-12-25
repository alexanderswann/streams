"""The map pages carry their own area's name from the build (pages.py, config.AREA_TITLE): for each area, in the title
and the heading of the page as it is written, before any data loads; and it is the name 06_map.py's data gives.
    .venv/bin/python tests/test_page_titles.py [area ...]      (default: every area shown with worked-out settings here)
"""
import html, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
ONE = """
import sys; sys.path.insert(0, sys.argv[1])
import pages; from config import AREA_TITLE, AREA_LABEL
pages.write(sys.argv[2], AREA_TITLE); print(AREA_LABEL + "|" + AREA_TITLE)
"""


def shown():
    os.environ.setdefault("AREA", "la")
    sys.path.insert(0, SCRIPTS)
    import config
    return [k for k, v in config.AREAS.items() if not v.get("hidden")
            and os.path.exists(f"{config.ROOT}/data/derived/{k}/_shared/area.json")]


def test_titles(areas):
    assert "title=AREA_TITLE," in open(f"{SCRIPTS}/06_map.py").read()        # the data's own name for the map
    seen = set()
    for a in areas:
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-c", ONE, SCRIPTS, d], env={**os.environ, "AREA": a}, capture_output=True, text=True)
            assert r.returncode == 0, r.stderr[-800:]
            label, title = r.stdout.strip().split("\n")[-1].split("|")
            assert title.endswith(" streams") and title.startswith(re.sub(r"s$", "", label)), (a, label, title)
            for f, mode in (("stream_map_3d.html", "3D"), ("stream_map.html", "2D")):
                h, t = open(f"{d}/{f}").read(), html.escape(title)
                assert re.findall(r"<title>(.*?)</title>", h) == [f"{t} · {mode}"], (a, f, re.findall(r"<title>(.*?)</title>", h))
                assert f'<b id="ttl">{t} · {mode}</b>' in h, (a, f)
                assert "<!--area-->" not in h and ("LA mountain" in h) == (a == "la"), (a, f)
        print(f"{a}: {title} · 3D | {title} · 2D")
        seen.add(title)
    assert len(seen) == len(areas) and areas


if __name__ == "__main__":
    test_titles(sys.argv[1:] or shown())
    print("ok test_titles")
