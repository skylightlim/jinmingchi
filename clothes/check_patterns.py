#!/usr/bin/env python3
"""Checks clothes/outfits.json (sewn edges match, nothing left unsewn, pieces fit the loom) and draws clothes/patterns.png.
Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/check_patterns.py"""
import json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
D = json.loads((HERE / 'outfits.json').read_text())
TOL, S = 0.2, 4                       # cm, pixels per cm
errors, P = [], {}
err = errors.append
dist = math.dist


def run(piece, edge):
    o, e = piece['outline'], piece['edges'][edge]
    i, pts = e['from'], [o[e['from']]]
    while i != e['to']:
        i = (i + 1) % len(o)
        pts.append(o[i])
    return pts


def length(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def area(o):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(o, o[1:] + o[:1])) / 2


def crosses(a, b, c, d):
    f = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return f(a, b, c) * f(a, b, d) < -1e-9 and f(c, d, a) * f(c, d, b) < -1e-9


def ref(r):
    """'piece:copy:edge@from-to' -> (key, sewn length)"""
    r, _, part = r.partition('@')
    pid, copy, edge = r.split(':')
    if pid not in P or copy not in P[pid]['copies'] or edge not in P[pid]['edges']:
        err(f'unknown reference {r}')
        return (pid, copy, edge), 0
    full = length(run(P[pid], edge))
    if not part:
        return (pid, copy, edge), full
    a, b = map(float, part.split('-'))
    if not 0 <= a < b <= full + TOL:
        err(f'{r}@{part} is outside the edge ({full:.1f})')
    return None, b - a


def check(outfit):
    print(f"\n== {outfit['id']}: {outfit['name']}")
    for g in outfit['garments']:
        grams, sewn = 0, set()
        for p in g['pieces']:
            P[p['id']] = p
        for p in g['pieces']:
            o, n = p['outline'], len(p['outline'])
            if len(p['copies']) != p['cut']:
                err(f"{p['id']}: cut {p['cut']} but {len(p['copies'])} copies named")
            if p['fabric'] not in D['fabrics']:
                err(f"{p['id']}: no fabric {p['fabric']}")
            seg = list(zip(o, o[1:] + o[:1]))
            if any(crosses(*seg[i], *seg[j]) for i in range(n) for j in range(i + 2, n)):
                err(f"{p['id']}: outline crosses itself")
            if sum(len(run(p, e)) - 1 for e in p['edges']) != n:
                err(f"{p['id']}: edges do not cover the outline exactly once")
            w, h = (max(q[k] for q in o) - min(q[k] for q in o) for k in (0, 1))
            sa = max(e['seam_allowance'] for e in p['edges'].values())
            wide = min(w, h * (2 if p.get('folded_double') else 1)) + 2 * sa
            if p.get('joined_at_fold'):                                 # cut in two halves, joined along x = 0
                wide = w / 2 + 2 * sa
            if wide > D['meta']['loom_width_max'] * p.get('pieced', 1):      # pieced: made of so many loom widths side by side
                err(f"{p['id']}: needs {wide:.1f} cm of cloth width")
            grams += abs(area(o)) * p['cut'] * (2 if p.get('folded_double') else 1) / 1e4 * D['fabrics'][p['fabric']]['weight_gsm']
        for s in g['seams']:
            sides = []
            for side in ('a', 'b'):
                got = [ref(r) for r in s[side]]
                sewn |= {k for k, _ in got if k}
                sides.append(sum(l for _, l in got))
            a, b = sides
            want = {'plain': b, 'topstitch': b, 'attach': b, 'pleat': b + s.get('take_up', 0), 'ease': b}[s['type']]
            gap = a - want
            ok = 0 <= gap <= s['ease_max'] if s['type'] == 'ease' else abs(gap) <= TOL
            if not ok:
                err(f"{s['id']} ({s['type']}): {a:.2f} against {want:.2f}, gap {gap:+.2f}")
            print(f"  {'ok ' if ok else 'BAD'} {s['id']:8}{s['type']:10}{a:8.2f} -> {b:8.2f}" + (f"  take-up {s['take_up']}" if 'take_up' in s else ''))
        for p in g['pieces']:
            free = {(u['copy'], u['edge']) for u in p.get('unsewn', [])}
            for e, v in p['edges'].items():
                for c in p['copies']:
                    k = (p['id'], c, e)
                    if v['finish'] == 'sewn' and k not in sewn and (c, e) not in free:
                        err(f'{k}: marked sewn, but no seam uses it')
        q = g.get('pleats')
        if q and abs(q['plain_start'] + q['plain_end'] + q['count'] * (q['visible'] + q['take_up']) - q['total_width']) > 0.01:
            err(f"{g['id']}: pleat sum is not {q['total_width']}")
        print(f"  {g['name']}: about {grams:.0f} g of cloth")


