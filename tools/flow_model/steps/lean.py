"""What the model misses around by the cards' own reading: tried on Dec 31, 2026, and left out of the cards' step: Virginia's own test there said no by a hair (place alone hidden: x1.4372 -> x1.4382). Kept for the record; used by y14, y18, y20 and h13_gate.py with LEAN=1"""
import numpy as np
LEAN_MI, LEAN_SIZE, LEAN_ROCK, LEAN_HELD = 80.0, 5.0, 5.0, 1.0      # chosen on the other maps for each map (steps/y5_lean.py)


def lean(at, by, miss, same=None):
    """What the model misses around here by the card's own reading of the measured places, ln, per row of at: the weighted middle of
    miss (ln measured less ln model, the place's river hidden from the model) over the places by, near ones first (80 miles), like
    size and rock a little; one place's weight says nothing is missed. A river counts as one place, about. at, by: x, y (m),
    ln_ka, carb; by: group (its river). same: at x by, the places at must not hear (its own river, in a test).
    Learned on the other maps it took the miss of Virginia's creeks under 25 sq mi from 0.618 to 0.598, over all 14 maps from
    0.503 to 0.489 (rivers hidden, Dec 31, 2026). No learner that saw more of the creek did better"""
    a, b = (np.c_[t.x, t.y].astype(float) / 1609.344 for t in (at, by))
    la, lb, ca, cb = (np.nan_to_num(np.asarray(t, float)) for t in (at.ln_ka, by.ln_ka, at.carb, by.carb))
    m = np.clip(np.asarray(miss, float), -1.5, 1.5)
    out = np.zeros(len(at))
    if len(m) < 10:
        return out
    n = 1 / np.sqrt(by.groupby("group").group.transform("size").to_numpy(float))
    o = np.argsort(m, kind="stable")
    m, z = m[o], np.searchsorted(m[o], 0)
    for i in range(0, len(at), 4000):
        j = slice(i, i + 4000)
        w = np.exp(-np.hypot(a[j, None, 0] - b[None, :, 0], a[j, None, 1] - b[None, :, 1]) / LEAN_MI - abs(la[j, None] - lb) / LEAN_SIZE - abs(ca[j, None] - cb) / LEAN_ROCK) * n
        w = (w if same is None else w * ~same[j])[:, o]
        c = np.cumsum(w, 1)
        under = c[:, z - 1] if z else np.zeros(len(c))
        half = (c[:, -1] + LEAN_HELD) / 2
        c[:, z:] += LEAN_HELD
        v = m[np.minimum((c < half[:, None]).sum(1), len(m) - 1)]
        out[j] = np.where((under < half) & (under + LEAN_HELD >= half), 0.0, v)
    return out
