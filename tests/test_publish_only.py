"""publish_site.sh PUBLISH_ONLY: the named maps change, every other map's folder is the live one byte for byte, the site's
own files (index.html, lib/) still go, a map never published stays off, and a name without a map stops the publish."""
import os, re, subprocess, tempfile
here = os.path.dirname(os.path.abspath(__file__))
sh = open(os.path.join(here, "..", "scripts", "publish_site.sh")).read()
part = re.search(r"# >>> only the named maps.*?\n(.*?)# <<<", sh, re.S).group(1)


def run(only):
    with tempfile.TemporaryDirectory() as t:
        git = lambda *a, cwd=f"{t}/site": subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                                                         check=True, capture_output=True, text=True).stdout
        def put(rel, text):
            os.makedirs(os.path.dirname(f"{t}/site/docs/{rel}"), exist_ok=True)
            open(f"{t}/site/docs/{rel}", "w").write(text)
        os.makedirs(f"{t}/site"); git("init", "-q", "-b", "gh-pages")
        for rel in ("index.html", "lib/load.js", "a/map.html", "a/build_stamp.json", "a/old.js", "b/map.html"):
            put(rel, "live")
        git("add", "-A"); git("commit", "-q", "-m", "live"); git("update-ref", "refs/remotes/origin/gh-pages", "HEAD")
        for rel in ("index.html", "lib/load.js", "a/map.html", "a/build_stamp.json", "b/map.html", "c/map.html"):
            put(rel, "new")
        os.remove(f"{t}/site/docs/a/old.js")
        r = subprocess.run(["zsh", "-c", f"SITE=site; DEST=$SITE/docs\n{part}\ngit -C $SITE add -A docs"], cwd=t, text=True,
                           capture_output=True, env={**os.environ, "PUBLISH_ONLY": only})
        return r.returncode, r.stdout, set(git("diff", "--cached", "--name-only", "origin/gh-pages").split())


site = {"docs/index.html", "docs/lib/load.js"}
rc, said, changed = run("b")
assert rc == 0 and changed == site | {"docs/b/map.html"}, (rc, said, changed)
assert "c is not on the live site yet" in said
rc, said, changed = run("a b")
assert changed == site | {"docs/a/map.html", "docs/a/build_stamp.json", "docs/a/old.js", "docs/b/map.html"}, changed
rc, said, changed = run("")
assert "docs/c/map.html" in changed and "docs/a/old.js" in changed, "without it, every map goes, as before"
assert run("nowhere")[0] == 1
print("ok")
