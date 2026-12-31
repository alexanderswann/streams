"""A copy of a built map in another folder keeps its table of the places water comes in (crossbox._same_key)."""
import ast, os
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "crossbox.py")).read()
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_same_key")
ns = {"os": os}
exec(compile(ast.Module([fn], []), "crossbox.py", "exec"), ns)
same = ns["_same_key"]
a = {"version": 25, "/home/x/Fishing/data/derived/m/box/flowdir.tif": [1.0, 5], "/home/x/Fishing/data/raw/m/_shared/flow/r.gpkg": [2.0, 6]}
b = {"version": 25, "/Users/y/P/local/recv/data/derived/m/box/flowdir.tif": [1.0, 5], "/Users/y/P/local/recv/data/raw/m/_shared/flow/r.gpkg": [2.0, 6]}
assert same(a, dict(a)) and same(a, b), "the same files in another folder"
assert same({**a, "/home/x/Fishing/data/derived/m/box/flowdir.tif": [1.73, 5]}, b), "a time rounded by the copy"
assert not same(a, {**b, "/Users/y/P/local/recv/data/derived/m/box/flowdir.tif": [1.0, 7]}), "another size"
assert not same(a, {**b, "version": 26}), "another version of the rules"
assert not same(a, {**b, "/Users/y/P/local/recv/data/derived/m/box/flowdir.tif": [9.0, 5]}), "a changed file"
assert not same(a, {k: v for k, v in b.items() if not k.endswith("r.gpkg")}), "a missing file"
assert not same(None, b) and not same({}, {}), "no key"
print("ok")
