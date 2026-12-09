#!/usr/bin/env python3
"""Builds docs/demo.gif: a big arrow in the middle of a (neutral) desktop flies to the panel,
the camera zooms in on the way, and at the end the real gauges are seen moving.

usage: make-demo-gif.py <folder with recorded panel frames 0001.png …> [crop x0 x1]
The frames are a recording of the applet only (e.g. ffmpeg x11grab, 20 fps), so nothing
private from the real desktop ends up in the GIF."""
import math, pathlib, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FPS = 20
W, H = 1920, 1080                 # scene
OUT_W, OUT_H = 640, 360           # GIF
PANEL_H = 40
rec = pathlib.Path(sys.argv[1])
x0, x1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, None)
frames = [Image.open(p).convert("RGB") for p in sorted(rec.glob("*.png"))]
frames = [f.crop((x0, 0, x1 or f.width, f.height)) for f in frames]
TW, TH = frames[0].size
TX, TY = 1460, H - PANEL_H        # where the gauges sit on the scene panel

# panel colour per row from the empty border of the recording, so the gauges blend in
def row_colors(img, border=8):
    rows = []
    for y in range(img.height):
        px = sorted([img.getpixel((x, y)) for x in list(range(border)) + list(range(img.width - border, img.width))],
                    key=sum)
        rows.append(px[len(px) // 2])
    return rows
ROWS = row_colors(frames[0])
PANEL = ROWS[len(ROWS) // 2]

def font(size, bold=True):
    for name in ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "NotoSans-Bold.ttf"):
        for base in ("/usr/share/fonts/dejavu-sans-fonts", "/usr/share/fonts/truetype/dejavu",
                     "/usr/share/fonts/google-noto"):
            p = pathlib.Path(base) / name
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()

# --- static desktop: soft gradient, a few generic panel icons -------------------
bg = Image.new("RGB", (W, H))
d = ImageDraw.Draw(bg)
for y in range(H):
    t = y / H
    d.line([(0, y), (W, y)], fill=(int(28 + 30 * t), int(36 + 18 * t), int(70 + 40 * t)))
glow = Image.new("L", (W, H), 0)
ImageDraw.Draw(glow).ellipse([W * 0.15, H * 0.05, W * 0.85, H * 0.95], fill=90)
glow = glow.filter(ImageFilter.GaussianBlur(160))
bg = Image.composite(Image.new("RGB", (W, H), (88, 70, 150)), bg, glow)
d = ImageDraw.Draw(bg)
for k, col in enumerate(ROWS):
    d.line([(0, H - PANEL_H + k), (W, H - PANEL_H + k)], fill=col)
d.line([(0, H - PANEL_H), (W, H - PANEL_H)], fill=tuple(min(255, c + 25) for c in PANEL))
for i, col in enumerate([(70, 140, 230), (220, 120, 60), (90, 180, 120), (200, 200, 210)]):
    x = 14 + i * 44
    d.rounded_rectangle([x, H - 34, x + 28, H - 6], radius=7, fill=col)
d.text((W - 70, H - 30), "12:00", font=font(18, False), fill=(225, 228, 235))

# soft left/right edges for the recorded gauges
mask = Image.new("L", (TW, TH), 255)
md = ImageDraw.Draw(mask)
for i in range(14):
    md.line([(i, 0), (i, TH)], fill=int(255 * (i / 14) ** 1.5))
    md.line([(TW - 1 - i, 0), (TW - 1 - i, TH)], fill=int(255 * (i / 14) ** 1.5))

title_font = font(64)
sub_font = font(30, False)

def arrow(scale, angle, alpha=255):
    """arrow image pointing in direction `angle` (radians), tip at the image centre's far edge"""
    S = 4
    L = int(260 * scale * S)
    w = int(L * 0.62)
    img = Image.new("RGBA", (L, w), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    shaft = w * 0.2
    head = L * 0.42
    pts = [(0, w / 2 - shaft), (L - head, w / 2 - shaft), (L - head, 0), (L, w / 2),
           (L - head, w), (L - head, w / 2 + shaft), (0, w / 2 + shaft)]
    g.polygon(pts, fill=(255, 196, 40, alpha))
    g.line(pts + [pts[0]], fill=(40, 25, 0, alpha), width=max(2, int(L * 0.018)), joint="curve")
    img = img.resize((max(1, L // S), max(1, w // S)), Image.LANCZOS)
    return img.rotate(-math.degrees(angle), resample=Image.BICUBIC, expand=True), L / S

def ease(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)

def lerp(a, b, t):
    return a + (b - a) * t

TARGET = (TX + TW * 0.5, TY - 6)              # arrow tip ends just above the gauges
BIG = 1.7                                     # start size: the arrow's middle sits in the middle of the screen
_ang = math.atan2(TARGET[1] - H / 2, TARGET[0] - W / 2)
START = (W / 2 + math.cos(_ang) * 130 * BIG, H / 2 + math.sin(_ang) * 130 * BIG)
ANGLE = math.atan2(TARGET[1] - START[1], TARGET[0] - START[0])
FULL = (0, 0, W, H)
VW = 440
END_VIEW = (TARGET[0] - VW / 2, H - VW * 9 / 16, TARGET[0] + VW / 2, H)

T_INTRO, T_FLY, T_HOLD, T_FADE = 1.0, 2.2, 4.2, 0.5
total = int((T_INTRO + T_FLY + T_HOLD + T_FADE) * FPS)
rec_offset = int(len(frames) - (T_INTRO + T_FLY + T_HOLD) * FPS)   # load peak falls into the hold phase
rec_offset = max(0, min(rec_offset, len(frames) - 1))

out = []
for i in range(total):
    t = i / FPS
    scene = bg.copy()
    fr = frames[min(len(frames) - 1, max(0, i + rec_offset - int(T_INTRO * FPS)))]
    scene.paste(fr, (TX, TY), mask)
    d = ImageDraw.Draw(scene)

    fly = ease((t - T_INTRO) / T_FLY)
    if t < T_INTRO + 0.6:
        a = int(255 * (1 - ease((t - T_INTRO) / 0.6)))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((W / 2, H * 0.14), "Hardware Tacho", font=title_font, anchor="mm", fill=(255, 255, 255, a))
        ld.text((W / 2, H * 0.14 + 64), "GPU · VRAM · CPU · RAM in your Cinnamon panel",
                font=sub_font, anchor="mm", fill=(220, 225, 240, a))
        scene.paste(layer, (0, 0), layer)

    # arrow: big in the middle, pulses, then flies and shrinks; bobs a little once it has arrived
    pulse = 1 + 0.06 * math.sin(t * 6) if t < T_INTRO else 1
    scale = lerp(BIG, 0.16, fly) * pulse
    tip = (lerp(START[0], TARGET[0], fly), lerp(START[1], TARGET[1], fly))
    if fly >= 1:
        bob = 4 * math.sin((t - T_INTRO - T_FLY) * 5)
        tip = (tip[0] - bob * math.cos(ANGLE), tip[1] - bob * math.sin(ANGLE))
    img, length = arrow(scale, ANGLE)
    cx = tip[0] - math.cos(ANGLE) * length / 2
    cy = tip[1] - math.sin(ANGLE) * length / 2
    scene.paste(img, (int(cx - img.width / 2), int(cy - img.height / 2)), img)

    # camera follows the arrow; the zoom runs slightly behind it
    z = ease((t - T_INTRO - 0.3) / (T_FLY + 0.2))
    view = [lerp(a, b, z) for a, b in zip(FULL, END_VIEW)]
    frame = scene.crop(tuple(int(v) for v in view)).resize((OUT_W, OUT_H), Image.LANCZOS)
    out.append(frame)

# last half second: cross-fade back to the first frame, so the loop is smooth
n_fade = int(T_FADE * FPS)
for k in range(n_fade):
    out[-n_fade + k] = Image.blend(out[-n_fade + k], out[0], (k + 1) / n_fade)

with tempfile.TemporaryDirectory() as tmp:
    for k, f in enumerate(out):
        f.save(f"{tmp}/{k:04d}.png")
    dst = pathlib.Path(__file__).resolve().parent.parent / "docs" / "demo.gif"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/%04d.png",
                    "-vf", "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                           "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    "-loop", "0", str(dst)], check=True)
    print(dst, dst.stat().st_size // 1024, "KB")
