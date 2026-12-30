"""The learned late-summer low flow (learnedlow.py, tools/learned_low/): the project's own reader says what scikit-learn's trees
say; a place the trees learned from is judged by trees that never saw its river; and handflow.py takes the middle of it and
of the card's figure only on a map whose hidden places gain by it, never on a stretch that was measured, below a dam, or in
the class or the score."""
import contextlib, io, os, re, sys, types
import numpy as np, pandas as pd

os.environ.setdefault("AREA", "ne_ct")
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import learnedlow as L

# ---- the reader against scikit-learn
t = L.load()
with np.load(f"{HERE}/../tools/learned_low/check.npz") as z:
    x, flow, times = z["x"], z["flow"], z["times"]
assert len(x) == 600 and x.shape[1] == len(L.NAMES)
for which, want in (("flow", flow), ("times", times)):
    got = L._forest(x, t, which)
    assert np.abs(got - want).max() < 1e-5, (which, np.abs(got - want).max())
said = L.predict(x, t)
km2, model = x[:, 0].astype(float), x[:, L.NAMES.index("model")].astype(float)
assert np.allclose(said, 0.5 * (flow + model + times) + km2 + L.near(x, t), atol=1e-4) and np.isfinite(said).all()
assert np.allclose(L.predict(x[:7], t), said[:7]), "a stretch's figure hangs on which others are asked with it"
print("the reader says what scikit-learn says, on 600 stretches: OK")
assert "sklearn" not in open(f"{HERE}/../scripts/learnedlow.py").read()

# ---- a place the trees learned from: the figure of trees that never saw its river
k = t["place"][5]
assert L.hidden([k, "nowhere:1"], [1.0, 2.0], t).tolist() == [float(t["place_hidden"][5]), 2.0]
assert L.hidden(["new_map:" + k.split(":")[1]], [1.0], t)[0] in t["place_hidden"].astype(float), "a new map's place that another map taught the trees"
assert L.load("/nowhere.npz") is None
print("a place is judged by trees that never saw its river: OK")

# ---- the cards: test_handflow.py's made-up map, with a learned figure that is right, wrong, or missing
src = open(f"{HERE}/test_handflow.py").read()
ns = {"__file__": f"{HERE}/test_handflow.py", "__name__": "made"}
exec(src[:src.index("def made(")] + src[src.index("def made("):].split("\n\n\n")[0], ns)
H, made = ns["H"], ns["made"]
d, s, low = made(high=3.0, scatter=0.9)             # (creeks that differ by chance: the card's own correction can't know them)
truth = np.log(np.r_[s.dry_cfs[:2], low])


def cards(right):
    """the cards with a learned figure off the truth by `right` (ln, by chance), and what the step prints"""
    err = (right or 0) * np.random.default_rng(5).standard_normal(len(truth))
    fake = types.SimpleNamespace(load=lambda: {}, features=lambda m, f: None, predict=lambda x_, t_: truth + err, hidden=lambda sites, here, t_, by="hidden": np.asarray(here))
    if right is None:
        fake.load = lambda: None
    was, out = sys.modules["learnedlow"], io.StringIO()
    sys.modules["learnedlow"] = fake
    try:
        with contextlib.redirect_stdout(out):
            return H.on_cards(s, d), out.getvalue()
    finally:
        sys.modules["learnedlow"] = was


def off(z, rows):
    return np.exp(np.median(np.abs(np.log(z.low_cfs.to_numpy()[rows]) - truth[rows])))


plain = cards(None)[0]                              # (no file of trees: the card as it was)
good, said = cards(0.15)
unseen, seen = np.arange(32, 42), np.arange(2, 32)                 # (creeks nobody visited; the visited ones)
assert "half by what all maps' places taught" in said, said
assert off(good, unseen) < off(plain, unseen) and good.low_from[unseen].eq("like").any(), (off(good, unseen), off(plain, unseen))
assert plain.low_from[seen].eq("hand").all() and good.low_cfs[seen].equals(plain.low_cfs[seen]), "a measured stretch moved"
assert not good.low_from[seen].eq("like").any()
# nothing under half a sq mi, half of the learned figure from one on, and no creek under 0.05 cfs that the model gives that much
r = pd.DataFrame({"ln_ka": np.log([0.5, 1.29, 2.59, 60.0]), "ours": 0.0, "learned": -1.0})
assert np.allclose(H.with_learned(r, np.zeros(4)), [0, 0, -0.5, -0.5])
assert (good.low_cfs >= np.minimum(s.dry_cfs, H.LEAST) - 1e-9).all()
assert good.dry_cfs.equals(s.dry_cfs) and good.water_class.equals(s.water_class) and good.fish_score.equals(s.fish_score)
bad, said = cards(2.0)
assert "not used" in said and np.allclose(bad.low_cfs, plain.low_cfs) and not bad.low_from.eq("like").any()
print("the middle of both where the map's hidden places gain, else the card as it was; measured stretches stay: OK")
