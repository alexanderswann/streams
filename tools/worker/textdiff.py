"""Where two big one-line files (a map's .js data) differ: every differing stretch with the text around it.

    python3 textdiff.py A B [context characters, 120] [most stretches, 40]

Walks both from the left; at a difference it looks for the next 48 characters both have in common again (within 200,000).
Written 2026-12-25 for the storage proof of or_cascades: map3d_core.js 30 bytes shorter on one side, nothing else changed."""
import sys

a, b = (open(p, encoding="utf-8").read() for p in sys.argv[1:3])
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 120
most = int(sys.argv[4]) if len(sys.argv) > 4 else 40
print(f"{len(a)} and {len(b)} characters")


def same_run(i, j):
    """How many characters a[i:] and b[j:] share."""
    n, step = 0, 1 << 20
    while step:
        if i + n < len(a) and j + n < len(b) and a[i + n:i + n + step] == b[j + n:j + n + step]:
            n += min(step, len(a) - i - n, len(b) - j - n)
        else:
            step //= 2
    return n


def rejoin(i, j, k=48, far=200_000):
    """The nearest place after (i, j) where both run on alike for k characters."""
    best = None
    for off in range(0, far, 8):
        if best and off >= best[0] + best[1]:
            break
        w = a[i + off:i + off + k]
        if len(w) == k:
            q = b.find(w, j, j + far)
            if q >= 0 and (best is None or off + q - j < best[0] + best[1]):
                best = (off, q - j)
    return best


i = j = n = 0
while True:
    r = same_run(i, j)
    i, j = i + r, j + r
    if i >= len(a) and j >= len(b):
        break
    n += 1
    m = rejoin(i, j)
    da, db = m or (len(a) - i, len(b) - j)
    while m and da and db and a[i + da - 1] == b[j + db - 1]:      # back to the last character that differs
        da, db = da - 1, db - 1
    print(f"\n#{n} at {i} / {j}: {da} characters in A, {db} in B\n   before: {a[max(0, i - ctx):i]!r}\n   A: {a[i:i + min(da, 600)]!r}\n   B: {b[j:j + min(db, 600)]!r}\n   after: {a[i + da:i + da + ctx]!r}")
    i, j = i + da, j + db
    if m is None or n >= most:
        print("\nstopped here: " + ("no common text again within reach" if m is None else "more than asked for"))
        break
print(f"\n{n} stretches differ")
