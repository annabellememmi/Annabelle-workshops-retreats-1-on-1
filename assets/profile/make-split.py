import sys
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageDraw, ImageFilter

ROOT = '/home/user/Annabelle-workshops-retreats-1-on-1'
PHOTO = '/root/.claude/uploads/5fdaf03b-f024-5837-9561-5eb525733d4f/282ac909-image.jpg'
OUT = sys.argv[1]
CX, CY, SIDE = [int(v) for v in sys.argv[2:5]]
K = float(sys.argv[5]) if len(sys.argv) > 5 else 1.9          # lotus scale
TOP_Y = int(sys.argv[6]) if len(sys.argv) > 6 else 150         # where the upper leaves start
BOT_OVER = float(sys.argv[7]) if len(sys.argv) > 7 else 0.30    # how far the base rises over the photo

W = 1080
BG = np.array((251, 248, 243), np.float32)
C = (540, 545)
R = 300
RING = 318

COOL_TO_WARM = [(0.00, '#415B44'), (0.25, '#A88A66'), (0.50, '#C67C47'), (0.75, '#A9563A'), (1.00, '#6E4B3A')]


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

# photo
ph = ImageOps.exif_transpose(Image.open(PHOTO)).convert('RGB')
ph = ph.crop((CX - SIDE // 2, CY - SIDE // 2, CX + SIDE // 2, CY + SIDE // 2)).resize((2 * R, 2 * R), Image.LANCZOS)
pm = Image.new('L', (8 * R, 8 * R), 0)
ImageDraw.Draw(pm).ellipse((0, 0, 8 * R - 1, 8 * R - 1), fill=255)
pa = np.asarray(pm.resize((2 * R, 2 * R), Image.LANCZOS), np.float32)[..., None] / 255
x0, y0 = C[0] - R, C[1] - R
canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] = canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] * (1 - pa) + np.asarray(ph, np.float32) * pa

# thin ring, colour flowing from green (bottom) to earth (top)
yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
dist = np.hypot(xx - C[0], yy - C[1])
ring_a = np.clip(1 - np.abs(dist - RING) / 2.6, 0, 1)
ring_col = ramp((C[1] + RING - yy) / (2 * RING), COOL_TO_WARM)
canvas = canvas * (1 - ring_a[..., None]) + ring_col * ring_a[..., None]

# the logo's lotus, split into its parts
la = np.asarray(Image.open(ROOT + '/assets/img/logo-white.png').convert('RGBA').split()[3])
band = la[214:405, :]
n, lab, st, _ = cv2.connectedComponentsWithStats((band > 20).astype(np.uint8), 8)
parts = {}
for i in range(1, n):
    x, y, w, h, area = st[i]
    if area < 300:
        continue
    cx = x + w / 2
    if h > 120:
        parts['outer_left_stem'] = i
    elif y + h > 140 and cx > 200:
        parts['outer_right'] = i
    elif 180 < cx < 230 and h > 80:
        parts['spiral'] = i
    elif cx < 200 and y < 20:
        parts['inner_left'] = i
    elif cx > 250 and y < 30:
        parts['inner_right'] = i


def group(names):
    m = np.zeros(band.shape, np.float32)
    for nm in names:
        m = np.maximum(m, np.where(lab == parts[nm], band, 0).astype(np.float32))
    ys, xs = np.nonzero(m > 20)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def paint(mask, x, y, colfn, halo_px=9):
    h, w = mask.shape
    a = mask / 255
    halo = np.asarray(Image.fromarray(mask.astype(np.uint8)).filter(ImageFilter.MaxFilter(halo_px)).filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255
    reg = canvas[y:y + h, x:x + w]
    reg[:] = reg * (1 - halo[..., None]) + BG * halo[..., None]
    reg[:] = reg * (1 - a[..., None]) + colfn(h, w) * a[..., None]


def scaled(m):
    h, w = m.shape
    return np.asarray(Image.fromarray(m.astype(np.uint8)).resize((int(w * K), int(h * K)), Image.LANCZOS), np.float32)


# lower half: the outer leaves, the stem and the spiral, rising from below
base = scaled(group(['outer_left_stem', 'outer_right', 'spiral']))
bh, bw = base.shape
bx, by = C[0] - bw // 2, C[1] + R - int(bh * BOT_OVER)
paint(base, bx, by, lambda h, w: ramp(np.abs(np.linspace(0, 1, w)[None, :].repeat(h, 0) - 0.5) * 2, COOL_TO_WARM))

# upper half: the big outer leaves mirrored above, so the lotus opens around the circle from both sides
crown = scaled(group(['outer_left_stem', 'outer_right']))[::-1, :]
ch, cw = crown.shape
cx_ = C[0] - cw // 2
cy_ = 2 * C[1] - (by + bh) + (bh - ch)
cy_ = C[1] - R - int(ch * (1 - BOT_OVER))
WARM = [(0.00, '#6E4B3A'), (0.5, '#A9563A'), (1.00, '#C67C47')]
_cy, _cx = np.mgrid[0:ch, 0:cw]
_inside = np.hypot(_cx + cx_ - C[0], _cy + cy_ - C[1]) < RING + 7
crown = np.where(_inside, 0, crown)
paint(crown, cx_, cy_, lambda h, w: ramp(np.abs(np.linspace(0, 1, w)[None, :].repeat(h, 0) - 0.5) * 2, WARM))
TOP_Y = cy_ + 4

# a small seed at the top, echoing the spiral's centre
d = np.hypot(xx - C[0], yy - (TOP_Y - 22))
dot = np.clip(1 - (d - 6) / 1.5, 0, 1) * 0
canvas = canvas * (1 - dot[..., None]) + hexrgb('#C67C47') * dot[..., None]

Image.fromarray(canvas.clip(0, 255).astype(np.uint8)).save(OUT, quality=95)
print('parts', sorted(parts), 'base', bw, bh, 'at', bx, by, 'crown', cw, ch, 'at', cx_, cy_)
