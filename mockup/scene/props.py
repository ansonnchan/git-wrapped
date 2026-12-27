"""Paints the loading scene's props: snowball, snowman face, arm, hat, tractor, wheel and the flattened pile."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

K = 3
rng = np.random.default_rng(4)
col = lambda h: np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255

class Paint:
    """Soft-edged shapes, lit from above, darker towards their edges and slightly uneven."""
    def __init__(self, w, h):
        self.w, self.h, s = w, h, (h * K, w * K)
        self.y, self.x = np.mgrid[0:s[0], 0:s[1]].astype(np.float32) / K
        self.rgb, self.a = np.zeros((*s, 3), np.float32), np.zeros(s, np.float32)
        n = lambda b: (lambda v: (v - v.mean()) / v.std())(gaussian_filter(rng.random(s), b))
        self.lumps, self.grit, self.wob = n(8 * K), n(1.2 * K), (n(9 * K), n(9 * K))

    def mask(self, pts=None, box=None, rough=0.):
        m = Image.new('L', (self.w * K, self.h * K)); d = ImageDraw.Draw(m)
        if box: d.ellipse([v * K for v in box], fill=255)
        else: d.polygon([(x * K, y * K) for x, y in pts], fill=255)
        m = np.asarray(m, np.float32) / 255
        if rough:
            m = map_coordinates(m, [self.y * K + self.wob[0] * rough * K, self.x * K + self.wob[1] * rough * K], order=1)
        return gaussian_filter(m, .45 * K)

    def put(self, m, colour, edge=6., light=.25, tex=.05, alpha=1.):
        ys = np.where(m.max(1) > .5)[0]; top, bot = ys[0] / K, ys[-1] / K + 1
        t = np.clip((self.y - top) / (bot - top), 0, 1)
        inner = np.clip(gaussian_filter(m, edge * K) * 2 - 1, 0, 1) if edge else 1
        c = col(colour) * ((1 + light * (1 - 2 * t)) * (.55 + .45 * inner) * (1 + tex * self.lumps + tex * .5 * self.grit))[..., None]
        m = m * alpha
        self.rgb = self.rgb * (1 - m[..., None]) + c * m[..., None]
        self.a = self.a + m * (1 - self.a)

    def save(self, name):
        rgb = self.rgb / np.maximum(self.a, 1e-3)[..., None]
        im = Image.fromarray((np.dstack([rgb, self.a]).clip(0, 1) * 255).astype(np.uint8), 'RGBA')
        im.resize((self.w, self.h), Image.LANCZOS).save(name + '.webp', quality=82)

# a lumpy snowball, evenly lit because it rolls; the page lays the shading over it
p = Paint(260, 260)
p.put(p.mask(box=(8, 8, 252, 252), rough=2.2), 'cfdae4', edge=0, light=0, tex=.045)
for _ in range(26):
    a, r, s = rng.uniform(0, 6.28), rng.uniform(0, 100), rng.uniform(9, 24)
    x, y = 130 + r * np.cos(a), 130 + r * np.sin(a)
    p.put(p.mask(box=(x - s, y - s * .5, x + s, y + s * .5), rough=3), rng.choice(['bccbd9', 'e2e9f0']), edge=0, light=0, alpha=.35)
p.save('ball')

p = Paint(160, 110)   # coal eyes and smile, carrot nose
for x, y, s in ((52, 34, 8), (104, 33, 8.5), (40, 72, 4.5), (56, 84, 4.8), (76, 89, 5), (97, 85, 4.6), (113, 74, 4.8)):
    p.put(p.mask(box=(x - s, y - s, x + s, y + s), rough=.8), '252a33', edge=2, light=.5)
p.put(p.mask([(72, 46), (84, 44), (138, 60), (82, 65), (72, 60)], rough=.7), 'cf7534', edge=3, light=.3, tex=.08)
p.save('face')

p = Paint(200, 130)   # a twig arm reaching up to the right, mirrored for the other side
twig = lambda x0, y0, x1, y1, a, b: [(x0, y0 - a), (x1, y1 - b), (x1 + 1, y1 + b), (x0, y0 + a)]
for t in (twig(6, 112, 96, 74, 6.5, 5), twig(94, 74, 184, 30, 5, 2.4), twig(120, 62, 142, 14, 3.6, 1.6), twig(138, 53, 190, 62, 3.4, 1.5), twig(62, 88, 74, 56, 3, 1.4)):
    p.put(p.mask(t, rough=1.1), '4a382e', edge=1.6, light=.25, tex=.14)
for t in (twig(30, 97, 84, 74, 1.6, 1.2), twig(104, 64, 160, 37, 1.5, .9)):
    p.put(p.mask(t, rough=.8), 'd3dee8', edge=0, light=.1, alpha=.85)
p.save('arm')

p = Paint(520, 340)   # tractor, driving left with a snow blade in front
r = lambda x0, y0, x1, y1, s=0: [(x0 + s, y0), (x1 + s, y0), (x1, y1), (x0, y1)]
p.put(p.mask(r(66, 214, 180, 226)), '2b2f36'); p.put(p.mask(r(84, 250, 190, 262)), '2b2f36')
p.put(p.mask([(190, 228), (440, 218), (440, 270), (190, 272)]), '23272e')
p.put(p.mask(r(214, 78, 226, 176)), '3a3e45', edge=2); p.put(p.mask(r(210, 70, 230, 80)), '2a2d33', edge=2)
p.put(p.mask([(150, 168), (166, 156), (330, 150), (330, 236), (154, 236)]), 'a03230', edge=9, light=.32)
for i in range(6): p.put(p.mask(r(196 + i * 14, 180, 203 + i * 14, 216)), '55201f', edge=1.5, light=.1)
p.put(p.mask([(146, 172), (156, 166), (156, 232), (146, 230)]), '3b2526', edge=2)
p.put(p.mask([(312, 58), (430, 58), (446, 232), (306, 232)]), '8c2b2a', edge=8, light=.3)
p.put(p.mask([(322, 72), (372, 72), (372, 150), (317, 150)]), 'f0b768', edge=9, light=.18, tex=.03)
p.put(p.mask([(381, 72), (420, 72), (428, 150), (381, 150)]), 'd99a50', edge=9, light=.18, tex=.03)
p.put(p.mask([(298, 46), (440, 46), (446, 62), (294, 62)]), '6f2423', edge=3)
p.put(p.mask([(300, 48), (318, 34), (420, 32), (444, 48), (430, 53), (318, 53)], rough=2), 'd5e0ea', edge=6, light=.12)
p.put(p.mask([(160, 160), (180, 150), (300, 145), (312, 151), (300, 157), (190, 162)], rough=1.6), 'c6d3df', edge=4, light=.12)
p.put(p.mask([(336, 176), (362, 146), (454, 146), (480, 182), (464, 188), (444, 162), (370, 162), (348, 188)]), 'a03230', edge=4)
p.put(p.mask(box=(148, 176, 170, 200)), 'ffe2a0', edge=3, light=.1)
# the blade: a tall curved plate seen from a little in front, bright worn edge at the bottom
p.put(p.mask([(58, 172), (76, 166), (66, 200), (64, 240), (72, 276), (88, 304), (70, 304)]), '2c3239', edge=3)
p.put(p.mask([(6, 184), (62, 170), (52, 204), (50, 242), (58, 278), (74, 302), (10, 308), (2, 276), (0, 230)]), '66737f', edge=7, light=.34, tex=.06)
p.put(p.mask([(6, 184), (62, 170), (59, 181), (4, 196)]), 'd0a53c', edge=2, light=.1)
p.put(p.mask([(8, 296), (70, 291), (76, 304), (10, 309)]), 'aab4bd', edge=2, light=.1)
p.put(p.mask([(4, 184), (18, 175), (44, 170), (64, 168), (62, 174), (30, 181), (8, 188)], rough=1.2), 'd5e0ea', edge=3, light=.1)
p.save('tractor')

p = Paint(180, 180)   # one wheel, used twice
for i in range(18):
    a = i / 18 * 6.283; c, s = np.cos(a), np.sin(a)
    p.put(p.mask([(90 + 86 * np.cos(a + o) if k else 90 + 70 * np.cos(a + o), 90 + 86 * np.sin(a + o) if k else 90 + 70 * np.sin(a + o)) for o, k in ((-.1, 0), (-.06, 1), (.11, 1), (.1, 0))]), '20242b', edge=0, light=0)
p.put(p.mask(box=(12, 12, 168, 168)), '2b3038', edge=5, light=0, tex=.1)
p.put(p.mask(box=(44, 44, 136, 136)), 'c0a24e', edge=6, light=0)
p.put(p.mask(box=(58, 58, 122, 122)), '8d7436', edge=5, light=0)
for i in range(6):
    a = i / 6 * 6.283; x, y = 90 + 23 * np.cos(a), 90 + 23 * np.sin(a)
    p.put(p.mask(box=(x - 4, y - 4, x + 4, y + 4)), '3a3426', edge=0, light=0)
p.put(p.mask(box=(78, 78, 102, 102)), 'c9ad5c', edge=3, light=0)
p.save('wheel')

p = Paint(420, 124)   # what is left of the snowman
p.put(p.mask([(8, 100), (40, 84), (92, 76), (130, 56), (190, 50), (240, 38), (292, 58), (338, 74), (388, 86), (414, 100), (330, 107), (90, 107)], rough=4), 'c9d5e0', edge=4, light=.16, tex=.04)
for x, y, s in ((70, 84, 19), (150, 62, 24), (258, 56, 27), (342, 84, 18), (205, 82, 22), (110, 94, 13), (300, 92, 14)):
    p.put(p.mask(box=(x - s, y - s * .8, x + s, y + s * .8), rough=2.4), 'd6e0e9', edge=6, light=.2, tex=.04)
for x, y in ((178, 74), (284, 86)): p.put(p.mask(box=(x - 5, y - 5, x + 5, y + 5), rough=.8), '252a33', edge=1.5)
p.put(p.mask([(120, 86), (128, 80), (164, 98), (122, 95)], rough=.6), 'cf7534', edge=2)
p.save('pile')

# a spare of his own hat, cut from the mascot along the bottom of the brim
hat = Image.open('../../public/mascot/mascot-deadpan.png').convert('RGBA')
cut = Image.new('L', hat.size)
ImageDraw.Draw(cut).polygon([(0, 300), (134, 300), (136, 271), (200, 240), (300, 205), (400, 191), (455, 197), (494, 221), (510, 190), (510, 0), (0, 0)], fill=255)
hat.putalpha(Image.fromarray((np.asarray(hat.getchannel('A'), np.uint16) * np.asarray(cut) // 255).astype(np.uint8)))
hat.crop((30, 25, 505, 300)).resize((238, 138), Image.LANCZOS).save('hat.webp', quality=86)