# ---------------------------------------------------------------- drawing
FONT = '/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc'
F = {n: ImageFont.truetype(FONT, n, index=2) for n in (12, 14, 18, 28)}
INK, GREY, RED, BLUE = '#222222', '#8a8a8a', '#c0392b', '#2060a0'


def cut_line(p):
    """outline pushed outward by the seam allowance of each edge"""
    o, n = p['outline'], len(p['outline'])
    sign, sa = (1 if area(o) > 0 else -1), [0] * n
    for e in p['edges'].values():
        i = e['from']
        while i != e['to']:
            sa[i], i = e['seam_allowance'], (i + 1) % n
    lines = []
    for i, (a, b) in enumerate(zip(o, o[1:] + o[:1])):
        l = dist(a, b)
        d = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
        k = sa[i] * sign
        lines.append(((a[0] + d[1] * k, a[1] - d[0] * k), d))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        c = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(c) < 0.15:
            out.append(p2)
        else:
            t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / c
            out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


def tint(p, light=0.55):
    c = D['fabrics'][p['fabric']]['tint_hex']
    return tuple(int(int(c[i:i + 2], 16) * (1 - light) + 255 * light) for i in (1, 3, 5))


def dashed(d, a, b, fill, on=6, off=4, w=1):
    l = dist(a, b)
    t = 0
    while t < l:
        u = min(t + on, l)
        d.line([tuple(a[k] + (b[k] - a[k]) * v / l for k in (0, 1)) for v in (t, u)], fill=fill, width=w)
        t += on + off


def label(im, d, p, e, T):
    """edge name just inside the edge; upright edges get turned text"""
    r = run(p, e)
    half, acc = length(r) / 2, 0
    for a, b in zip(r, r[1:]):
        l = dist(a, b)
        if acc + l >= half:
            t = (half - acc) / l
            q = [a[k] + (b[k] - a[k]) * t for k in (0, 1)]
            break
        acc += l
    m, box = T(q), F[12].getbbox(e)
    w, h = box[2] + 2, box[3] + 2
    left = (b[1] - a[1]) * area(p['outline']) < 0          # inside is to the right of the edge
    upright = abs(b[1] - a[1]) > abs(b[0] - a[0])
    if upright and length(r) * S > w:
        t = Image.new('L', (w, h), 0)
        ImageDraw.Draw(t).text((0, 0), e, font=F[12], fill=255)
        t = t.rotate(90, expand=True)
        x = m[0] + 4 if left else m[0] - 4 - t.width
        im.paste(INK, (int(x), int(m[1] - t.height / 2)), t)
    elif upright:
        d.text((m[0] + 5 if left else m[0] - w - 4, m[1] - h / 2), e, font=F[12], fill=INK)
    else:
        up = (b[0] - a[0]) * area(p['outline']) > 0        # inside is above the edge
        x = m[0] + 8 if e.startswith('neck') else m[0] - w / 2
        d.text((x, m[1] - h - 2 if up else m[1] + 2), e, font=F[12], fill=INK)


def draw_piece(im, d, p, x, y, pleats=None):
    """x, y = top left in pixels; returns drawn width, height"""
    o = p['outline']
    cut = cut_line(p)
    x0, y1 = min(q[0] for q in cut), max(q[1] for q in cut)
    T = lambda q: (x + (q[0] - x0) * S, y + 38 + (y1 - q[1]) * S)
    w = (max(q[0] for q in cut) - x0) * S
    h = (y1 - min(q[1] for q in cut)) * S
    dims = '{:g} x {:g}'.format(*(round(max(q[k] for q in o) - min(q[k] for q in o), 1) for k in (0, 1)))
    dims += ' folded double' if p.get('folded_double') else ''
    d.text((x, y), f"{p['id']}  cut {p['cut']}", font=F[14], fill=INK)
    d.text((x, y + 18), dims, font=F[12], fill=GREY)
    d.polygon([T(q) for q in o], fill=tint(p))
    if pleats:                                             # skirt panel 1: plain end, then the first five folds
        for k in range(5):
            u = pleats['plain_start'] + k * (pleats['visible'] + pleats['take_up'])
            d.rectangle([T((u, 0)), T((u + pleats['take_up'], -88))], fill='#e3bd85')
            d.line([T((u, 0)), T((u, -88))], fill=RED)
            d.line([T((u + pleats['take_up'], 0)), T((u + pleats['take_up'], -88))], fill=RED)
    for a, b in zip(cut, cut[1:] + cut[:1]):
        dashed(d, T(a), T(b), GREY)
    for a, b in zip(o, o[1:] + o[:1]):
        d.line([T(a), T(b)], fill=INK, width=2)
    for a, b in p.get('fold_lines', []):
        dashed(d, T(a), T(b), BLUE, 12, 5, 2)
    if 'slit' in p:
        d.line([T(q) for q in p['slit']['line']], fill=RED, width=4)
    for q in p.get('pleats', []):
        e = run(p, q['edge'])
        dx = (e[-1][0] - e[0][0]) / length(e)
        for k in (0, q['take_up']):
            a = (e[0][0] + dx * (q['at'] + k), e[0][1])
            d.line([T(a), T((a[0], a[1] - q['stitched_down']))], fill=RED)
    if min(w, h) > 14 * S:
        for e in p['edges']:
            label(im, d, p, e, T)
    return max(w, d.textlength(dims, font=F[12]), d.textlength(f"{p['id']}  cut {p['cut']}", font=F[14])), h + 38


