#!/usr/bin/env python3
"""Astral Age Sprint — procedural generator for the pilot video.

Everything is drawn from scratch with PIL/numpy: no borrowed art, music,
footage or fonts beyond the system DejaVu face used for the title cards.
The video is 60 s, 1080x1920, 24 fps, 8 shots of 7.5 s each. The same
hooded traveller opens shot 1 and returns in shot 8.

Audio is synthesized with numpy: pad chords, a pentatonic pluck arpeggio,
a sub bass and shimmer noise — no samples.
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
DUR = 60.0
NFRAMES = int(FPS * DUR)          # 1440
SHOTS = 8
SHOT_FRAMES = NFRAMES // SHOTS    # 180 frames = 7.5 s per shot

OUT = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(OUT, "frames")
os.makedirs(FRAMES_DIR, exist_ok=True)

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_MED = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size, bold=True):
    return ImageFont.truetype(FONT_BIG if bold else FONT_MED, size)


# ---------------------------------------------------------------- helpers
def vgrad(w, h, stops):
    """Vertical gradient. stops: list of (pos 0..1, (r,g,b))."""
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        xs = [s[0] for s in stops]
        vs = [s[1][c] for s in stops]
        arr[:, :, c] = np.interp(ys, xs, vs)[:, None]
    return Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")


def glow_spot(layer, cx, cy, r, color, peak=200):
    """Soft radial glow painted onto an RGBA layer."""
    x0, y0 = max(0, int(cx - r)), max(0, int(cy - r))
    x1, y1 = min(layer.width, int(cx + r)), min(layer.height, int(cy + r))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** 2.2 * peak
    ov = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    ov[..., 0], ov[..., 1], ov[..., 2] = color
    ov[..., 3] = a.astype(np.uint8)
    layer.alpha_composite(Image.fromarray(ov, "RGBA"), (x0, y0))


def nebula(base, blobs, blur=90):
    """Airbrushed nebula clouds. blobs: (x, y, r, (r,g,b), alpha)."""
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for (x, y, r, col, a) in blobs:
        for k in range(5, 0, -1):
            rr = r * k / 5
            d.ellipse([x - rr, y - rr, x + rr, y + rr],
                      fill=col + (int(a * (6 - k) / 5),))
    ov = ov.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(ov)


def make_stars(seed, n, w, h, ymin=0, ymax=None):
    rng = random.Random(seed)
    ymax = ymax or h
    return [(rng.uniform(0, w), rng.uniform(ymin, ymax),
             rng.uniform(0.6, 2.4), rng.uniform(0.5, 2.5),
             rng.uniform(0, 6.28)) for _ in range(n)]


def draw_stars(img, stars, t, bright=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    for (x, y, r, speed, ph) in stars:
        a = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * speed + ph))
        v = int(255 * a * bright)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, v))
        if r > 1.6:
            d.line([x - r * 2.2, y, x + r * 2.2, y], fill=(255, 255, 255, v // 3), width=1)
            d.line([x, y - r * 2.2, x, y + r * 2.2], fill=(255, 255, 255, v // 3), width=1)


def chrome_fill(size, angle=90):
    """Vertical chrome gradient strip used as fill via a mask."""
    g = vgrad(size[0], size[1], [
        (0.00, (8, 10, 26)), (0.18, (120, 130, 160)), (0.32, (235, 240, 250)),
        (0.45, (90, 100, 130)), (0.58, (210, 220, 235)), (0.72, (60, 70, 105)),
        (0.86, (190, 200, 220)), (1.00, (16, 18, 40))])
    return g


def poly_chrome(base, pts, bbox):
    """Fill a polygon with the chrome gradient."""
    grad = chrome_fill((bbox[2] - bbox[0], bbox[3] - bbox[1]))
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    base.paste(grad, (bbox[0], bbox[1]), mask.crop(bbox))


def sigil_layer(size, color=(255, 214, 130), line=5):
    """A glowing magic circle: rings, ticks, triangle, rune dashes."""
    s = size
    lay = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = s // 2
    for r, w in ((s * 0.48, line), (s * 0.42, 2), (s * 0.30, line),
                 (s * 0.16, 2)):
        d.ellipse([c - r, c - r, c + r, c + r], outline=color + (255,), width=w)
    # tick marks around the outer ring
    for k in range(36):
        a = math.radians(k * 10)
        r0, r1 = s * 0.44, s * 0.48
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a),
                c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=color + (255,), width=3)
    # inner triangle + circle
    tri = []
    for k in range(3):
        a = math.radians(-90 + k * 120)
        tri.append((c + s * 0.30 * math.cos(a), c + s * 0.30 * math.sin(a)))
    d.polygon(tri, outline=color + (255,), width=line)
    d.ellipse([c - s * 0.10, c - s * 0.10, c + s * 0.10, c + s * 0.10],
              outline=color + (255,), width=3)
    # rune dashes on the middle ring
    for k in range(12):
        a = math.radians(k * 30 + 15)
        r = s * 0.36
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        d.line([x - 8, y, x + 8, y], fill=color + (255,), width=4)
    glow = lay.filter(ImageFilter.GaussianBlur(10))
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(lay)
    return out


def traveller_layer(height, staff=True, robe=(26, 20, 58),
                    rim=(168, 130, 255), eye=(120, 240, 255)):
    """The hooded traveller, drawn from scratch. Origin: feet centre.
    Returns an RGBA layer of size (height*0.9, height*1.15) with the
    figure's feet at (w/2, h-8)."""
    s = float(height)
    w = int(s * 0.95)
    h = int(s * 1.18)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx = w / 2
    feet = h - 10
    # --- rim-light silhouette behind the cloak
    rim_poly = [(cx - s * 0.17, feet - s * 0.80), (cx + s * 0.17, feet - s * 0.80),
                (cx + s * 0.14, feet - s * 0.46), (cx + s * 0.31, feet - s * 0.02),
                (cx + s * 0.24, feet), (cx - s * 0.24, feet),
                (cx - s * 0.31, feet - s * 0.02), (cx - s * 0.14, feet - s * 0.46)]
    d.polygon([(x + 5, y) for x, y in rim_poly], fill=rim + (255,))
    # --- cloak
    d.polygon(rim_poly, fill=robe + (255,))
    # cloak folds
    for fx, fw in ((-0.14, 4), (0.0, 5), (0.13, 4)):
        d.line([cx + fx * s, feet - s * 0.44, cx + fx * s * 1.35, feet - s * 0.04],
               fill=(12, 9, 32, 255), width=fw)
    # --- gold belt
    d.line([cx - s * 0.145, feet - s * 0.46, cx + s * 0.145, feet - s * 0.46],
           fill=(255, 214, 130, 255), width=7)
    d.ellipse([cx - 9, feet - s * 0.46 - 9, cx + 9, feet - s * 0.46 + 9],
              fill=(255, 214, 130, 255))
    # --- hood: pointed cowl + dark face void
    d.ellipse([cx - s * 0.155, feet - s * 1.06, cx + s * 0.155, feet - s * 0.76],
              fill=robe + (255,))
    d.polygon([(cx - s * 0.10, feet - s * 1.02), (cx + s * 0.10, feet - s * 1.02),
               (cx, feet - s * 1.16)], fill=robe + (255,))
    d.ellipse([cx - s * 0.105, feet - s * 1.03, cx + s * 0.105, feet - s * 0.80],
              fill=(5, 4, 16, 255))
    # --- glowing star eyes
    for ex in (-0.038, 0.038):
        exx, eyy = cx + ex * s, feet - s * 0.915
        glow_spot(lay, exx, eyy, 16, eye, peak=180)
        d.ellipse([exx - 4, eyy - 4, exx + 4, eyy + 4], fill=eye + (255,))
    # --- staff with glowing orb
    if staff:
        sx0, sy0 = cx + s * 0.30, feet - s * 0.06
        sx1, sy1 = cx + s * 0.36, feet - s * 1.08
        d.line([sx0, sy0, sx1, sy1], fill=(200, 170, 120, 255), width=8)
        glow_spot(lay, sx1, sy1, 46, (150, 220, 255), peak=220)
        d.ellipse([sx1 - 13, sy1 - 13, sx1 + 13, sy1 + 13],
                  fill=(190, 235, 255, 255))
        d.ellipse([sx1 - 6, sy1 - 6, sx1 + 6, sy1 + 6], fill=(255, 255, 255, 255))
    return lay


