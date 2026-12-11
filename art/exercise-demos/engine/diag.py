import sys, numpy as np, batch1
from draw import Canvas, torso_poly, limb, THIGH, SHANK, UPPER, FORE
def parts(P, cv):
    d = {'torso': torso_poly(P), 'head': cv.head_pts()}
    for s in 'NF':
        d['thigh'+s] = limb(P.J['pelvis'], P.J['knee'+s], THIGH); d['shank'+s] = limb(P.J['knee'+s], P.J['ankle'+s], SHANK)
        d['upper'+s] = limb(P.J['shoulder'], P.J['elbow'+s], UPPER); d['fore'+s] = limb(P.J['elbow'+s], P.J['wrist'+s], FORE)
        d['shoe'+s] = cv.shoe_pts(s); d['hand'+s] = cv.hand_pts(s)
    return d
slug = sys.argv[1]
sp = batch1.EXERCISES[slug]()
rects = [r for pr in sp['props'] if pr.solid for r in pr.rects()]
print('props', [tuple(round(v, 3) for v in r) for r in rects])
for st, P in sp['stills']:
    cv = Canvas(P, sp['props'])
    for k, pts in parts(P, cv).items():
        w, at_ = 0, None
        for q in pts:
            if -q[1] > w: w, at_ = -q[1], q
            for x0, x1, y0, y1 in rects:
                if x0 < q[0] < x1 and y0 < q[1] < y1:
                    dd = min(q[0]-x0, x1-q[0], q[1]-y0, y1-q[1])
                    if dd > w: w, at_ = dd, q
        if w > 0.003: print(st, k, round(w, 4), np.round(at_, 3))
    print(st, 'debug', [(round(float(a), 2), l) for a, l in P.debug][:5])
