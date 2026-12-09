#!/usr/bin/env python3
"""Builds docs/demo.gif from a real recording of the applet.

The mouse pointer starts big in the middle of a tidy desktop and moves to the panel while the
camera zooms in. Then the recorded applet runs through its states (full load, power-limit star,
rising temperature, heat-throttling flame), and the pointer hovers over GPU and CPU, where the
applet shows the temperatures.

  make-demo-gif.py --scene desktop.png --rec frames/ --rec-x 851 --crop 21 266 --sync 91 \\
                   --cursor cursor.png --hotspot 4 4 [--out docs/demo.gif]

--scene   1920x1080 picture of the desktop without the applet (the applet area is pasted from the recording)
--rec     recording of the applet only (ffmpeg x11grab, 20 fps, frames 0001.png ...)
--rec-x   x position of the applet on the scene; --rec-from-x: x where it was recorded (default: same);
          --crop: x range used from each frame
--sync    recording frame where the load starts (t = 0 of the demo timeline)
--labels  x of the centre of the "GPU" and "CPU" labels, relative to --rec-x (for the hover)
"""
import argparse, math, pathlib, subprocess, tempfile
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--scene", required=True)
ap.add_argument("--rec", required=True)
ap.add_argument("--rec-x", type=int, required=True)
ap.add_argument("--crop", type=int, nargs=2, required=True)
ap.add_argument("--sync", type=int, required=True)
ap.add_argument("--cursor", required=True)
ap.add_argument("--hotspot", type=int, nargs=2, default=(0, 0))
ap.add_argument("--labels", type=int, nargs=2, default=(23, 138))
ap.add_argument("--rec-from-x", type=int)
ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent.parent / "docs" / "demo.gif"))
args = ap.parse_args()

REC_FPS, FPS = 20, 15
OUT_W, OUT_H = 640, 360
W, H, PANEL_H = 1920, 1080, 40

scene = Image.open(args.scene).convert("RGB")
rec = [Image.open(p).convert("RGB").crop((args.crop[0], 0, args.crop[1], 40))
       for p in sorted(pathlib.Path(args.rec).glob("*.png"))]
TW = rec[0].width
TX, TY = args.rec_x, H - PANEL_H
FROM_X = TX if args.rec_from_x is None else args.rec_from_x
# the recording carries the panel background of where it was made; swap it for the one at the new place
OLD_BG = np.asarray(scene.crop((FROM_X, TY, FROM_X + TW, H)), float)
NEW_BG = np.asarray(scene.crop((TX, TY, TX + TW, H)), float)


def move(tacho):
    a = np.asarray(tacho, float)
    m = np.clip((np.abs(a - OLD_BG).max(-1, keepdims=True) - 6) / 30, 0, 1)
    return Image.fromarray((m * a + (1 - m) * (NEW_BG + a - OLD_BG)).clip(0, 255).astype("uint8"))
cursor = Image.open(args.cursor).convert("RGBA")
HOT = (args.hotspot[0] / cursor.width, args.hotspot[1] / cursor.height)


def font(size, bold=True):
    name = "Noto Sans:bold" if bold else "Noto Sans"
    path = subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True, text=True).stdout
    return ImageFont.truetype(path, size)