def title_text(base, text, y, size=92, color=(255, 240, 200), glow=(255, 180, 90)):
    """Centred glowing title with wide letter spacing."""
    f = font(size)
    spaced = " ".join(list(text))
    d = ImageDraw.Draw(base, "RGBA")
    tw = d.textlength(spaced, font=f)
    x = (W - tw) / 2
    glow_lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_lay)
    gd.text((x, y), spaced, font=f, fill=glow + (255,))
    glow_lay = glow_lay.filter(ImageFilter.GaussianBlur(14))
    base.alpha_composite(glow_lay)
    d.text((x, y), spaced, font=f, fill=color + (255,))
    return y + size + 10

# ---------------------------------------------------------------- shots
# Each shot builder returns a static 1080x1920 RGBA base. Animation is
# applied per frame in ANIMS[shot]: stars twinkle, sigils turn, the
# traveller breathes. Sampling times (i+0.5)*60/8 fall mid-shot, so every
# still is a real played frame of its shot.

def shot1_base():
    img = vgrad(W, H, [(0.0, (10, 6, 34)), (0.45, (38, 16, 74)),
                        (0.75, (96, 30, 96)), (1.0, (16, 8, 40))])
    nebula(img, [(200, 420, 420, (150, 60, 180), 90),
                 (880, 300, 380, (60, 120, 220), 80),
                 (540, 700, 500, (220, 90, 140), 70),
                 (120, 900, 300, (90, 60, 160), 60)])
    d = ImageDraw.Draw(img, "RGBA")
    # ringed chrome planet, upper right
    px, py, pr = 760, 560, 250
    glow_spot(img, px, py, pr + 160, (140, 90, 220), peak=120)
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(52, 48, 96, 255))
    d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=(200, 190, 255, 255), width=4)
    # planet bands
    for k, col in enumerate([(90, 80, 150), (150, 120, 200), (70, 60, 120)]):
        yy = py - pr + 60 + k * 90
        d.chord([px - pr, py - pr, px + pr, py + pr], 200, 340,
                fill=col + (160,))
    # ring
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([px - pr - 190, py - 46, px + pr + 190, py + 46],
               outline=(255, 210, 150, 220), width=14)
    rd.ellipse([px - pr - 150, py - 30, px + pr + 150, py + 30],
               outline=(190, 200, 255, 160), width=6)
    ring = ring.rotate(-14, center=(px, py), resample=Image.BICUBIC)
    img.alpha_composite(ring)
    # cliff silhouette at the bottom
    d.polygon([(0, 1920), (0, 1620), (180, 1560), (420, 1640), (640, 1580),
               (860, 1660), (1080, 1600), (1080, 1920)], fill=(10, 6, 26, 255))
    d.line([(0, 1620), (180, 1560), (420, 1640), (640, 1580), (860, 1660),
            (1080, 1600)], fill=(150, 110, 220, 255), width=3)
    # traveller standing on the cliff, large, centre-left
    tr = traveller_layer(760, staff=True)
    img.alpha_composite(tr, (300, 1920 - 760 - 260))
    title_text(img, "ASTRAL AGE", 150, size=96)
    return img


