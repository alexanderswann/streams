"""data/raw/_national is shared by all maps, and on the laptop its files are read-only links into one store: a step writes a new
file and puts it in the old one's place (os.replace), never into the file itself. Oregon Cascades lost all of Washington's
stocking on 2026-12-29 to one to_csv straight into such a file: the whole reader failed with it."""
import glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INTO = re.compile(r"""(?:to_csv|to_parquet|to_file|np\.savez\w*|open)\(\s*(?:os\.path\.join\(\s*NATIONAL\s*,\s*f?["'][^"']+["']\s*\)|f["']\{NATIONAL\}/[^"']+["'])(?P<rest>[^)\n]*)""")


def straight(text):
    """The writes of a script straight into a file of _national (one to a name ending in .part or .tmp is the right way)."""
    return [m.group(0) for m in INTO.finditer(text) if not re.search(r"\.(part|tmp)", m.group(0))
            and (not m.group(0).startswith("open") or re.search(r"""["'][wax]""", m.group("rest")))]


assert straight('d.to_csv(os.path.join(NATIONAL, "a.csv.gz"), index=False)') and straight('with open(f"{NATIONAL}/a.json", "w") as f:')
assert not straight('d.to_csv(p + ".part")') and not straight('open(os.path.join(NATIONAL, "a.json"))') and not straight('open(f"{NATIONAL}/a.json.tmp", "w")')
bad = {os.path.basename(p): w for p in sorted(glob.glob(os.path.join(ROOT, "scripts", "*.py"))) if (w := straight(open(p, encoding="utf-8").read()))}
assert not bad, bad
print("test_national_writes: OK")
