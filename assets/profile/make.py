import sys
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageDraw, ImageFilter

ROOT = '/home/user/Annabelle-workshops-retreats-1-on-1'
PHOTO = '/root/.claude/uploads/5fdaf03b-f024-5837-9561-5eb525733d4f/282ac909-image.jpg'
OUT = sys.argv[1]
# crop box of the photo (after EXIF rotation), as centre x, centre y, side
CX, CY, SIDE = [int(v) for v in sys.argv[2:5]]

W = 1080
BG = (251, 248, 243)
C = (540, 410)      # photo circle centre
R = 318             # photo circle radius
RING = 338          # gradient ring radius

stops = [(0.00, '#415B44'), (0.25, '#A88A66'), (0.50, '#C67C47'), (0.75, '#A9563A'), (1.00, '#6E4B3A')]


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def ramp(t):
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (t >= p0) & (t <= p1)
        k = ((t[m] - p0) / (p1 - p0))[..., None]
        out[m] = hexrgb(c0) * (1 - k) + hexrgb(c1) * k
    return out


canvas = np.zeros((W, W, 3), np.float32) + np.array(BG, np.float32)

# 1) photo in a circle
ph = ImageOps.exif_transpose(Image.open(PHOTO)).convert('RGB')
box = (CX - SIDE // 2, CY - SIDE // 2, CX + SIDE // 2, CY + SIDE // 2)
ph = ph.crop(box).resize((2 * R, 2 * R), Image.LANCZOS)
pm = Image.new('L', (2 * R * 4, 2 * R * 4), 0)
ImageDraw.Draw(pm).ellipse((0, 0, 2 * R * 4 - 1, 2 * R * 4 - 1), fill=255)
pm = pm.resize((2 * R, 2 * R), Image.LANCZOS)
pa = np.asarray(pm, np.float32)[..., None] / 255
x0, y0 = C[0] - R, C[1] - R
canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] = canvas[y0:y0 + 2 * R, x0:x0 + 2 * R] * (1 - pa) + np.asarray(ph, np.float32) * pa

# 2) thin gradient ring around the photo (colour runs around the circle)
yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
dist = np.hypot(xx - C[0], yy - C[1])
ring_a = np.clip(1 - np.abs(dist - RING) / 3.2, 0, 1)
ang = (np.arctan2(yy - C[1], xx - C[0]) / (2 * np.pi) + 0.25) % 1.0   # 0 at the bottom, going around
ring_col = ramp(np.abs(ang - 0.5) * 2)                                   # symmetric left/right
canvas = canvas * (1 - ring_a[..., None]) + ring_col * ring_a[..., None]

# 3) the lotus and spiral of the logo, cradling the photo from below
logo = Image.open(ROOT + '/assets/img/logo-white.png').convert('RGBA')
la = np.asarray(logo.split()[3])
crop = la[222:405, :].copy()
n, lab, stats, _ = cv2.connectedComponentsWithStats((crop > 20).astype(np.uint8), 8)
keep = np.zeros_like(crop, bool)
for i in range(1, n):
    x, y, w, h, area = stats[i]
    if y + h > 70:   # parts that reach down into the lotus, not loose hair curls
        keep |= lab == i
crop = np.where(keep, crop, 0).astype(np.uint8)
ys, xs = np.nonzero(crop > 20)
crop = crop[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
LW = 760
lh = int(crop.shape[0] * LW / crop.shape[1])
lotus = Image.fromarray(crop).resize((LW, lh), Image.LANCZOS)
la2 = np.asarray(lotus, np.float32) / 255
halo = np.asarray(Image.fromarray((la2 * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255
lx, ly = C[0] - LW // 2, C[1] + R - int(lh * 0.16)
t = np.linspace(0, 1, LW)[None, :].repeat(lh, 0)
col = ramp(np.abs(t - 0.5) * 2)         # green in the middle, warm toward the leaf tips
reg = canvas[ly:ly + lh, lx:lx + LW]
reg[:] = reg * (1 - halo[..., None]) + np.array(BG, np.float32) * halo[..., None]
reg[:] = reg * (1 - la2[..., None]) + col * la2[..., None]

Image.fromarray(canvas.clip(0, 255).astype(np.uint8)).save(OUT, quality=95)
print('saved', OUT, 'lotus', LW, lh, 'at', lx, ly)