def shot2_base():
    img = vgrad(W, H, [(0.0, (6, 8, 40)), (0.5, (24, 20, 80)),
                        (1.0, (8, 4, 30))])
    nebula(img, [(540, 300, 420, (80, 60, 190), 80),
                 (150, 700, 300, (200, 80, 160), 60)])
    d = ImageDraw.Draw(img, "RGBA")
    # neon grid floor, perspective
    horizon = 1180
    for k in range(14):
        y = horizon + int((H - horizon) * (k / 13) ** 1.8)
        d.line([(0, y), (W, y)], fill=(90, 220, 255, 130), width=2)
    for k in range(-6, 7):
        x0 = 540 + k * 40
        d.line([(x0, horizon), (540 + k * 260, H)], fill=(90, 220, 255, 110), width=2)
    # chrome pyramids flanking a bridge
    poly_chrome(img, [(120, 1180), (300, 760), (480, 1180)], (120, 760, 480, 1180))
    poly_chrome(img, [(600, 1180), (780, 760), (960, 1180)], (600, 760, 960, 1180))
    d.line([(120, 1180), (300, 760), (480, 1180)], fill=(255, 255, 255, 200), width=3)
    d.line([(600, 1180), (780, 760), (960, 1180)], fill=(255, 255, 255, 200), width=3)
    # glowing sigil floating mid-air
    sg = sigil_layer(300, color=(120, 230, 255))
    img.alpha_composite(sg, (390, 300))
    # traveller mid-bridge, walking away
    tr = traveller_layer(520, staff=True)
    img.alpha_composite(tr, (430, 1920 - 520 - 330))
    return img


