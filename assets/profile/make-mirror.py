import sys
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageDraw, ImageFilter

ROOT = '/home/user/Annabelle-workshops-retreats-1-on-1'
PHOTO = '/root/.claude/uploads/5fdaf03b-f024-5837-9561-5eb525733d4f/282ac909-image.jpg'
OUT = sys.argv[1]
P = dict(a.split('=') for a in sys.argv[2:])
f = lambda k, d: float(P.get(k, d))

W = 1080
BG = np.array((251, 248, 243), np.float32)
C = (540, int(f('cy', 515)))
R = int(f('r', 345))
RING = R + 18
K = f('k', 1.45)

COOL = [(0.00, '#415B44'), (0.35, '#A88A66'), (0.70, '#C67C47'), (1.00, '#A9563A')]
WARM = [(0.00, '#6E4B3A'), (0.5, '#A9563A'), (1.00, '#C67C47')]


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def ramp(t, stops):
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (t >= p0) & (t <= p1)
        k = ((t[m] - p0) / (p1 - p0))[..., None]
        out[m] = hexrgb(c0) * (1 - k) + hexrgb(c1) * k
    return out


canvas = np.zeros((W, W, 3), np.float32) + BG
yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)

# photo (same crop as before: zoomed out, figure centred)
ph = ImageOps.exif_transpose(Image.open(PHOTO)).convert('RGB')
CX, CY, SIDE = int(f('px', 755)), int(f('py', 1635)), int(f('ps', 1260))
ph = ph.crop((CX - SIDE // 2, CY - SIDE // 2, CX + SIDE // 2, CY + SIDE // 2)).resize((2 * R, 2 * R), Image.LANCZOS)
pm = Image.new('L', (8 * R, 8 * R), 0)
ImageDraw.Draw(pm).ellipse((0, 0, 8 * R - 1, 8 * R - 1), fill=255)
pa = np.asarray(pm.resize((2 * R, 2 * R), Image.LANCZOS), np.float32)[..., None] / 255
x0, y0 = C[0] - R, C[1] - R
canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] = canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] * (1 - pa) + np.asarray(ph, np.float32) * pa

# thin ring
dist = np.hypot(xx - C[0], yy - C[1])
ring_a = np.clip(1 - np.abs(dist - RING) / 2.6, 0, 1)
ring_col = ramp((C[1] + RING - yy) / (2 * RING), [(0, '#415B44'), (0.4, '#A88A66'), (0.7, '#C67C47'), (1, '#6E4B3A')])
canvas = canvas * (1 - ring_a[..., None]) + ring_col * ring_a[..., None]

# lotus parts from the logo
la = np.asarray(Image.open(ROOT + '/assets/img/logo-white.png').convert('RGBA').split()[3])
band = la[214:405, :].astype(np.float32)
n, lab, st, _ = cv2.connectedComponentsWithStats((band > 20).astype(np.uint8), 8)
comp = {}
for i in range(1, n):
    x, y, w, h, a = st[i]
    if a < 300:
        continue
    key = (x, y)
    comp[key] = lab == i
by_x = {k[0]: v for k, v in comp.items()}
inner_l, outer_l_all, spiral_in, inner_r, outer_r = by_x[75], by_x[40], by_x[186], by_x[260], by_x[212]
gy, gx = np.mgrid[0:band.shape[0], 0:band.shape[1]]
_d = np.hypot(gx - 215, gy - 92)
_arc = outer_l_all & (_d < float(P.get("ad", 54)))
_stem = outer_l_all & (gx >= 186) & (gy >= 118) & (gy < f('stemcut', 150))
leaf_l = outer_l_all & ~_arc & ~_stem
arc_stem = outer_l_all & ~leaf_l & (gy < f('stem', 160))


def m(mask):
    return np.where(mask, band, 0)


def trimmed(arr):
    ys, xs = np.nonzero(arr > 20)
    return arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1], xs.min(), ys.min()


