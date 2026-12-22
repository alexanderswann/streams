"""No script may hand GDAL or rasterio a URL on a host that refuses Claude's agents: GDAL downloads by itself, past
netfetch's refusal (netfetch.check_refused).

    python3 audit/scripts/gdal_hosts_check.py [scripts dir]        # exit 1 and one line per finding

Static: it follows the URLs written in the code (literals, f-strings, "+", names and module.names assigned from them)
into a "/vsicurl" string or a GDAL / rasterio / pyogrio / geopandas read. A URL that only arrives at run time (from a
tile index or a data file) is not seen. The hosts: inventory_merge.CLAUDE_BLOCKED and EXTRA."""
import ast, glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inventory_merge

EXTRA = {"vtfishandwildlife.com", "www.vtfishandwildlife.com"}
HOSTS = sorted(inventory_merge.CLAUDE_BLOCKED | EXTRA)
BLOCKED = re.compile(r"(?:https?:)?//(?:%s)(?![A-Za-z0-9.-])" % "|".join(map(re.escape, HOSTS)))
READERS = re.compile(r"(^|\.)(rasterio\.open|rio\.open|gdal\.(Open|OpenEx|Warp|Translate|VectorTranslate|BuildVRT)|ogr\.Open|"
                     r"pyogrio\.(read_dataframe|read_info|list_layers|raw\.read)|read_dataframe|read_info|list_layers|"
                     r"(gpd|geopandas)\.read_file|fiona\.open)$")


def dotted(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        b = dotted(n.value)
        return f"{b}.{n.attr}" if b else n.attr
    return ""


FORMS = ("format", "join", "str", "urljoin", "replace", "strip", "rstrip", "split", "get", "values", "items", "quote")


def tainted(node, seen):
    """Whether the expression is, or is made from, a blocked URL: string-forming expressions only (what a function makes
    of a URL, a table it fetched say, is not one)."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and bool(BLOCKED.search(node.value))
    if isinstance(node, ast.Name):
        return seen(node.id)
    if isinstance(node, ast.Attribute):
        return isinstance(node.value, ast.Name) and seen(node.value.id, node.attr)
    if isinstance(node, ast.Call):
        if dotted(node.func).rsplit(".", 1)[-1] not in FORMS:
            return False
        base = [node.func.value] if isinstance(node.func, ast.Attribute) else []
        return any(tainted(x, seen) for x in base + node.args + [k.value for k in node.keywords])
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
        return tainted(node.elt, seen) or any(tainted(g.iter, seen) for g in node.generators)
    return any(tainted(x, seen) for x in ast.iter_child_nodes(node) if isinstance(x, (ast.expr, ast.keyword)))


def scoped(tree):
    """(node, the function it is in or None) for every node."""
    stack = [(tree, None)]
    while stack:
        n, scope = stack.pop()
        yield n, scope
        inner = n if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else scope
        stack.extend((c, inner) for c in ast.iter_child_nodes(n))


def findings(root):
    trees = {os.path.splitext(os.path.basename(p))[0]: list(scoped(ast.parse(open(p, encoding="utf-8").read(), p)))
             for p in sorted(glob.glob(os.path.join(root, "*.py")))}
    names = set()                                # (module, function or None, name) holding a blocked URL

    def seeing(mod, scope):
        def seen(name, attr=None):
            if attr is not None:
                return (name, None, attr) in names
            return (mod, scope, name) in names or (mod, None, name) in names
        return seen
    grew = True
    while grew:
        grew = False
        for mod, nodes in trees.items():
            for n, scope in nodes:
                if isinstance(n, ast.ImportFrom) and n.module:
                    new = {(mod, scope, a.asname or a.name) for a in n.names if (n.module, None, a.name) in names}
                else:
                    if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and n.value is not None:
                        targets, value = (n.targets if isinstance(n, ast.Assign) else [n.target]), n.value
                    elif isinstance(n, (ast.For, ast.comprehension)):
                        targets, value = [n.target], n.iter
                    else:
                        continue
                    if not tainted(value, seeing(mod, scope)):
                        continue
                    new = {(mod, scope, x.id) for t in targets for x in ast.walk(t)
                           if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
                if new - names:
                    names |= new
                    grew = True
    out = set()
    for mod, nodes in trees.items():
        for n, scope in nodes:
            seen = seeing(mod, scope)
            if isinstance(n, (ast.JoinedStr, ast.BinOp, ast.Constant)) and any(
                    isinstance(x, ast.Constant) and isinstance(x.value, str) and "/vsicurl" in x.value
                    for x in ast.walk(n)) and tainted(n, seen):
                out.add((mod, n.lineno, "/vsicurl"))
            elif isinstance(n, ast.Call) and READERS.search(dotted(n.func)) and any(
                    tainted(x, seen) for x in list(n.args) + [k.value for k in n.keywords]):
                out.add((mod, n.lineno, dotted(n.func)))
    return sorted(out)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "scripts")
    f = findings(root)
    for mod, line, what in f:
        print(f"{mod}.py:{line}: a URL on a host that refuses Claude's agents goes to {what}")
    print(f"{len(f)} GDAL read(s) of a refused host in {len(glob.glob(os.path.join(root, '*.py')))} file(s)")
    sys.exit(1 if f else 0)
