import json, numpy as np
from PIL import Image
L = json.load(open('/tmp/loc/alola/list.json'))
full = []
for t, w, h, u, fn in L:
    a = np.asarray(Image.open('/tmp/loc/' + fn).convert('RGB')).astype(int)
    full.append((t, a))
# fenêtre de référence : 150 lignes de carte
def window(a, y0):
    return a[y0:y0 + 205]
clusters = []  # [ref_array, ref_y0, members[(t, a, y0)]]
for t, a in full:
    h = a.shape[0]
    placed = False
    for c in clusters:
        ref = c[0]
        best = None
        for y0 in range(max(0, h - 245), h - 204):
            d = (np.abs(window(a, y0) - ref).sum(axis=2) > 90).mean()
            if best is None or d < best[0]:
                best = (d, y0)
        if best[0] < 0.12:
            c[2].append((t, a, best[1])); placed = True; break
    if not placed:
        y0 = h - 207
        clusters.append([window(a, y0), y0, [(t, a, y0)]])
res = {}
for i, (ref, _, mem) in enumerate(clusters):
    stack = np.stack([window(a, y0) for _, a, y0 in mem])
    med = np.median(stack, axis=0)
    Image.fromarray(med.astype('uint8')).save(f'/tmp/loc/alola_isle_{i}.png')
    for (t, a, y0), win in zip(mem, stack):
        m = np.abs(win - med).sum(axis=2) > 90
        ys, xs = np.nonzero(m)
        res[t] = [i, len(xs)] + ([int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, round(float(xs.mean()), 1), round(float(ys.mean()), 1)] if len(xs) else [])
    print(i, len(mem))
json.dump(res, open('/tmp/alola_raw.json', 'w'), ensure_ascii=False, indent=0)
