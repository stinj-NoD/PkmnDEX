import cv2, json, numpy as np
L = json.load(open('/tmp/loc/dlc/list.json'))
ref = cv2.imread('/tmp/loc/dlc/fields-of-honor.png')
tpl = ref[518:566, 689:737]  # anneau jaune du curseur
res = {}
for k, n, w, h in L:
    im = cv2.imread(f'/tmp/loc/dlc/{k}.png')
    r = cv2.matchTemplate(im[:688], tpl, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(r)
    res[k] = (loc[0] + 24, loc[1] + 24, round(mx, 2))
    print(k, res[k])
json.dump(res, open('/tmp/dlcw/cursor.json', 'w'))