def shot3_base():
    img = vgrad(W, H, [(0.0, (12, 4, 44)), (0.5, (52, 20, 96)),
                        (1.0, (10, 6, 34))])
    nebula(img, [(300, 500, 380, (160, 70, 200), 80),
                 (850, 900, 360, (60, 140, 220), 70)])
    d = ImageDraw.Draw(img, "RGBA")
    # floating faceted crystals
    rng = random.Random(7)
    for _ in range(7):
        cx = rng.uniform(120, 960)
        cy = rng.uniform(250, 1150)
        s = rng.uniform(90, 260)
        pts = [(cx, cy - s), (cx + s * 0.45, cy - s * 0.2), (cx + s * 0.3, cy + s * 0.7),
               (cx, cy + s), (cx - s * 0.3, cy + s * 0.7), (cx - s * 0.45, cy - s * 0.2)]
        poly_chrome(img, pts, (int(cx - s * 0.5), int(cy - s), int(cx + s * 0.5), int(cy + s)))
        d.polygon(pts, outline=(200, 240, 255, 220), width=3)
        glow_spot(img, cx, cy, int(s * 0.8), (140, 120, 255), peak=70)
    # crystal ground
    d.polygon([(0, 1920), (0, 1560), (260, 1480), (540, 1560), (800, 1500),
               (1080, 1580), (1080, 1920)], fill=(14, 8, 38, 255))
    # traveller reaching toward a crystal
    tr = traveller_layer(560, staff=False)
    img.alpha_composite(tr, (400, 1920 - 560 - 330))
    glow_spot(img, 700, 700, 200, (120, 230, 255), peak=110)
    return img


def shot4_base():
    img = vgrad(W, H, [(0.0, (20, 8, 50)), (0.45, (90, 30, 120)),
                        (1.0, (10, 6, 34))])
    nebula(img, [(540, 600, 520, (230, 110, 170), 90),
                 (200, 300, 300, (120, 80, 220), 70)])
    d = ImageDraw.Draw(img, "RGBA")
    # big spell sigil behind the traveller
    sg = sigil_layer(900, color=(255, 214, 130))
    img.alpha_composite(sg, (90, 420))
    sg2 = sigil_layer(560, color=(140, 230, 255))
    img.alpha_composite(sg2, (260, 590))
    # starburst rays
    for k in range(24):
        a = math.radians(k * 15)
        x0, y0 = 540 + 420 * math.cos(a), 870 + 420 * math.sin(a)
        x1, y1 = 540 + 700 * math.cos(a), 870 + 700 * math.sin(a)
        d.line([x0, y0, x1, y1], fill=(255, 230, 160, 70), width=6)
    # ground
    d.polygon([(0, 1920), (0, 1640), (1080, 1640), (1080, 1920)], fill=(12, 6, 30, 255))
    # traveller centre, staff raised (orb glow at top)
    tr = traveller_layer(780, staff=True)
    img.alpha_composite(tr, (300, 1920 - 780 - 260))
    glow_spot(img, 588, 1920 - 780 - 260 + 40, 260, (255, 220, 150), peak=130)
    return img