def place(mask_arr, anchor, angle, target, stops, behind=False, front_over_photo=True, kk=None, hcenter=None, hhalf=None, halo_on=True):
    K_ = kk or K
    """scale, rotate about anchor (in logo pixels) and put anchor at target (canvas px)."""
    arr = np.asarray(Image.fromarray(mask_arr.astype(np.uint8)).resize(
        (int(mask_arr.shape[1] * K_), int(mask_arr.shape[0] * K_)), Image.LANCZOS), np.float32)
    _th = int(f('thick', 3))
    if _th:
        arr = np.asarray(Image.fromarray(arr.astype(np.uint8)).filter(ImageFilter.MaxFilter(_th)).filter(ImageFilter.GaussianBlur(0.6)), np.float32)
    ax, ay = anchor[0] * K_, anchor[1] * K_
    S = 900
    big = np.zeros((S, S), np.float32)
    ox, oy = int(S / 2 - ax), int(S / 2 - ay)
    big[oy:oy + arr.shape[0], ox:ox + arr.shape[1]] = arr
    rot = np.asarray(Image.fromarray(big.astype(np.uint8)).rotate(angle, resample=Image.BICUBIC, center=(S / 2, S / 2)), np.float32)
    full = np.zeros((W, W), np.float32)
    tx, ty = int(target[0] - S / 2), int(target[1] - S / 2)
    sx0, sy0 = max(0, -tx), max(0, -ty)
    dx0, dy0 = max(0, tx), max(0, ty)
    w_ = min(S - sx0, W - dx0)
    h_ = min(S - sy0, W - dy0)
    full[dy0:dy0 + h_, dx0:dx0 + w_] = rot[sy0:sy0 + h_, sx0:sx0 + w_]
    if behind:
        full = np.where(dist < RING + 7, 0, full)
    a = full / 255
    halo = np.asarray(Image.fromarray(full.astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255
    # colour along the part's own length, from its anchor outward
    t = np.hypot(xx - target[0], yy - target[1]) / (max(arr.shape) * 1.0)
    if hcenter is not None:
        t = np.abs(xx - hcenter) / hhalf
    col = ramp(t, stops)
    global canvas
    if halo_on:
        canvas = canvas * (1 - halo[..., None]) + BG * halo[..., None]
    canvas = canvas * (1 - a[..., None]) + col * a[..., None]


def ang_pt(deg, rad):
    t = np.deg2rad(deg)
    return (C[0] + rad * np.cos(t), C[1] - rad * np.sin(t))



FULL = [(0.00, '#415B44'), (0.25, '#A88A66'), (0.50, '#C67C47'), (0.75, '#A9563A'), (1.00, '#6E4B3A')]

# right pair: the lower (outer) leaf slides left so its rounded top sits under the open bottom of the leaf above
dx, dy = int(f('dx', -18)), int(f('dy', 4))
pair = np.zeros_like(band)
pair = np.maximum(pair, m(inner_r))
shifted = np.zeros_like(band)
src = m(outer_r)
ys, xs = np.nonzero(src > 0)
ok = (xs + dx >= 0) & (xs + dx < band.shape[1]) & (ys + dy >= 0) & (ys + dy < band.shape[0])
shifted[ys[ok] + dy, xs[ok] + dx] = src[ys[ok], xs[ok]]
pair = np.maximum(pair, shifted)
_sq = f('squeeze', 1.0)
if _sq != 1.0:
    _w = pair.shape[1]
    _ax = f('rax', 205)
    _img = Image.fromarray(pair.astype(np.uint8)).resize((int(_w * _sq), pair.shape[0]), Image.LANCZOS)
    _new = np.zeros_like(pair)
    _off = int(_ax - _ax * _sq)
    _a = np.asarray(_img, np.float32)
    _new[:, _off:_off + _a.shape[1]] = _a[:, :max(0, min(_a.shape[1], _new.shape[1] - _off))]
    pair = _new
anchor_r = (f('rax', 205), f('ray', 142))
RA = f('ra', 20)
place(pair, anchor=anchor_r, angle=RA, target=ang_pt(f('rpos', -36), RING + f('rr', -6)), stops=FULL, behind=True)

# left pair: a mirror image of the right pair, at the height the right pair had before (about -25 degrees, mirrored)
mir = pair[:, ::-1]
anchor_l = (band.shape[1] - 1 - anchor_r[0], anchor_r[1])
_thL = 180 - f('lpos', -14)
_thR = f('rpos', -36)
place(mir, anchor=anchor_l, angle=-RA + (_thL - (180 - _thR)), target=ang_pt(_thL, RING + f('lr', -6)), stops=FULL, behind=True)

# spiral alone at the bottom, as in the split version, coloured green at its heart and warm toward the outside
_sp = (spiral_in | _arc | _stem) & (band > 20)
_n, _lab, _st, _ = cv2.connectedComponentsWithStats(_sp.astype(np.uint8), 8)
_keep = np.isin(_lab, [i for i in range(1, _n) if _st[i, 4] >= 400])
spiral = m(_sp & _keep)
place(spiral, anchor=(215, 92), angle=0, target=(C[0] + 10, C[1] + R + f('sy', 22)), stops=FULL, hcenter=C[0], hhalf=f('hh', 322) * f('ks', 1.275) / 1.9, kk=f('ks', 1.275), halo_on=True)

Image.fromarray(canvas.clip(0, 255).astype(np.uint8)).save(OUT, quality=95)
print('ok')
