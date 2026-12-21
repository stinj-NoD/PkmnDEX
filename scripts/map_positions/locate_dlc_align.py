import cv2, json, numpy as np
L = json.load(open('/tmp/loc/dlc/list.json'))
cur = json.load(open('/tmp/dlcw/cursor.json'))
bases = {'armor': cv2.imread('/tmp/maps/Carte_Isolarmure_EB.png'), 'tundra': cv2.imread('/tmp/maps/Carte_Couronneige_EB.png')}
P = 400
pads = {k: cv2.copyMakeBorder(b, P, P, P, P, cv2.BORDER_CONSTANT, value=(0, 0, 0)) for k, b in bases.items()}
out = {}
for k, n, w, h in L:
    im = cv2.imread(f'/tmp/loc/dlc/{k}.png')[:688]
    # masque : on retire le panneau d'infos (à droite) et le curseur
    best = None
    for s in np.arange(0.18, 0.40, 0.01):
        sm = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        for bk, pb in pads.items():
            if sm.shape[0] >= pb.shape[0] or sm.shape[1] >= pb.shape[1]: continue
            r = cv2.matchTemplate(pb, sm, cv2.TM_CCOEFF_NORMED)
            _, mx, _, loc = cv2.minMaxLoc(r)
            if best is None or mx > best[0]: best = (mx, s, bk, loc)
    mx, s, bk, (lx, ly) = best
    cx, cy, _ = cur[k]
    x = lx - P + cx * s; y = ly - P + cy * s
    out[k] = {'base': bk, 'p': [round(x, 1), round(y, 1)], 'score': round(mx, 2), 's': round(s, 2)}
    print(k, out[k], flush=True)
json.dump(out, open('/tmp/dlcw/pos.json', 'w'))