def shot5_base():
    img = vgrad(W, H, [(0.0, (16, 8, 52)), (0.42, (120, 40, 110)),
                        (0.62, (235, 90, 120)), (0.75, (255, 170, 90)),
                        (1.0, (20, 8, 40))])
    d = ImageDraw.Draw(img, "RGBA")
    # 80s striped sun
    sx, sy, sr = 540, 830, 300
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 190, 80, 255))
    for k in range(6):
        yy = sy + 20 + k * 34
        sd.rectangle([sx - sr, yy, sx + sr, yy + 10 + k * 5], fill=(0, 0, 0, 0))
    # cut slats with sky colour
    slat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sld = ImageDraw.Draw(slat)
    for k in range(6):
        yy = sy + 20 + k * 34
        sld.rectangle([sx - sr, yy, sx + sr, yy + 10 + k * 5],
                      fill=(120, 40, 110, 255))
    sun.alpha_composite(slat)
    glow_spot(sun, sx, sy, sr + 180, (255, 140, 90), peak=110)
    img.alpha_composite(sun)
    # chrome pyramids on the horizon
    poly_chrome(img, [(60, 1230), (280, 820), (500, 1230)], (60, 820, 500, 1230))
    poly_chrome(img, [(580, 1230), (800, 820), (1020, 1230)], (580, 820, 1020, 1230))
    # grid floor
    horizon = 1230
    for k in range(12):
        y = horizon + int((H - horizon) * (k / 11) ** 1.7)
        d.line([(0, y), (W, y)], fill=(255, 120, 180, 140), width=2)
    for k in range(-6, 7):
        d.line([(540 + k * 44, horizon), (540 + k * 280, H)],
               fill=(255, 120, 180, 110), width=2)
    # traveller small, watching the sun
    tr = traveller_layer(430, staff=False)
    img.alpha_composite(tr, (455, 1920 - 430 - 300))
    return img


def shot6_base():
    img = vgrad(W, H, [(0.0, (8, 6, 38)), (0.5, (44, 18, 88)),
                        (1.0, (10, 6, 30))])
    nebula(img, [(540, 400, 460, (90, 90, 230), 90),
                 (180, 1000, 320, (220, 90, 160), 60)])
    d = ImageDraw.Draw(img, "RGBA")
    # giant portal ring
    px, py, pr = 540, 820, 380
    glow_spot(img, px, py, pr + 220, (120, 220, 255), peak=140)
    d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=(160, 230, 255, 255), width=16)
    d.ellipse([px - pr + 40, py - pr + 40, px + pr - 40, py + pr - 40],
              outline=(255, 220, 150, 200), width=6)
    # portal interior: swirling nebula disc
    disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nebula(disc, [(px, py, pr - 60, (90, 60, 200), 120),
                  (px - 120, py - 100, 180, (200, 90, 180), 110),
                  (px + 130, py + 110, 170, (60, 160, 230), 110)])
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([px - pr + 24, py - pr + 24, px + pr - 24, py + pr - 24],
                                 fill=255)
    img.paste(disc, (0, 0), mask)
    # steps up to the portal
    for k, yy in enumerate((1560, 1640, 1720, 1800)):
        d.rectangle([120 + k * 40, yy, 960 - k * 40, yy + 80], fill=(18, 10, 44, 255),
                    outline=(140, 120, 220, 160))
    # traveller at the foot of the steps
    tr = traveller_layer(600, staff=True)
    img.alpha_composite(tr, (390, 1920 - 600 - 200))
    return img


def shot7_base():
    img = vgrad(W, H, [(0.0, (6, 6, 30)), (0.5, (26, 16, 70)),
                        (1.0, (10, 6, 34))])
    nebula(img, [(800, 500, 400, (140, 70, 200), 80),
                 (250, 900, 320, (60, 120, 220), 70)])
    d = ImageDraw.Draw(img, "RGBA")
    # constellation wheel
    cx, cy = 540, 640
    wheel = sigil_layer(760, color=(150, 220, 255))
    img.alpha_composite(wheel, (cx - 380, cy - 380))
    rng = random.Random(21)
    pts = []
    for _ in range(9):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(60, 330)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=(180, 230, 255, 180), width=3)
    for (x, y) in pts:
        glow_spot(img, x, y, 26, (190, 235, 255), peak=200)
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 255, 255, 255))
    # ground first, then the traveller in front of it
    d.polygon([(0, 1920), (0, 1620), (1080, 1620), (1080, 1920)], fill=(10, 6, 28, 255))
    # traveller looking up, hand raised (staff planted)
    tr = traveller_layer(620, staff=True)
    img.alpha_composite(tr, (380, 1920 - 620 - 300))
    return img


