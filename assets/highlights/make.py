import os
import numpy as np
from PIL import Image, ImageFilter

ROOT = '/home/user/Annabelle-workshops-retreats-1-on-1'
OUT = os.path.join(ROOT, 'assets', 'highlights')
os.makedirs(OUT, exist_ok=True)

src = Image.open(os.path.join(ROOT, 'assets/img/logo-white.png')).convert('RGBA')
alpha = src.split()[3]
# a little bolder so the thin lines stay visible in the small highlight circle
alpha = alpha.filter(ImageFilter.MaxFilter(5))
SIZE = 760
alpha = alpha.resize((SIZE, SIZE), Image.LANCZOS)
a = np.asarray(alpha).astype(np.float32) / 255.0

COLORS = {
    '1-green': '#415B44',       # ירוק כהה
    '2-terracotta': '#A9563A',  # חמרה
    '3-earth': '#6E4B3A',       # אדמה
    '4-amber': '#C67C47',       # כתמתם
    '5-beige': '#A88A66',       # בז׳
}


def hex2rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def place(rgb_layer, name):
    W, H = 1080, 1920
    canvas = np.full((H, W, 3), 255.0, np.float32)
    x0, y0 = (W - SIZE) // 2, (H - SIZE) // 2
    region = canvas[y0:y0 + SIZE, x0:x0 + SIZE]
    region[:] = region * (1 - a[..., None]) + rgb_layer * a[..., None]
    Image.fromarray(canvas.clip(0, 255).astype(np.uint8)).save(os.path.join(OUT, name + '.png'))


for name, col in COLORS.items():
    place(np.broadcast_to(hex2rgb(col), (SIZE, SIZE, 3)), name)

# one logo that blends all the tones: hair in earth and terracotta, face in amber, lotus in beige to green
stops = [(0.00, '#6E4B3A'), (0.30, '#A9563A'), (0.52, '#C67C47'), (0.72, '#A88A66'), (1.00, '#415B44')]
ys = np.linspace(0, 1, SIZE)
grad = np.zeros((SIZE, 3), np.float32)
for i in range(len(stops) - 1):
    (p0, c0), (p1, c1) = stops[i], stops[i + 1]
    m = (ys >= p0) & (ys <= p1)
    t = ((ys[m] - p0) / (p1 - p0))[:, None]
    grad[m] = hex2rgb(c0) * (1 - t) + hex2rgb(c1) * t
place(np.broadcast_to(grad[:, None, :], (SIZE, SIZE, 3)), '6-mix')
print(sorted(os.listdir(OUT)))