def body(d, cx, Y):
    """plain 165 cm figure, front view, to judge proportions"""
    skin, half = '#f0e2d5', [(146, 5), (138, 5.5), (135, 16), (131, 18), (120, 15), (108, 12), (102, 12), (92, 16), (84, 17), (60, 14), (46, 12), (30, 11), (8, 8), (0, 9)]
    d.polygon([(cx + w * S, Y(v)) for v, w in half] + [(cx - w * S, Y(v)) for v, w in reversed(half)], fill=skin)
    d.ellipse([cx - 7.5 * S, Y(165), cx + 7.5 * S, Y(143)], fill=skin)
    for s in (1, -1):
        d.line([(cx + s * 16 * S, Y(133)), (cx + s * 74 * S, Y(130))], fill=skin, width=7 * S)
        d.ellipse([cx + s * 78 * S - 14, Y(130) - 14, cx + s * 78 * S + 14, Y(130) + 14], fill=skin)
    d.polygon([(cx, Y(74)), (cx - 2 * S, Y(0)), (cx + 2 * S, Y(0))], fill='white')


def assembled(d, x, y, which):
    """front halves of the real pieces laid on the figure"""
    a, cx, floor = P, x + 100 * S, y + 176 * S
    Y = lambda v: floor - v * S
    sh = Y(139)
    fill = lambda k: tint(a[k], .1)
    poly = lambda pts, k: d.polygon(pts, fill=fill(k), outline=INK)
    def front(pid, f, dx=0):
        o = a[pid]['outline']
        q = [v for v in o if v[1] <= 0]
        q = [[max(v[0] for v in o if abs(v[1]) < 25), 0]] + q if pid.endswith('body') else [[0, 0], o[1], o[2], [o[2][0], 0]] if 'sleeve' in pid else o
        if pid.endswith('body'):
            q = sorted([v for v in q if v[1] == 0], key=lambda v: v[0]) [:1] + [v for v in q if v[1] < 0] + q[:1]
        poly([(cx + f * (v[0] + dx) * S, sh - v[1] * S) for v in q], pid)
    body(d, cx, Y)
    if which == 'A':
        d.rectangle([cx - 15 * S, Y(125), cx + 15 * S, Y(100)], fill=fill('A1_front'), outline=INK)
        d.rectangle([cx - 15 * S, Y(125), cx + 15 * S, Y(119)], fill=fill('A1_border'), outline=INK)
        poly([(cx + u * S, Y(v)) for u, v in ((-15, 96), (15, 96), (27, 8), (-27, 8))], 'A2_panel')
        for k in range(-8, 9):
            d.line([(cx + k * 1.7 * S, Y(96)), (cx + k * 3.05 * S, Y(8))], fill='#a87838')
        poly([(cx + u * S, Y(v)) for u, v in ((-26.7, 10), (26.7, 10), (27, 8), (-27, 8))], 'A2_hem_border')
        d.rectangle([cx - 15 * S, Y(108), cx + 15 * S, Y(96)], fill=fill('A2_waistband'), outline=INK)
        for f in (1, -1):
            g = 4                                          # each front drawn 4 cm away from the centre
            front('A3_body', f, g)
            front('A3_sleeve', f, 55 + g)
            c = sorted((cx + f * (72 + g) * S, cx + f * (77 + g) * S))
            d.rectangle([c[0], sh, c[1], sh + 22.5 * S], fill=fill('A3_cuff'), outline=INK)
            poly([(cx + f * (u + g) * S, sh + v * S) for u, v in ((8.5, 0), (8, 5), (7, 12), (6, 20), (6, 114), (0, 114), (0, 20), (1, 11), (2, 4), (2.5, 0))], 'A3_collar')
            d.line([(cx + f * (u + g) * S, sh + v * S) for u, v in ((9, 0), (8.5, 5), (7.5, 12), (6.5, 20), (6.5, 114))], fill=fill('A3_piping'), width=S)
    else:
        for f in (1, -1):
            poly([(cx + f * u * S, Y(v)) for u, v in ((0, 92), (19, 94), (21, 60), (17, 12), (2, 12), (1, 66))], 'B2_leg')
            for k in range(7):
                poly([(cx + f * u * S, Y(v)) for u, v in ((3, 8 + 5 * k), (15 + k * .3, 10 + 5 * k), (15 + k * .3, 17 + 5 * k), (3, 15 + 5 * k))], 'B6_wrap')
        for f in (-1, 1):                                  # wearer's right side first, left side over it
            front('B3_sleeve', f, 46)
            front('B3_body', f)
            front('B3_overlap', f)
            poly([(cx + f * u * S, sh + v * S) for u, v in ((9, 0), (-17, 40), (-21, 37.3), (5, -2.6))], 'B3_collar')
        d.rectangle([cx - 26.5 * S, Y(106), cx + 26.5 * S, Y(98)], fill=fill('B4_sash'), outline=INK)
        for u in (9, 14):
            poly([(cx + (u + v) * S, Y(w)) for v, w in ((0, 98), (4, 98), (5, 70), (0, 70))], 'B4_sash')
        poly([(cx + u * S, Y(v)) for u, v in ((-9, 157), (9, 157), (10.5, 168), (8, 178), (0, 181), (-8, 178), (-10.5, 168))], 'B5_crown')
        d.rectangle([cx - 9.3 * S, Y(161), cx + 9.3 * S, Y(154)], fill=fill('B5_band'), outline=INK)


