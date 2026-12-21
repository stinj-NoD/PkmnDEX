import json, re, sys, unicodedata
import numpy as np
from PIL import Image
reg, region_key, TW, TH = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
extra_bases = sys.argv[5:]
L = json.load(open(f"/tmp/loc/{reg}/list.json"))
locs = json.load(open("/home/user/pkmndex/data/locations.json"))["locations"]
def norm(s):
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()
names = {}
for i, (fr, r, key) in locs.items():
    if r == region_key:
        names.setdefault(norm(fr), []).append(key)
ALIAS = {"route 17": "chenal 17", "route 21": "chenal 21", "grotte parsmille": "grotte parsemille"}
groups = {}
for t, w, h, u, fn in L:
    frames = []
    try:
        g = Image.open("/tmp/loc/" + fn)
        while True:
            frames.append(np.asarray(g.convert("RGB")).astype(int))
            g.seek(g.tell() + 1)
    except EOFError:
        pass
    except Exception:
        continue
    if frames:
        groups.setdefault((w, h), []).append((t, frames))
out, bad = {}, []
for (w, h), items in groups.items():
    if len(items) < 5 or w < 120:
        continue
    bases = [np.median(np.stack([f[0] for _, f in items]), axis=0)]
    for b in extra_bases:
        im = Image.open(b).convert("RGB")
        if im.size == (w, h):
            bases.append(np.asarray(im).astype(int))
    sx, sy = TW / w, TH / h
    for t, frames in items:
        best = None
        for fr in frames:
            for b in bases:
                m = np.abs(fr - b).sum(axis=2) > 150
                if m.sum() and (best is None or m.sum() < best.sum()):
                    best = m
        label = re.sub(r"^Fichier:|\.(png|gif|jpg)$", "", t)
        label = re.sub(r"(?i)localisation|\b(NB|N2B2|XY|ROSA|DP|Pt|HGSS|OAC|USUL|SL|EB)\b|\((Unys|Kalos)\)|\bUnys\b", "", label)
        n = norm(label)
        n = ALIAS.get(n, n) if ALIAS.get(n, n) in names else n
        if best is None or best.sum() > w * h * 0.04:
            bad.append((t, None if best is None else int(best.sum()))); continue
        ys, xs = np.nonzero(best)
        if (xs.max() - xs.min()) > w * 0.3 or (ys.max() - ys.min()) > h * 0.35:
            bad.append((t, "étendu")); continue
        keys = names.get(n)
        if not keys:
            bad.append((t, n)); continue
        for k in keys:
            out[k] = {"b": [round(xs.min() * sx, 1), round(ys.min() * sy, 1), round((xs.max() + 1) * sx, 1), round((ys.max() + 1) * sy, 1)],
                      "p": [round(float(xs.mean()) * sx, 1), round(float(ys.mean()) * sy, 1)]}
json.dump(out, open(f"/tmp/pos_{reg}.json", "w"), indent=0)
print(len(out), "placés"); [print(" ", b) for b in bad]
