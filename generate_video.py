#!/usr/bin/env python3
"""Astral Age Sprint — procedural 60s vertical pilot (1080x1920, 24fps).

Everything is drawn from scratch with PIL + numpy: no borrowed art, music,
clips or characters. Eight 7.5s shots; the hooded traveller opens the film
and returns in the final shot. Frames are piped raw to ffmpeg (libx264);
audio is a synth pad generated with numpy and muxed in afterwards.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)

# ---------- palette ----------
INK = (10, 6, 24)
MAGENTA = (255, 46, 166)
PURPLE = (123, 47, 247)
CYAN = (34, 230, 255)
ORANGE = (255, 154, 61)
PINK = (255, 110, 199)
GOLD = (255, 215, 106)
VIOLET = (150, 80, 255)


def vgrad(top, bottom):
    """Vertical gradient as float RGB array (H, W, 3)."""
    t = np.linspace(0, 1, H)[:, None, None]
    top = np.array(top, dtype=np.float32)
    bottom = np.array(bottom, dtype=np.float32)
    g = top * (1 - t) + bottom * t
    return np.repeat(g, W, axis=1)


def add_glow(img, cx, cy, radius, color, strength=1.0):
    """Soft radial glow composited additively."""
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.0) ** 2) / radius
    fall = np.clip(1 - d, 0, 1) ** 2.2 * strength
    arr = np.asarray(img).astype(np.float32)
    for c in range(3):
        arr[..., c] = np.clip(arr[..., c] + fall * color[c], 0, 255)
    return Image.fromarray(arr.astype(np.uint8))


def nebula(img, blobs):
    """Airbrushed nebula clouds: blurred coloured ellipses, screen blended."""
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (cx, cy, rx, ry, color) in blobs:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(140))
    a = np.asarray(img).astype(np.float32)
    b = np.asarray(layer).astype(np.float32)
    out = 255 - (255 - a) * (255 - b) / 255.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def stars(img, n=260, seed=1, ymax=H, ymin=0, bright=1.0):
    r = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = int(r.integers(0, W))
        y = int(r.integers(ymin, ymax))
        s = float(r.choice([1, 1, 2, 2, 3]))
        v = int(r.integers(140, 255) * bright)
        tint = r.choice([(255, 255, 255), (200, 220, 255), (255, 220, 240), (255, 240, 200)])
        col = tuple(int(c * v / 255) for c in tint) + (255,)
        d.ellipse([x - s, y - s, x + s, y + s], fill=col)
        if s >= 3 and r.random() < 0.5:  # cross flare on the brightest
            ln = 9
            d.line([x - ln, y, x + ln, y], fill=col, width=1)
            d.line([x, y - ln, x, y + ln], fill=col, width=1)
    return img


def ground(img, y0, top_color, bot_color):
    """Simple dark foreground ground with a soft top edge glow."""
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(0, y0), (W, y0), (W, H), (0, H)], fill=top_color + (255,))
    for i in range(60):
        a = int(90 * (1 - i / 60))
        d.line([(0, y0 + i), (W, y0 + i)], fill=bot_color + (a,))
    return img


def traveller(img, cx, base_y, h, rim, orb_color=CYAN, staff=True, bob=0.0):
    """Original hooded traveller: dark cloak, glowing rim light, glowing orb.
    Returns nothing; draws in place on img (RGBA-aware via a temp layer)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    top_y = base_y - h
    sh = h * 0.14            # shoulder width half
    hem = h * 0.24           # hem width half
    # cloak body
    d.polygon([
        (cx - sh, top_y + h * 0.18), (cx + sh, top_y + h * 0.18),
        (cx + hem, base_y), (cx - hem, base_y),
    ], fill=(8, 5, 18, 255))
    # hood
    d.ellipse([cx - sh * 1.15, top_y, cx + sh * 1.15, top_y + h * 0.24], fill=(8, 5, 18, 255))
    # face shadow
    d.ellipse([cx - sh * 0.62, top_y + h * 0.055, cx + sh * 0.62, top_y + h * 0.20],
              fill=(2, 1, 8, 255))
    # glowing eyes (larger, with a soft halo so the face reads at still size)
    ey = top_y + h * 0.125
    for ex in (-sh * 0.28, sh * 0.28):
        d.ellipse([cx + ex - 10, ey - 8, cx + ex + 10, ey + 8], fill=orb_color + (90,))
        d.ellipse([cx + ex - 6, ey - 4, cx + ex + 6, ey + 4], fill=orb_color + (255,))
        d.ellipse([cx + ex - 3, ey - 2, cx + ex + 3, ey + 2], fill=(255, 255, 255, 255))
    # staff + orb in right hand
    if staff:
        sx = cx + hem * 0.85
        d.line([sx, top_y + h * 0.30, sx, base_y - h * 0.02], fill=(30, 20, 50, 255), width=7)
        ox, oy = sx, top_y + h * 0.22
    else:
        ox, oy = cx + hem * 0.9, top_y + h * 0.55
    # orb glow (drawn on the main image later via add_glow; here the orb core)
    d.ellipse([ox - 18, oy - 18, ox + 18, oy + 18], fill=orb_color + (255,))
    d.ellipse([ox - 9, oy - 9, ox + 9, oy + 9], fill=(255, 255, 255, 255))
    # rim light: bright edge strokes on the cloak's lit side
    rim_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim_l)
    rd.line([(cx + sh, top_y + h * 0.18), (cx + hem, base_y)], fill=rim + (255,), width=6)
    rd.arc([cx - sh * 1.15, top_y, cx + sh * 1.15, top_y + h * 0.24],
           start=300, end=60, fill=rim + (255,), width=6)
    rim_l = rim_l.filter(ImageFilter.GaussianBlur(3))
    layer = Image.alpha_composite(layer, rim_l)
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))
    return (ox, oy)