def draw():
    col, m = 1300, 30
    im = Image.new('RGB', (2 * col + m, 6000), 'white')
    d = ImageDraw.Draw(im)
    d.text((m, m), 'Jinming Pool: two Song outfits, sewing patterns, all at one scale', font=F[28], fill=INK)
    d.text((m, m + 46), 'black: sewing line    grey dashes: cut line    blue dashes: fold    red: pleat or slit    sizes in cm, without seam allowance', font=F[14], fill=GREY)
    d.line([(1100, m + 57), (1100 + 50 * S, m + 57)], fill=INK, width=3)
    d.text((1108 + 50 * S, m + 46), '50 cm', font=F[14], fill=INK)
    bottom = 0
    for n, o in enumerate(D['outfits']):
        X, y = m + n * col, m + 100
        d.text((X, y), f"{o['id']}   {o['name']}", font=F[18], fill=INK)
        d.text((X, y + 28), 'Front of the pieces laid flat on a 165 cm figure' + (', coat drawn 8 cm open' if o['id'] == 'A' else ''), font=F[14], fill=GREY)
        assembled(d, X, y + 80, o['id'])
        y += 80 + 176 * S + 40
        for g in o['garments']:
            d.line([(X, y), (X + col - 2 * m, y)], fill='#cccccc')
            d.text((X, y + 6), f"{g['id']}  {g['name']}   layer {g['layer']}, {g['colour']['name']}", font=F[18], fill=INK)
            y += 46
            x, row = X, 0
            ht = lambda p: max(q[1] for q in p['outline']) - min(q[1] for q in p['outline'])
            tall = [p for p in g['pieces'] if ht(p) > 20 and not p.get('folded_double')]
            for p in tall:
                w, h = draw_piece(im, d, p, x, y, g['pleats'] if p['id'] == 'A2_panel' else None)
                x, row = x + int(w) + 40, max(row, h)
            yy, wide = y, 0
            for p in g['pieces']:
                if p not in tall:
                    if x + (max(q[0] for q in p['outline']) + 3) * S > X + col - m:      # no room beside: go below
                        x, yy = X, y + int(row) + 20
                    w, h = draw_piece(im, d, p, x, yy)
                    yy, wide = yy + int(h) + 14, max(wide, w)
                    row = max(row, yy - y)
            if x + wide > X + col:
                err(f"drawing of {g['id']} runs off the sheet")
            y += int(row) + 24
        bottom = max(bottom, y)
    im.crop((0, 0, im.width, int(bottom))).save(HERE / 'patterns.png', optimize=True)


for outfit in D['outfits']:
    check(outfit)
src = set(D['evidence'])
for o in D['outfits']:
    for g in o['garments']:
        for p in g['pieces']:
            for s in p['basis']['source']:
                if s not in src:
                    err(f"{p['id']}: source {s} is not listed")
draw()
print('\nFAILED\n  ' + '\n  '.join(errors) if errors else '\nAll checks passed. Drawn: ' + str(HERE / 'patterns.png'))
sys.exit(bool(errors))
