"""11g_stored.merged: a layer read now replaces what the map had, one that can't be read keeps it, the rest is untouched
(2026-12-23: the laptop has none of the files saved on the Mac's drive, so the Mac adds those layers afterwards)."""
import os, ast, pandas as pd
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11g_stored.py")).read()
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "merged")
ns = {"pd": pd}
exec(compile(ast.Module([fn], []), "merged", "exec"), ns)
old = pd.DataFrame(dict(sid=["a", "b"], keep_n=[1, 2], gone_n=[5, 6], redo_n=[0, 0], redo_what=["", ""]))
man = pd.DataFrame([dict(key=k, features=f, note=n) for k, f, n in
                    (("keep", 3, ""), ("gone", 11, ""), ("redo", 1, ""), ("late", 0, "not read (no copy at x)"),
                     ("big", 15, "layer P: over 400,000 features in the box, read along the reaches; "))])
old["big_n"] = [3, 3]
res = [({}, dict(key="gone", features=0, note="not read (no copy at x)"), ""),
       (dict(redo_n=[7, 8], redo_what=["p", "q"]), dict(key="redo", features=9, note=""), ""),
       (dict(late_n=[1, 1]), dict(key="late", features=2, note=""), ""),
       (dict(new_n=[4, 4]), dict(key="new", features=4, note=""), ""),
       (dict(big_n=[1, 0]), dict(key="big", features=400000, note="layer P: kept to its first 400,000 features (FetchError: not read along the reaches); "), "")]
t, m = ns["merged"](old, man, res, ["new", "keep", "late", "gone", "redo", "big"])
assert t.big_n.tolist() == [3, 3] and m.features[m.key == "big"].item() == 15, "a layer read whole before stays when only its first part is read now"
m = m[m.key != "big"]
assert t.sid.tolist() == ["a", "b"] and t.keep_n.tolist() == [1, 2]
assert t.gone_n.tolist() == [5, 6], "a layer not readable now keeps what it had"
assert t.redo_n.tolist() == [7, 8] and t.redo_what.tolist() == ["p", "q"] and t.late_n.tolist() == [1, 1] and t.new_n.tolist() == [4, 4]
assert not t.columns.duplicated().any()
assert m.key.tolist() == ["new", "keep", "late", "gone", "redo"] and m.features.tolist() == [4, 3, 2, 11, 9]
print("test_stored_merge: ok")