def shot8_base():
    img = vgrad(W, H, [(0.0, (14, 8, 44)), (0.45, (70, 30, 110)),
                        (0.75, (235, 120, 130)), (1.0, (20, 8, 42))])
    nebula(img, [(250, 420, 420, (220, 110, 160), 90),
                 (850, 350, 380, (110, 90, 230), 80),
                 (540, 750, 480, (255, 150, 120), 70)])
    d = ImageDraw.Draw(img, "RGBA")
    # dawn horizon glow
    glow_spot(img, 540, 1250, 700, (255, 150, 100), peak=120)
    # ringed planet again, smaller, far away
    px, py, pr = 820, 480, 150
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(60, 54, 110, 255))
    d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=(210, 200, 255, 255), width=3)
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([px - pr - 110, py - 26, px + pr + 110, py + 26],
                                 outline=(255, 210, 150, 200), width=9)
    ring = ring.rotate(-14, center=(px, py), resample=Image.BICUBIC)
    img.alpha_composite(ring)
    # cliff, same silhouette family as shot 1
    d.polygon([(0, 1920), (0, 1620), (180, 1560), (420, 1640), (640, 1580),
               (860, 1660), (1080, 1600), (1080, 1920)], fill=(10, 6, 26, 255))
    d.line([(0, 1620), (180, 1560), (420, 1640), (640, 1580), (860, 1660),
            (1080, 1600)], fill=(255, 170, 130, 255), width=3)
    # the traveller returns, same figure, same pose, facing the dawn
    tr = traveller_layer(760, staff=True)
    img.alpha_composite(tr, (300, 1920 - 760 - 260))
    title_text(img, "ASTRAL AGE", 150, size=96)
    f = font(44, bold=False)
    d2 = ImageDraw.Draw(img, "RGBA")
    sub = "E P I S O D E   O N E"
    tw = d2.textlength(sub, font=f)
    d2.text(((W - tw) / 2, 280), sub, font=f, fill=(255, 230, 190, 255))
    return img


BASES = [shot1_base, shot2_base, shot3_base, shot4_base,
         shot5_base, shot6_base, shot7_base, shot8_base]

# ---------------------------------------------------------------- animation
# Per-shot star fields (seeded, deterministic).
STAR_FIELDS = [make_stars(100 + i, 260, W, H, ymin=0, ymax=1500) for i in range(SHOTS)]
# Rotating sigils per shot: (centre x, y, size, colour, speed)
SIGILS = {
    1: [(540, 450, 300, (120, 230, 255), 0.25)],
    6: [(540, 640, 760, (150, 220, 255), 0.2)],
}


_BASE_CACHE = {}


def get_base(shot):
    if shot not in _BASE_CACHE:
        _BASE_CACHE[shot] = BASES[shot]()
    return _BASE_CACHE[shot]


_SIGIL_CACHE = {}


def get_sigil(shot, idx, size, col):
    key = (shot, idx)
    if key not in _SIGIL_CACHE:
        _SIGIL_CACHE[key] = sigil_layer(size, color=col)
    return _SIGIL_CACHE[key]


