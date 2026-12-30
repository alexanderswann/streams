"""tools/test_site/deploy.sh: two deploys in a row into the same root with a patch that adds files outside scripts/, text and
binary (data/trout_samples_2001_2012.csv.gz, 2026-12-30: a binary file has no "+++ b/" line in a patch, stayed behind and the
second deploy stopped on "already exists"). Its own functions, on a small repository."""
import os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
sh = open(f"{here}/../tools/test_site/deploy.sh").read()
fn = lambda n: re.search(rf"^{n}\(\) \{{.*?^\}}$", sh, re.M | re.S).group(0)
with tempfile.TemporaryDirectory() as t:
    P, R = f"{t}/repo", f"{t}/root"
    os.makedirs(f"{P}/data"); os.makedirs(R)
    git = lambda *a: subprocess.run(["git", "-C", P, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True).stdout
    git("init", "-q", "-b", "main")
    open(f"{P}/data/old.txt", "w").write("one\n"); open(f"{P}/data/old.bin", "wb").write(b"\0\1old"); open(f"{P}/data/gone.txt", "w").write("x\n")
    git("add", "-A"); git("commit", "-qm", "main")
    git("checkout", "-qb", "work")
    open(f"{P}/data/new.txt", "w").write("two\n"); open(f"{P}/data/new.bin", "wb").write(bytes(range(256)) * 9); open(f"{P}/data/empty.txt", "w").close()
    open(f"{P}/data/old.bin", "wb").write(b"\0\1new"); open(f"{P}/data/old.txt", "a").write("more\n"); os.remove(f"{P}/data/gone.txt")
    git("add", "-A"); git("commit", "-qm", "work")
    open(f"{t}/1.patch", "wb").write(git("diff", "--binary", "--full-index", "main", "work"))
    run = "\n".join([f"P={P} ROOT={R} H={t}", "say() { print -- $1 }; die() { print STOP: $1; exit 1 }", fn("code_list"), fn("clear_old_code"), fn("new_files_clear"),
                     f"export GIT_CEILING_DIRECTORIES={t}", f"clear_old_code main {t}/1.patch", "git -C $P archive main | tar -x -C $ROOT", f"new_files_clear {t}/1.patch",
                     f"(cd $ROOT && git apply --check {t}/1.patch 2>&1 && git apply {t}/1.patch) || die 'does not apply'"])
    def deploy(what):
        r = subprocess.run(["zsh", "-c", run], capture_output=True, text=True)
        assert r.returncode == 0, (what, r.stdout[-400:], r.stderr[-400:])
        assert sorted(f for f in os.listdir(f"{R}/data")) == ["empty.txt", "new.bin", "new.txt", "old.bin", "old.txt"], (what, os.listdir(f"{R}/data"))
        assert open(f"{R}/data/new.bin", "rb").read() == bytes(range(256)) * 9 and open(f"{R}/data/old.bin", "rb").read() == b"\0\1new"
        return r.stdout
    deploy("first"); deploy("second"); deploy("third")
    # a root from before the list of the last deploy's files: what the patch creates and main hasn't goes first
    os.remove(f"{R}/.test_site_code")
    assert "data/new.bin" in deploy("without the list")
print("test_site_patches: ok")