def ease(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# --- timeline (seconds of the GIF) -----------------------------------------------
T_INTRO, T_FLY = 1.0, 2.3
T_LOAD = T_INTRO + T_FLY + 0.4        # demo t = 0: load starts (recording frame --sync)
DEMO_END = 17.0
T_END = T_LOAD + DEMO_END
T_OUT = 2.6                           # camera flies back out, the end matches the start
TOTAL = T_END + T_OUT

# camera: whole desktop -> close-up of the applet, with room above it for the captions
CX = TX + TW / 2
VW = 500
VX = min(max(CX - VW / 2, 0), W - VW)
END_VIEW = (VX, H - VW * 9 / 16, VX + VW, H)


def view_at(t):
    z = ease((t - T_INTRO - 0.2) / (T_FLY + 0.1))
    return [lerp(a, b, z) for a, b in zip((0, 0, W, H), END_VIEW)]


def to_out(view, x, y):
    return ((x - view[0]) / (view[2] - view[0]) * OUT_W, (y - view[1]) / (view[3] - view[1]) * OUT_H)


# pointer path in scene coordinates (its tip); size in GIF pixels
GPU_L, CPU_L, LABEL_Y = TX + args.labels[0] + 9, TX + args.labels[1] + 9, TY + 27
REST = (CX + 40, TY - 30)              # waits just above the gauges during the show
POINTS = [  # (demo t, x, y)
    (11.0, *REST), (12.0, GPU_L, LABEL_Y), (13.7, GPU_L + 1, LABEL_Y), (14.1, CPU_L, LABEL_Y),
    (15.7, CPU_L + 1, LABEL_Y), (16.5, *REST), (DEMO_END, *REST)]
REAL_SIZE = 24 * OUT_W / VW            # the real 24 px pointer, seen through the zoomed camera


def pointer_at(t):
    """(tip position, size, position given in GIF space?)"""
    if t < T_INTRO + T_FLY:
        f = ease((t - T_INTRO) / T_FLY)
        big = 130 * (1 + 0.05 * math.sin(t / T_INTRO * 2 * math.pi)) if t < T_INTRO else 130
        size = lerp(big, REAL_SIZE, f)
        # starts with its middle in the middle of the screen and ends at REST
        end = to_out(view_at(t), *REST)
        start = (OUT_W / 2 - size * (0.5 - HOT[0]), OUT_H / 2 - size * (0.5 - HOT[1]))
        return (lerp(start[0], end[0], f), lerp(start[1], end[1], f)), size, True
    d = t - T_LOAD
    if d <= POINTS[0][0]:
        return (REST[0], REST[1] + 3 * math.sin(t * 2.2)), REAL_SIZE, False
    for (t0, x0, y0), (t1, x1, y1) in zip(POINTS, POINTS[1:]):
        if d <= t1:
            f = ease((d - t0) / (t1 - t0))
            return (lerp(x0, x1, f), lerp(y0, y1, f)), REAL_SIZE, False
    return POINTS[-1][1:], REAL_SIZE, False


def rec_frame(t):
    i = args.sync + int(round((t - T_LOAD) * REC_FPS))
    return rec[min(max(i, 0), len(rec) - 1)]


# the applet blends into the scene with soft left/right edges
mask = Image.new("L", (TW, 40), 255)
md = ImageDraw.Draw(mask)
for i in range(8):
    md.line([(i, 0), (i, 40)], fill=int(255 * (i + 1) / 9))
    md.line([(TW - 1 - i, 0), (TW - 1 - i, 40)], fill=int(255 * (i + 1) / 9))

# --- captions -----------------------------------------------------------------------
F_BIG, F_MID, F_SMALL = font(34), font(26), font(19)
CAPTIONS = [  # (from, to, text, colour) in demo time
    (0.0, 2.6, "FULL LOAD", (120, 255, 140)),
    (3.5, 5.4, "POWER LIMIT", (255, 205, 60)),
    (5.5, 8.5, "TEMPERATURE", (255, 225, 90)),
    (8.5, 11.4, "THERMAL THROTTLING", (255, 120, 40)),
    (12.0, 16.0, "HOVER = TEMPERATURE", (235, 240, 255)),
]


def gpu_temp(d):   # same curve as the recorded demo (chip temperature)
    if d < 5.5:
        return lerp(42, 62, ease(d / 3.5))
    return lerp(62, 92, ease((d - 5.5) / 3.0))


CAP_X = min(max((CX - END_VIEW[0]) / VW * OUT_W, 175), OUT_W - 175)


def draw_caption(img, d):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(layer)
    for a, b, text, col in CAPTIONS:
        if not a <= d < b:
            continue
        alpha = min(1, (d - a) / 0.25, (b - d) / 0.25)
        pop = 1 + 0.25 * (1 - ease((d - a) / 0.3))
        base = F_SMALL if text.startswith("hover") else F_BIG if len(text) < 16 else F_MID
        ff = base.font_variant(size=int(base.size * pop))
        y = OUT_H * 0.42
        halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(halo).text((CAP_X, y), text, font=ff, anchor="mm", fill=(*col, int(200 * alpha)))
        layer.alpha_composite(halo.filter(ImageFilter.GaussianBlur(7)))
        g.text((CAP_X + 2, y + 2), text, font=ff, anchor="mm", fill=(0, 0, 0, int(150 * alpha)))
        g.text((CAP_X, y), text, font=ff, anchor="mm", fill=(*col, int(255 * alpha)))
        if text == "POWER LIMIT":
            w = g.textlength(text, font=ff)
            sx, r = CAP_X - w / 2 - ff.size * 0.75, ff.size * 0.5
            pts = [(sx + (r if i % 2 == 0 else r * 0.45) * math.sin(i * math.pi / 5),
                    y - (r if i % 2 == 0 else r * 0.45) * math.cos(i * math.pi / 5)) for i in range(10)]
            g.polygon(pts, fill=(*col, int(255 * alpha)), outline=(120, 70, 0, int(255 * alpha)))
        if text == "THERMAL THROTTLING":
            # flame in front of the text: orange outside, yellow core (the font has no flame glyph)
            w = g.textlength(text, font=ff)
            fx, fy, r = CAP_X - w / 2 - ff.size * 0.8, y + ff.size * 0.5, ff.size * 0.4

            def flame(sc, base):
                # teardrop with a pointed tip that bends a little to the side, round at the bottom
                pts = []
                for i in range(61):
                    u = i / 60 * 2 * math.pi
                    yy = (1 + math.cos(u)) / 2                  # 1 = tip, 0 = bottom
                    x = math.sin(u) * math.sin(u / 2) ** 1.6 + 0.35 * yy ** 2.5
                    pts.append((fx + x * r * sc * 1.5, base - yy * r * sc * 2.5))
                return pts
            g.polygon(flame(1.0, fy), fill=(255, 95, 20, int(255 * alpha)), outline=(110, 30, 0, int(255 * alpha)))
            g.polygon(flame(0.55, fy - r * 0.15), fill=(255, 220, 70, int(255 * alpha)))
        if text == "TEMPERATURE":
            # horizontal thermometer: fills from green over yellow to orange as the temperature rises
            temp = gpu_temp(d)
            x0, x1, by = CAP_X - 140, CAP_X + 140, y + 34
            frac = (temp - 35) / (110 - 35)
            g.rounded_rectangle([x0, by - 7, x1, by + 7], radius=7, fill=(20, 22, 30, int(170 * alpha)),
                                outline=(255, 255, 255, int(120 * alpha)))
            for k in range(int((x1 - x0 - 4) * frac)):
                p = k / (x1 - x0)
                c = (int(lerp(80, 255, min(1, p * 1.6))), int(lerp(220, 120, max(0, p - 0.45) * 1.8)), 50)
                g.line([(x0 + 2 + k, by - 5), (x0 + 2 + k, by + 5)], fill=(*c, int(255 * alpha)))
            g.text((x1 + 12, by), f"{round(temp)} °C", font=F_SMALL, anchor="lm",
                   fill=(255, 255, 255, int(255 * alpha)))
    img.alpha_composite(layer)


def glow(tacho, strength):
    """the coloured parts of the gauges light up (full load)"""
    a = np.asarray(tacho, float)
    sat = a.max(-1) - a.min(-1)
    m = Image.fromarray(np.clip((sat - 60) * 3, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))
    col = Image.new("RGB", tacho.size, (90, 255, 120))
    lit = ImageChops.screen(tacho, Image.composite(col, Image.new("RGB", tacho.size), m))
    return Image.blend(tacho, lit, strength)


frames = []
for k in range(int(TOTAL * FPS)):
    t = k / FPS
    if T_INTRO < t < T_INTRO + T_FLY + 0.2 or t > T_END:   # flights at half the frame rate: smaller file
        t = (k // 2) * 2 / FPS
    d = t - T_LOAD
    img = scene.copy()
    tacho = rec_frame(t)
    if t > T_END:   # flight back: the needles fall back (ramp-up played backwards), the camera mirrors the intro
        back = t - T_END
        tacho = rec[max(args.sync + 36 - int(back * REC_FPS * 1.4), 0)]
        t = T_INTRO + T_FLY * (1 - back / T_OUT)
    tacho = move(tacho)
    if 0 <= d < 2.6:
        tacho = glow(tacho, 0.55 + 0.45 * math.sin(d * 7) ** 2)
    img.paste(tacho, (TX, TY), mask)
    if 0 <= d < 2.6:   # soft light above the panel while the gauges flare up
        halo = Image.new("L", (W, H), 0)
        ImageDraw.Draw(halo).ellipse([TX, TY - 22, TX + TW, TY + 30], fill=int(16 * round(7 * (1 - d / 2.6))))
        halo = halo.filter(ImageFilter.GaussianBlur(12))
        img = Image.composite(ImageChops.screen(img, Image.new("RGB", img.size, (70, 200, 100))), img, halo)

    view = view_at(t)
    out = img.crop(tuple(int(v) for v in view)).resize((OUT_W, OUT_H), Image.LANCZOS).convert("RGBA")

    if t < T_INTRO + 0.6:
        a = 1 - ease((t - T_INTRO) / 0.6)
        lay = Image.new("RGBA", out.size, (0, 0, 0, 0))
        g = ImageDraw.Draw(lay)
        for dx, dy, c in ((2, 2, (0, 0, 0, int(160 * a))), (0, 0, (255, 255, 255, int(255 * a)))):
            g.text((OUT_W / 2 + dx, 44 + dy), "Hardware Tacho", font=font(40), anchor="mm", fill=c)
            g.text((OUT_W / 2 + dx, 82 + dy), "GPU · VRAM · CPU · RAM in your Cinnamon panel",
                   font=font(17, False), anchor="mm", fill=c)
        out.alpha_composite(lay)

    draw_caption(out, d)

    pos, size, gif_space = pointer_at(t)
    tip = pos if gif_space else to_out(view, *pos)
    cur = cursor.resize((max(1, int(size)), max(1, int(size))), Image.LANCZOS)
    x, y = int(tip[0] - HOT[0] * size), int(tip[1] - HOT[1] * size)
    if -size < x < OUT_W and -size < y < OUT_H:
        lay = Image.new("RGBA", out.size, (0, 0, 0, 0))
        lay.paste(cur, (x, y))
        out.alpha_composite(lay)
    frames.append(out.convert("RGB"))


with tempfile.TemporaryDirectory() as tmp:
    for k, f in enumerate(frames):
        f.save(f"{tmp}/{k:04d}.png")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/%04d.png",
                    "-vf", "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                           "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    "-loop", "0", args.out], check=True)
print(args.out, pathlib.Path(args.out).stat().st_size // 1024, "KB,", len(frames), "frames")