def sigil(img, cx, cy, r, color, alpha=200):
    """Concentric glowing sigil rings with rune ticks."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, wdt in ((r, 5), (int(r * 0.78), 3), (int(r * 0.55), 3)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=color + (alpha,), width=wdt)
    for k in range(24):
        a = k * math.pi / 12
        x1 = cx + math.cos(a) * r * 0.88
        y1 = cy + math.sin(a) * r * 0.88
        x2 = cx + math.cos(a) * r * 1.02
        y2 = cy + math.sin(a) * r * 1.02
        d.line([x1, y1, x2, y2], fill=color + (alpha,), width=4)
    for k in range(6):  # inner star points
        a = k * math.pi / 3 + 0.26
        x1 = cx + math.cos(a) * r * 0.15
        y1 = cy + math.sin(a) * r * 0.15
        x2 = cx + math.cos(a) * r * 0.55
        y2 = cy + math.sin(a) * r * 0.55
        d.line([x1, y1, x2, y2], fill=color + (alpha,), width=3)
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def crystal(img, cx, base_y, h, wdt, color, glow_color):
    """Faceted crystal spire with glow."""
    d = ImageDraw.Draw(img, "RGBA")
    tip = (cx, base_y - h)
    pts = [(cx - wdt, base_y), (cx - wdt * 0.55, base_y - h * 0.55),
           tip, (cx + wdt * 0.55, base_y - h * 0.55), (cx + wdt, base_y)]
    d.polygon(pts, fill=color + (235,))
    d.polygon([tip, (cx + wdt * 0.55, base_y - h * 0.55), (cx + wdt, base_y), (cx, base_y)],
              fill=tuple(min(255, c + 70) for c in color) + (235,))
    d.line([tip, (cx, base_y)], fill=(255, 255, 255, 220), width=3)
    return img


# ---------- shot bases (static 1080x1920 RGB images) ----------
def shot0():
    """Opening: hooded traveller large against a magenta nebula + halo ring."""
    img = Image.fromarray(vgrad((24, 4, 44), (90, 10, 60)).astype(np.uint8))
    img = nebula(img, [(300, 500, 420, 300, (255, 46, 166)), (800, 350, 380, 260, (255, 110, 60)),
                       (540, 900, 500, 340, (123, 47, 247)), (200, 1300, 420, 300, (255, 80, 120))])
    img = stars(img, 300, seed=11)
    img = add_glow(img, 540, 700, 700, (255, 90, 160), 0.9)
    sigil(img, 540, 640, 330, GOLD, alpha=230)
    img = add_glow(img, 540, 640, 420, (255, 200, 90), 0.75)
    ground(img, 1560, (12, 5, 26), (255, 60, 140))
    traveller(img, 540, 1680, 980, MAGENTA, orb_color=CYAN)
    img = add_glow(img, 700, 830, 260, (34, 230, 255), 0.8)
    return img


def shot1():
    """Chrome ringed planet over a nebula horizon, sigil constellation."""
    img = Image.fromarray(vgrad((8, 4, 30), (70, 14, 80)).astype(np.uint8))
    img = nebula(img, [(250, 400, 460, 300, (123, 47, 247)), (850, 600, 420, 280, (34, 230, 255)),
                       (540, 1100, 520, 300, (255, 46, 166))])
    img = stars(img, 340, seed=21)
    d = ImageDraw.Draw(img, "RGBA")
    # planet
    px, py, pr = 540, 620, 330
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(150, 120, 190, 255))
    d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=(255, 210, 240, 255), width=4)
    d.polygon([(px - pr, py - 40), (px + pr, py - 40), (px + pr * 0.7, py + 90), (px - pr * 0.7, py + 90)],
              fill=(40, 16, 70, 255))
    # chrome ring
    for off in range(-14, 15, 4):
        d.ellipse([px - 560, py - 60 + off, px + 560, py + 60 + off],
                  outline=(220, 240, 255, 200), width=5)
    img = add_glow(img, px, py, 700, (200, 120, 255), 0.7)
    sigil(img, 250, 300, 110, CYAN, alpha=170)
    sigil(img, 850, 260, 80, PINK, alpha=170)
    ground(img, 1500, (10, 4, 26), (150, 60, 220))
    # tiny traveller silhouette watching the planet
    traveller(img, 540, 1620, 260, CYAN, orb_color=GOLD, staff=False)
    return img


def shot2():
    """Crystal spires, cyan glow, traveller at their base."""
    img = Image.fromarray(vgrad((6, 20, 40), (20, 4, 50)).astype(np.uint8))
    img = nebula(img, [(200, 300, 400, 260, (34, 230, 255)), (880, 500, 420, 300, (123, 47, 247)),
                       (540, 1400, 500, 320, (255, 46, 166))])
    img = stars(img, 240, seed=31)
    ground(img, 1480, (8, 14, 30), (34, 230, 255))
    img = add_glow(img, 540, 1200, 800, (34, 200, 255), 0.75)
    crystal(img, 300, 1560, 900, 130, (60, 200, 230), CYAN)
    crystal(img, 540, 1580, 1150, 160, (90, 220, 255), CYAN)
    crystal(img, 800, 1560, 820, 120, (150, 90, 255), PURPLE)
    crystal(img, 120, 1600, 520, 80, (255, 110, 199), PINK)
    crystal(img, 970, 1600, 560, 85, (70, 180, 220), CYAN)
    traveller(img, 540, 1680, 300, CYAN, orb_color=MAGENTA)
    return img


def shot3():
    """Chrome desert, giant banded sun, traveller walking the ridge."""
    img = Image.fromarray(vgrad((40, 8, 60), (255, 120, 60)).astype(np.uint8))
    img = nebula(img, [(540, 500, 520, 300, (255, 110, 90)), (200, 900, 420, 260, (255, 46, 166))])
    img = stars(img, 180, seed=41, ymax=900)
    d = ImageDraw.Draw(img, "RGBA")
    # banded sun
    sx, sy, sr = 540, 700, 380
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 190, 90, 255))
    for k in range(5):
        y0 = sy - sr + 90 + k * 120
        d.rectangle([sx - sr, y0, sx + sr, y0 + 26], fill=(255, 120, 60, 220))
    img = add_glow(img, sx, sy, 800, (255, 140, 70), 0.9)
    # dune ridges
    d.polygon([(0, 1500), (300, 1380), (700, 1520), (W, 1420), (W, H), (0, H)], fill=(60, 16, 60, 255))
    d.polygon([(0, 1680), (400, 1580), (800, 1700), (W, 1600), (W, H), (0, H)], fill=(30, 8, 40, 255))
    traveller(img, 420, 1620, 300, ORANGE, orb_color=GOLD)
    return img


def shot4():
    """Glowing sigil portal — traveller reaching toward it."""
    img = Image.fromarray(vgrad((16, 4, 40), (60, 6, 70)).astype(np.uint8))
    img = nebula(img, [(540, 700, 520, 360, (255, 46, 166)), (200, 300, 380, 260, (123, 47, 247)),
                       (900, 1200, 420, 300, (255, 110, 199))])
    img = stars(img, 260, seed=51)
    img = add_glow(img, 540, 850, 800, (255, 80, 190), 0.85)
    sigil(img, 540, 850, 430, GOLD, alpha=220)
    sigil(img, 540, 850, 300, CYAN, alpha=200)
    # portal heart
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([540 - 150, 850 - 150, 540 + 150, 850 + 150], fill=(255, 240, 250, 255))
    d.ellipse([540 - 110, 850 - 110, 540 + 110, 850 + 110], fill=(255, 120, 210, 255))
    img = add_glow(img, 540, 850, 500, (255, 255, 255), 0.7)
    ground(img, 1620, (12, 4, 26), (255, 60, 160))
    traveller(img, 540, 1780, 880, PINK, orb_color=CYAN)
    img = add_glow(img, 740, 1150, 300, (34, 230, 255), 0.9)
    return img


def shot5():
    """Star tunnel — radial streak vortex, airbrushed light."""
    img = Image.fromarray(vgrad((10, 4, 34), (60, 8, 80)).astype(np.uint8))
    img = nebula(img, [(540, 960, 560, 420, (123, 47, 247)), (540, 400, 420, 300, (34, 230, 255)),
                       (540, 1500, 460, 320, (255, 46, 166))])
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 540, 960
    r = np.random.default_rng(61)
    for _ in range(130):
        a = r.uniform(0, 2 * math.pi)
        r0 = r.uniform(60, 260)
        r1 = r0 + r.uniform(180, 620)
        x0, y0 = cx + math.cos(a) * r0, cy + math.sin(a) * r0
        x1, y1 = cx + math.cos(a) * r1, cy + math.sin(a) * r1
        col = tuple(int(c) for c in r.choice([(255, 255, 255), (34, 230, 255), (255, 110, 199), (255, 215, 106)]))
        d.line([x0, y0, x1, y1], fill=col + (int(r.integers(90, 220)),), width=int(r.integers(2, 6)))
    img = add_glow(img, cx, cy, 700, (255, 255, 255), 0.9)
    img = add_glow(img, cx, cy, 380, (180, 120, 255), 0.8)
    img = stars(img, 200, seed=71)
    return img


def shot6():
    """Floating crystal city — chrome geometry skyline in a violet sky."""
    img = Image.fromarray(vgrad((14, 6, 44), (90, 20, 90)).astype(np.uint8))
    img = nebula(img, [(250, 400, 440, 300, (255, 110, 199)), (850, 700, 460, 300, (34, 230, 255)),
                       (540, 1300, 500, 320, (123, 47, 247))])
    img = stars(img, 300, seed=81)
    d = ImageDraw.Draw(img, "RGBA")
    # floating chrome pyramids / prisms
    def prism(cx, cy, s, color):
        d.polygon([(cx, cy - s), (cx + s * 0.8, cy + s * 0.5), (cx - s * 0.8, cy + s * 0.5)],
                  fill=color + (255,))
        d.polygon([(cx, cy - s), (cx + s * 0.8, cy + s * 0.5), (cx, cy + s * 0.5)],
                  fill=tuple(min(255, c + 80) for c in color) + (255,))
        d.polygon([(cx, cy - s), (cx + s * 0.8, cy + s * 0.5), (cx - s * 0.8, cy + s * 0.5)],
                  outline=(255, 255, 255, 230), width=3)
    prism(280, 700, 190, (120, 90, 200))
    prism(800, 620, 230, (70, 160, 220))
    prism(540, 950, 260, (200, 80, 190))
    prism(180, 1150, 150, (90, 200, 230))
    prism(920, 1180, 160, (255, 150, 90))
    prism(540, 1350, 130, (150, 120, 255))
    img = add_glow(img, 540, 950, 700, (200, 120, 255), 0.6)
    img = add_glow(img, 800, 620, 420, (34, 230, 255), 0.5)
    ground(img, 1620, (10, 4, 26), (150, 60, 220))
    traveller(img, 540, 1740, 300, VIOLET, orb_color=CYAN)
    return img


def shot7():
    """Return: traveller on a cliff under aurora bands, holding the crystal."""
    img = Image.fromarray(vgrad((8, 10, 40), (40, 6, 60)).astype(np.uint8))
    img = nebula(img, [(300, 350, 440, 280, (34, 230, 255)), (800, 500, 420, 280, (255, 46, 166)),
                       (540, 1000, 500, 300, (123, 47, 247))])
    img = stars(img, 320, seed=91)
    d = ImageDraw.Draw(img, "RGBA")
    # aurora bands
    for k, (y0, col) in enumerate([(420, (34, 230, 180)), (560, (120, 255, 220)), (700, (255, 110, 199))]):
        pts = [(x, y0 + 90 * math.sin(x / 160.0 + k * 1.7)) for x in range(0, W + 40, 40)]
        d.line(pts, fill=col + (200,), width=46, joint="curve")
    img = add_glow(img, 540, 560, 800, (80, 255, 200), 0.55)
    # cliff
    d.polygon([(0, 1500), (420, 1420), (700, 1520), (W, 1460), (W, H), (0, H)], fill=(12, 6, 28, 255))
    d.polygon([(0, 1720), (500, 1640), (W, 1740), (W, H), (0, H)], fill=(6, 3, 16, 255))
    traveller(img, 540, 1660, 700, CYAN, orb_color=MAGENTA)
    img = add_glow(img, 700, 1230, 300, (255, 46, 166), 0.9)
    # a second, smaller crystal shard floating beside the traveller
    crystal(img, 830, 1500, 260, 55, (255, 110, 199), PINK)
    return img


SHOTS = [shot0, shot1, shot2, shot3, shot4, shot5, shot6, shot7]
SHOT_LEN = NFRAMES // 8  # 180 frames each


def render_frames():
    """Render all frames and pipe to ffmpeg. Per-frame work is a slow zoom
    crop + a few twinkling stars, so the base art stays cheap."""
    bases = [fn() for fn in SHOTS]
    print("bases done", flush=True)
    cmd = [
        "/usr/bin/ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-preset", "medium",
        os.path.join(OUT_DIR, "video_nosound.mp4"),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    tw = np.random.default_rng(99)
    for fi in range(NFRAMES):
        shot = fi // SHOT_LEN
        local = fi % SHOT_LEN
        base = bases[shot]
        # slow zoom 1.00 -> 1.06 with a gentle pan
        z = 1.0 + 0.06 * (local / SHOT_LEN)
        cw, ch = int(W / z), int(H / z)
        pan = int(14 * math.sin(local / SHOT_LEN * math.pi))
        x0 = (W - cw) // 2 + pan
        y0 = (H - ch) // 2
        frame = base.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
        # twinkling stars: a few bright points that fade in/out
        d = ImageDraw.Draw(frame, "RGBA")
        for _ in range(14):
            x = int(tw.integers(0, W))
            y = int(tw.integers(0, H))
            a = int(120 + 135 * abs(math.sin(fi * 0.11 + x * 0.01 + y * 0.013)))
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, a))
        proc.stdin.write(frame.tobytes())
        if fi % 240 == 0:
            print(f"frame {fi}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    assert proc.returncode == 0
    print("video_nosound.mp4 done", flush=True)


def render_audio():
    """60s synth pad: detuned sines with slow LFO swells + soft noise shimmer."""
    sr = 44100
    t = np.arange(sr * DUR, dtype=np.float32) / sr
    sig = np.zeros_like(t)
    for freq, amp in [(55.0, 0.20), (110.0, 0.16), (164.81, 0.10),
                      (220.0, 0.10), (277.18, 0.06), (329.63, 0.05)]:
        lfo = 0.65 + 0.35 * np.sin(2 * np.pi * (0.05 + freq * 0.0002) * t + freq)
        sig += amp * lfo * np.sin(2 * np.pi * freq * t)
    shimmer = rng.normal(0, 0.012, t.shape).astype(np.float32)
    sig += shimmer * (0.5 + 0.5 * np.sin(2 * np.pi * 0.08 * t))
    # gentle fade in/out
    fade = np.minimum(1, t / 3.0) * np.minimum(1, (DUR - t) / 3.0)
    sig *= fade
    sig = np.clip(sig, -0.9, 0.9)
    pcm = (sig * 32767).astype(np.int16)
    wav = os.path.join(OUT_DIR, "pad.wav")
    import wave
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print("pad.wav done", flush=True)
    return wav


def mux(wav):
    cmd = [
        "/usr/bin/ffmpeg", "-v", "error", "-y",
        "-i", os.path.join(OUT_DIR, "video_nosound.mp4"),
        "-i", wav,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-shortest", os.path.join(OUT_DIR, "video.mp4"),
    ]
    subprocess.run(cmd, check=True)
    print("video.mp4 done", flush=True)


if __name__ == "__main__":
    render_frames()
    wav = render_audio()
    mux(wav)
