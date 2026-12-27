"""Paints the winter scene: a dusk forest clearing, saved as a back and a front layer."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

W, H = 2400, 1500
rng = np.random.default_rng(12)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
X, Y = xx / W, yy / H
col = lambda h: np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255
ease = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))

def fbm(h, w, cells, octaves=5):
    out, amp = np.zeros((h, w), np.float32), 1.0
    for o in range(octaves):
        n = cells * 2 ** o
        g = rng.random((int(n * h / w) + 4, n + 4)).astype(np.float32)
        z = zoom(g, (h / (g.shape[0] - 3), w / (g.shape[1] - 3)), order=3)[:h, :w]
        out += amp * z; amp *= .5
    return (out - out.min()) / (out.max() - out.min())

def mix(img, colour, a):
    a = a[..., None] if a.ndim == 2 else a
    return img * (1 - a) + colour * a

def spruce(d, s, x, base, h, lean=0):
    """d gets the needles, s the snow lying on the branches."""
    wide = rng.uniform(.15, .2) * h
    d.line([(x, base), (x + lean, base - h)], fill=255, width=max(1, int(h * .012)))
    rows = int(np.clip(h / 5, 24, 120))
    for t in np.linspace(.015, 1, rows):
        y0 = base - h + t * h * .94
        for side in (-1, 1, -1, 1):
            L = wide * t ** .8 * rng.uniform(.55, 1.12) * (1 if rng.random() > .3 else .55)
            droop, n = rng.uniform(.22, .5), int(np.clip(L / 2.2, 3, 60))
            k = np.linspace(0, 1, n)
            px = x + lean * (1 - t) + side * L * k
            py = y0 + L * droop * k - L * .16 * k ** 3
            hang = h * .021 * (1.15 - .75 * k) * rng.uniform(.5, 1.3, n)
            for a, b, c in zip(px, py, hang):
                d.line([(a, b), (a + side * c * .5, b + c)], fill=255, width=max(1, int(h / 420)))
            if rng.random() < .62 and n > 4:
                i, j = sorted(rng.integers(0, n, 2))
                if j - i > 2:
                    s.line([(a, b - h * .002) for a, b in zip(px[i:j], py[i:j])], fill=int(rng.uniform(90, 255)), width=max(1, int(h * .0065)))

def layer(trees, blur):
    d, s = Image.new('L', (W, H)), Image.new('L', (W, H))
    dd, ds = ImageDraw.Draw(d), ImageDraw.Draw(s)
    for t in trees: spruce(dd, ds, *t)
    f = lambda i: gaussian_filter(np.asarray(i, np.float32) / 255, blur)
    return f(d), f(s)


def add_cabin(img):
    """A log cabin seen from a corner, drawn at 4x so its edges can be roughened, then shrunk."""
    r, K, w, h = np.random.default_rng(5), 4, 350, 250
    ix, iy = np.meshgrid(np.arange(w * K) / K, np.arange(h * K) / K)
    noise = lambda blur: (lambda n: (n - n.mean()) / n.std())(gaussian_filter(r.random((h * K, w * K)), blur))
    grain, lumps = noise((1, 9)), noise(14)
    wob = [gaussian_filter(r.random((h * K, w * K)) - .5, 9) * 95 for _ in range(2)]
    def shape(pts, rough=1.0):
        m = Image.new('L', (w * K, h * K)); ImageDraw.Draw(m).polygon([(x * K, y * K) for x, y in pts], fill=255)
        m = np.asarray(m, np.float32) / 255
        gy, gx = np.mgrid[0:h * K, 0:w * K]
        return gaussian_filter(map_coordinates(m, [gy + wob[0] * rough, gx + wob[1] * rough], order=1), 1.5)
    out, alpha = np.zeros((h * K, w * K, 3), np.float32), np.zeros((h * K, w * K), np.float32)
    def paint(m, c):
        nonlocal out, alpha
        out = mix(out, c, m); alpha = np.maximum(alpha, m)
    def logs(slope, x0):   # round logs: lit on top, dark in the gaps
        p = ((iy - 138 - (ix - x0) * slope) / 7.2) % 1
        return (.35 + .75 * np.sin(np.pi * p) ** .7 * (1 - .35 * p)) * (1 + .13 * grain)
    front, side = [(70, 205), (70, 138), (117, 90), (165, 138), (165, 205)], [(165, 205), (165, 138), (288, 145), (288, 200)]
    paint(shape([(206, 74), (222, 75), (222, 110), (206, 108)]), col('4d4a4e') * (1 + .2 * lumps + .12 * grain)[..., None])
    paint(shape([(203, 70), (225, 71), (224, 77), (204, 76)], 2), np.broadcast_to(col('c4d0dc'), out.shape))
    paint(shape(side), col('3a2e2c') * logs(-.02, 165)[..., None])
    paint(shape(front), col('5a4235') * logs(0, 70)[..., None])
    for y in np.arange(141, 203, 7.2):   # log ends at the corner
        m = np.hypot((ix - 165) / 3.6, (iy - y) / 3.3); paint(np.clip(1.5 - m, 0, 1) * (m < 1.5), col('6d5241') * (1.05 - .35 * m)[..., None] * (1 + .1 * grain)[..., None])
    paint(shape([(74, 139), (117, 93), (161, 139), (165, 146), (70, 146)], .5) * .55, np.broadcast_to(col('1b1a20'), out.shape))   # shadow under the eaves
    paint(shape([(165, 138), (290, 145), (290, 153), (165, 149)], .5) * .7, np.broadcast_to(col('14161d'), out.shape))
    # thick, uneven snow on the roof: warm where it faces the sunset, blue where it does not
    slab = shape([(117, 79), (180, 81), (246, 88), (300, 145), (299, 153), (270, 150), (235, 151), (200, 146), (168, 149), (163, 141)], 2.4)
    t = np.clip((iy - 82 - (ix - 117) * .06) / 66, 0, 1)
    paint(slab, mix(np.broadcast_to(col('a9bccf'), out.shape), col('7f97b0'), t) * (1 + .045 * lumps + .015 * grain)[..., None])
    paint(shape([(60, 141), (62, 134), (112, 80), (120, 78), (126, 84), (118, 91), (72, 142)], 2), np.broadcast_to(col('d6cfcd'), out.shape) * (1 + .04 * lumps)[..., None])
    for x in np.arange(172, 296, 5.5):   # icicles
        if r.random() < .5: continue
        n = r.uniform(3, 10); y = 147 + (x - 165) * .035; paint(shape([(x - .9, y), (x + .9, y), (x, y + n)], .2) * .6, np.broadcast_to(col('b9cad9'), out.shape))
    lights = np.zeros((h * K, w * K), np.float32)
    def window(x0, x1, y0, y1, skew=0):
        paint(shape([(x0 - 2.4, y0 - 2.4), (x1 + 2.4, y0 - 2.4 + skew), (x1 + 2.4, y1 + 2.4 + skew), (x0 - 2.4, y1 + 2.4)], .4), np.broadcast_to(col('2a1e1a'), out.shape))
        m = shape([(x0, y0), (x1, y0 + skew), (x1, y1 + skew), (x0, y1)], .4)
        cx, cy = x0 + (x1 - x0) * .42, y0 + (y1 - y0) * .62
        d = np.hypot((ix - cx) / (x1 - x0), (iy - cy) / (y1 - y0))
        curtain = np.clip(1 - np.minimum(ix - x0, x1 - ix) / ((x1 - x0) * .24), 0, 1) * .5 * (.7 + .3 * np.sin(ix * 5))
        paint(m, mix(np.broadcast_to(col('fff0c0'), out.shape), col('d9822f'), np.clip(d * 1.25, 0, 1)) * (1 - curtain)[..., None])
        for a, b, c, e in ((x0 + (x1 - x0) / 2 - .6, y0, x0 + (x1 - x0) / 2 + .6, y1), (x0, (y0 + y1) / 2 - .6, x1, (y0 + y1) / 2 + .6)):
            paint(shape([(a, b), (c, b), (c, e), (a, e)], .3) * .9, np.broadcast_to(col('3a2418'), out.shape))
        paint(shape([(x0 - 3, y1 + 1.5), (x1 + 3, y1 + 1.5 + skew), (x1 + 3, y1 + 5 + skew), (x0 - 3, y1 + 5)], 1), np.broadcast_to(col('c3cbd4'), out.shape))
        lights[:] = np.maximum(lights, m)
    window(100, 124, 152, 175); window(190, 210, 158, 176, .3); window(240, 256, 160, 176, .3)
    paint(shape([(137, 160), (154, 160), (154, 203), (137, 203)], .5), col('2b1d19') * (1 + .16 * noise((9, 1)))[..., None])
    small = lambda v: np.asarray(Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), np.float32) / 255
    x, y = int(.715 * W) - 180, int(.655 * H) - 197
    box = (slice(y, y + h), slice(x, x + w)); a = gaussian_filter(small(alpha), .7)
    c = np.dstack([gaussian_filter(small(out[..., i]), .7) for i in range(3)])
    # the edges are already faded to black, so add instead of mixing, which would leave a dark outline
    haze = a[..., None] * .13
    img[box] = img[box] * (1 - a[..., None]) + c * .87 + col('8b9fb2') * haze
    full = np.zeros((H, W), np.float32); full[box] = small(lights)
    glow_ = gaussian_filter(full, 7) * .75 + gaussian_filter(full, 34) * 1.9
    img = 1 - (1 - img) * (1 - np.clip(glow_, 0, 1)[..., None] * col('ffb050'))
    # two young trees in front of the far end, so it sits among the forest
    d, sn = layer([(.768 * W, .664 * H, .15 * H, 3), (.789 * W, .668 * H, .21 * H, -3)], .8)
    img = mix(img, col('22343f'), np.clip(d * 1.25, 0, .97))
    return mix(img, col('b9cbdb'), np.clip(sn, 0, 1) * .75)

# --- sky: cold above, the last warm light low behind the trees
sky = mix(np.broadcast_to(col('26384d'), (H, W, 3)).copy(), col('5f7890'), ease(.0, .42, Y))
glow = np.exp(-(((X - .56) / .36) ** 2 + ((Y - .56) / .2) ** 2))
sky = mix(sky, col('e3b796'), glow * .85)
clouds = gaussian_filter(fbm(H, W, 14), (10, 90))
img = mix(sky, col('90a3b4'), ease(.35, .8, clouds) * .3 * (1 - ease(.35, .6, Y)))

ridge = lambda x, lo, hi: lo + (hi - lo) * np.abs(x - .5) ** 1.3 * 2.46   # low in the middle, tall at the sides
mist = gaussian_filter(fbm(H, W, 5), 10)
ground = lambda x: .655 + .012 * np.sin(x * 7 + 1) + .006 * np.sin(x * 17)

specs = [  # count, height middle, height side, y offset, colour, snow, blur, fog after
    (150, .10, .17, -.045, '7f8f9f', .25, 2.6, .52),
    (100, .14, .27, -.025, '5d7082', .4, 1.9, .46),
    (58, .17, .40, -.004, '3d5163', .6, 1.3, .36),
    (30, .16, .56, .018, '22343f', .8, .9, .0),
]
for n, lo, hi, off, c, sn, blur, fog in specs:
    xs = np.linspace(-.02, 1.02, n) + rng.uniform(-1.3, 1.3, n) / n
    if off > 0: xs = xs[np.abs(xs - .5) > .23]   # keep the clearing open
    trees = [(x * W, (ground(x) + off) * H, max(.05, ridge(x, lo, hi) * (.45 + .7 * rng.beta(2, 1.6))) * H, rng.uniform(-6, 6)) for x in xs]
    d, s = layer(trees, blur)
    tone = col(c) * (1 + .5 * glow[..., None] * np.array([1, .72, .5]))
    img = mix(img, tone, np.clip(d * 1.25, 0, .97))
    img = mix(img, mix(np.broadcast_to(col('b9cbdb'), (H, W, 3)), col('f0cfb4'), glow * .8), np.clip(s, 0, 1) * sn)
    if off == .018:
        img = add_cabin(img)
    if fog:
        band = np.exp(-((Y - (ground(X) - .01)) / .085) ** 2) * (.55 + .7 * mist)
        img = mix(img, mix(np.broadcast_to(col('9fb2c3'), (H, W, 3)), col('ecc7a9'), glow), np.clip(band * fog * 1.25, 0, .9))

# --- snow field, sampled in perspective so drifts flatten with distance
top = ground(X) + .012 * (fbm(H, W, 9)[H // 2][None, :] - .5)
v = np.clip((Y - top) / (1 - .655), 0, 2)
depth = 1 / (v + .12)
N = 2048; tex = gaussian_filter(fbm(N, N, 10, 6), 1.2, mode='wrap')
u, w_ = (X - .5) * depth * 420 + N / 2, depth * 520
bump = map_coordinates(tex, [w_ % N, u % N], order=1, mode='wrap')
near = np.clip(v * 1.6, 0, 1)
lit = np.gradient(gaussian_filter(bump, 7), axis=1) * 26 + np.gradient(gaussian_filter(bump, 9), axis=0) * -13
lit = lit * near + rng.normal(0, .018, (H, W)) * near
snow = mix(np.broadcast_to(col('a3b6c8'), (H, W, 3)).copy(), col('b3c4d4'), ease(.2, 1, v))
snow = mix(snow, col('f2d3ba'), np.exp(-((X - .56) / .3) ** 2) * (1 - ease(0, .55, v)) * .7)
snow *= (1 + np.clip(lit, -.13, .1))[..., None] * (.96 + .08 * gaussian_filter(bump, 12))[..., None]
lamp = np.exp(-(((X - .715) / .085) ** 2 + ((v - .03) / .13) ** 2)); snow = mix(snow, col('ffc98d'), lamp * .6)
shade = np.exp(-(np.minimum(X, 1 - X) / .17) ** 2) * (1 - ease(.0, .5, v)); snow = mix(snow, col('6d8499'), shade * .5)
img = mix(img, snow, ease(0, .012, Y - top))
edge = np.exp(-((Y - top) / .012) ** 2); img = mix(img, col('c3cfd9'), edge * .35)

img *= (1 - .3 * ease(.45, 1.0, np.hypot((X - .5) * 1.25, (Y - .55))))[..., None]
img += rng.normal(0, .006, (H, W, 1))
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((2000, 1250), Image.LANCZOS).save('back.jpg', quality=80, progressive=True, optimize=True)

# --- front: large out of focus trees for the left and right edges
big = [(-.02 * W, 1.02 * H, 1.1 * H, 20), (1.02 * W, 1.05 * H, 1.15 * H, -25)]
d, s = layer(big, 17)
rgb = mix(np.broadcast_to(col('14222c'), (H, W, 3)).copy(), col('93a9bc'), np.clip(s * .3, 0, 1))
front = Image.fromarray((np.dstack([rgb, np.clip(d * 1.6, 0, 1)]).clip(0, 1) * 255).astype(np.uint8), 'RGBA')
for name, box in (('left', (0, 0, 400, H)), ('right', (W - 400, 0, W, H))):
    front.crop(box).resize((200, H // 2), Image.LANCZOS).save(name + '.webp', quality=70)

# --- slim pines for the best month card, and one with its lights on
W, H = 640, 1240   # spruce and layer paint on this size
def pine(seed, name, lights=False):
    global rng
    rng = np.random.default_rng(seed)
    d, s = layer([(W / 2, H - 40, H - 130, 0)], .9)
    d, s = np.clip(d * 1.25, 0, 1), np.clip(s, 0, 1)
    down = np.linspace(1.12, .8, H)[:, None, None]
    rgb = mix(np.broadcast_to(col('3f6a5c' if lights else '557585'), (H, W, 3)) * down, col('d3deea'), s * .8)
    a = np.maximum(d, s * .9)
    if lights:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        glow = np.zeros((H, W), np.float32)
        for i, t in enumerate(np.linspace(.12, .95, 22)):   # wind down the tree
            cx, cy = W / 2 + np.sin(i * 2.4) * t ** .8 * .15 * H, 90 + t * (H - 160)
            glow = np.maximum(glow, np.exp(-(((x - cx) / 24) ** 2 + ((y - cy) / 18) ** 2) ** 1.5))
        star = Image.new('L', (W, H))
        tips = [(W / 2 + np.sin(k * np.pi / 5) * r * 1.3, 80 - np.cos(k * np.pi / 5) * r) for k, r in enumerate([74, 32] * 5)]
        ImageDraw.Draw(star).polygon(tips, fill=255); star = gaussian_filter(np.asarray(star, np.float32) / 255, 1.5)
        halo = np.clip(gaussian_filter(glow, 16) * .9 + gaussian_filter(star, 26) * 1.1, 0, .6)
        rgb, a = mix(rgb, col('ffbe6b'), halo), np.maximum(a, halo)
        rgb, a = mix(rgb, col('ffe2a6'), np.maximum(glow, star)), np.maximum(a, np.maximum(glow, star))
    out = Image.fromarray((np.dstack([rgb, a]).clip(0, 1) * 255).astype(np.uint8), 'RGBA')
    out.resize((200, 520), Image.LANCZOS).save(name + '.webp', quality=84)   # squeezed, so twelve fit in a row
pine(3, 'pine'); pine(8, 'pine-tall'); pine(8, 'pine-lit', True)