def render_frame(gf):
    """Render global frame gf (0..1439) as a 1080x1920 RGBA image."""
    shot = min(SHOTS - 1, gf // SHOT_FRAMES)
    lf = gf % SHOT_FRAMES
    t = lf / FPS                    # seconds into the shot
    gt = gf / FPS                   # seconds into the video
    base = get_base(shot)
    # slow push-in: zoom 1.00 -> 1.06 with a slight drift
    z = 1.0 + 0.06 * (lf / SHOT_FRAMES)
    zw, zh = int(W * z), int(H * z)
    frame = base.resize((zw, zh), Image.LANCZOS)
    ox = (zw - W) // 2 + int(8 * math.sin(lf * 0.01 + shot))
    oy = (zh - H) // 2
    frame = frame.crop((ox, oy, ox + W, oy + H))
    # twinkling stars
    draw_stars(frame, STAR_FIELDS[shot], gt)
    # rotating sigils (cached layers, rotated per frame)
    for si, (cx, cy, size, col, speed) in enumerate(SIGILS.get(shot, [])):
        sg = get_sigil(shot, si, size, col)
        sg = sg.rotate(gt * 18 * speed, resample=Image.BICUBIC, center=(size / 2, size / 2))
        frame.alpha_composite(sg, (int(cx - size / 2), int(cy - size / 2)))
    # gentle vertical breathing of the whole frame is faked by a 2px
    # sinusoidal crop offset already applied above via ox; keep it simple.
    return frame.convert("RGB")


# ---------------------------------------------------------------- audio
def synth_audio(path):
    """60 s of original synth: pad chords + pluck arpeggio + sub + shimmer."""
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n) / sr
    out = np.zeros(n)
    # chord roots (Hz) and triads, one chord per 15 s
    chords = [
        (110.00, [220.00, 261.63, 329.63]),   # A minor
        (87.31, [174.61, 220.00, 261.63]),    # F major
        (130.81, [261.63, 329.63, 392.00]),   # C major
        (98.00, [196.00, 246.94, 293.66]),    # G major
    ]
    for ci, (root, notes) in enumerate(chords):
        seg = slice(int(ci * 15 * sr), int((ci + 1) * 15 * sr))
        tt = t[seg] - ci * 15
        env = np.minimum(1.0, tt / 2.5) * np.minimum(1.0, (15 - tt) / 3.0)
        env = np.clip(env, 0, 1) ** 1.5
        pad = np.zeros_like(tt)
        for f0 in notes:
            for mult, amp in ((1, 0.30), (2, 0.12), (3, 0.05)):
                pad += amp * np.sin(2 * np.pi * f0 * mult * tt + 0.3 * ci)
                pad += amp * 0.4 * np.sin(2 * np.pi * f0 * mult * 1.003 * tt)
        out[seg] += pad * env * 0.5
        out[seg] += 0.22 * np.sin(2 * np.pi * root * 0.5 * tt) * env  # sub
    # pentatonic pluck arpeggio, one note every 0.5 s
    scale = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    rng = random.Random(42)
    for k in range(int(DUR / 0.5)):
        f0 = scale[rng.randrange(len(scale))]
        s0 = int(k * 0.5 * sr)
        ln = int(0.45 * sr)
        tt = np.arange(ln) / sr
        decay = np.exp(-tt * 6.0)
        note = (np.sin(2 * np.pi * f0 * tt) + 0.3 * np.sin(2 * np.pi * f0 * 2 * tt)) * decay
        out[s0:s0 + ln] += note * 0.16
    # airy shimmer: slow filtered noise
    rngn = np.random.RandomState(3)
    noise = rngn.randn(n)
    kernel = np.ones(401) / 401
    noise = np.convolve(noise, kernel, mode="same")
    out += noise * 0.05 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 30))
    # master: fade in/out, normalise, stereo with a slow pan
    fade = np.minimum(1.0, t / 1.5) * np.minimum(1.0, (DUR - t) / 2.0)
    out *= fade
    out /= np.max(np.abs(out)) * 1.05
    pan = 0.5 + 0.25 * np.sin(2 * np.pi * t / 24)
    stereo = np.stack([out * (1 - pan) * 1.4, out * pan * 1.4], axis=1)
    stereo = np.clip(stereo, -0.95, 0.95)
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio:", path, os.path.getsize(path), "bytes")


# ---------------------------------------------------------------- main
def main():
    print("rendering", NFRAMES, "frames ...")
    for gf in range(NFRAMES):
        img = render_frame(gf)
        img.save(os.path.join(FRAMES_DIR, "frame_%04d.png" % gf))
        if gf % 120 == 0:
            print("  frame", gf)
    synth_audio(os.path.join(OUT, "audio.wav"))
    video = os.path.join(OUT, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
           "-i", os.path.join(FRAMES_DIR, "frame_%04d.png"),
           "-i", os.path.join(OUT, "audio.wav"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
           "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", "-shortest", video]
    subprocess.run(cmd, check=True)
    print("video:", video, os.path.getsize(video), "bytes")
    subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                    "format=duration,size", "-show_entries",
                    "stream=codec_name,width,height",
                    "-of", "default=noprint_wrappers=1", video], check=False)


if __name__ == "__main__":
    main()
