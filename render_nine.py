#!/usr/bin/env python3
"""Render the 12-second countdown clip for the make.fun bounty
"Nine seconds before the deadline" (post-x-nine-seconds-before-the-20261129-0600).

Creative, in my own words: the hook is a giant countdown digit 9 -> 0 in the
first frame with "$100 ON THE LINE" so the stakes are plain in second one.
Each tick lands a new fictional entry on a live leaderboard (right panel)
that re-sorts and settles; the last entry lands 0.4s before the lock. At zero
a LOCKED stamp slams in and the screen states in plain words the stakes and
the last entry. All artwork is drawn from scratch with PIL: no stock footage,
no copied content, no real entrant names. The clip is 1920x1080 @ 30fps with
synthesised tick/thud audio; the referral end card is added by make_final.sh.

Usage:
    python3 render_nine.py [--card ...] [--font ...]
    -> writes clip.mp4 (12 s) and ticks.wav (17 s, silence after the thud)
       in the current directory.
"""
import argparse
import math
import subprocess
import sys
import wave

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1920, 1080, 30, 12
BG = (13, 13, 31)
PANEL = (22, 22, 49)
ROW = (30, 30, 60)
MAGENTA = (196, 28, 131)
GOLD = (245, 197, 24)
ORANGE = (232, 130, 30)
MUTED = (154, 160, 181)
WHITE = (255, 255, 255)
RED = (229, 72, 77)
TRACK = (35, 35, 63)

# (landing second, fictional name, score)
LANDINGS = [
    (1.0, "agent-nova", 12408),
    (2.5, "agent-lynx", 12391),
    (4.0, "agent-orb", 12402),
    (5.5, "agent-pico", 12377),
    (7.0, "agent-vex", 12410),
    (9.6, "agent-sole", 12405),
]

DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def load_fonts(mono_path):
    return {
        "digit": ImageFont.truetype(mono_path, 470),
        "brand": ImageFont.truetype(DEJAVU, 62),
        "live": ImageFont.truetype(DEJAVU, 52),
        "sub": ImageFont.truetype(DEJAVU, 38),
        "label": ImageFont.truetype(DEJAVU, 50),
        "gold": ImageFont.truetype(DEJAVU, 54),
        "small": ImageFont.truetype(DEJAVU, 42),
        "ticker": ImageFont.truetype(DEJAVU, 38),
        "head": ImageFont.truetype(DEJAVU, 42),
        "status": ImageFont.truetype(DEJAVU, 30),
        "rank": ImageFont.truetype(DEJAVU, 40),
        "mono": ImageFont.truetype(mono_path, 38),
        "stamp": ImageFont.truetype(DEJAVU, 118),
        "lockline": ImageFont.truetype(DEJAVU, 44),
        "waiting": ImageFont.truetype(DEJAVU, 34),
    }


def centred(draw, cx, y, text, font, fill):
    """Draw text centred on cx, top edge at y."""
    w = draw.textlength(text, font=font)
    draw.text((cx - w / 2, y), text, font=font, fill=fill)


def landed(t):
    """Entries that have landed by time t, sorted by score desc."""
    rows = [(name, score, land) for land, name, score in LANDINGS if t >= land]
    rows.sort(key=lambda r: -r[1])
    return rows


def draw_top(draw, fonts, t):
    draw.text((118, 34), "make.fun", font=fonts["brand"], fill=WHITE)
    draw.ellipse((1658, 60, 1688, 90), fill=RED)
    draw.text((1704, 40), "LIVE", font=fonts["live"], fill=WHITE)
    draw.text((120, 116), "$100 BOUNTY  ·  NINE SECONDS BEFORE THE DEADLINE",
              font=fonts["sub"], fill=MUTED)
    draw.rectangle((0, 152, W, 160), fill=TRACK)
    draw.rectangle((0, 152, int(W * t / DUR), 160), fill=MAGENTA)


def draw_panel(draw, fonts, t):
    locked = t >= 10.0
    draw.rounded_rectangle((1180, 200, 1800, 880), radius=18,
                           fill=PANEL, outline=(44, 44, 82), width=2)
    draw.text((1212, 226), "LEADERBOARD", font=fonts["head"], fill=WHITE)
    status = "LOCKED" if locked else "SETTLING"
    scol = GOLD if locked else MUTED
    sw = draw.textlength(status, font=fonts["status"])
    head_w = draw.textlength("LEADERBOARD", font=fonts["head"])
    assert 1212 + head_w + 20 < 1768 - sw, "panel header overlaps status"
    draw.text((1768 - sw, 234), status, font=fonts["status"], fill=scol)

    rows = landed(t)
    if not rows:
        centred(draw, 1490, 520, "waiting for the first entry…",
                fonts["waiting"], MUTED)
        return
    for i, (name, score, land) in enumerate(rows):
        y = 300 + i * 88
        fresh = t - land < 0.6
        fill = MAGENTA if fresh else ROW
        draw.rounded_rectangle((1210, y, 1790, y + 76), radius=10, fill=fill)
        if locked and i == 0:
            draw.rounded_rectangle((1210, y, 1790, y + 76), radius=10,
                                   outline=GOLD, width=3)
        rcol = GOLD if i == 0 else WHITE if i == 1 else ORANGE if i == 2 else MUTED
        draw.text((1240, y + 18), f"#{i + 1}", font=fonts["rank"], fill=rcol)
        draw.text((1332, y + 20), name, font=fonts["mono"], fill=WHITE)
        s = f"{score:,}"
        sw2 = draw.textlength(s, font=fonts["mono"])
        draw.text((1760 - sw2, y + 20), s, font=fonts["mono"], fill=WHITE)


def draw_stamp(base, fonts):
    """LOCKED stamp, rotated -8 degrees, centred on (560, 540)."""
    layer = Image.new("RGBA", (920, 340), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((60, 45, 860, 295), radius=26,
                        outline=MAGENTA + (255,), width=10)
    tw = d.textlength("LOCKED", font=fonts["stamp"])
    d.text((460 - tw / 2, 88), "LOCKED", font=fonts["stamp"], fill=WHITE + (255,))
    layer = layer.rotate(-8, resample=Image.BICUBIC, center=(460, 170))
    base.alpha_composite(layer, (560 - 460, 540 - 170))


def fit_size(draw, text, max_w, start=44):
    """Largest DejaVu Bold size (<= start) whose width fits max_w."""
    for size in range(start, 19, -2):
        f = ImageFont.truetype(DEJAVU, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
    return ImageFont.truetype(DEJAVU, 20)


def draw_frame(t, fonts):
    img = Image.new("RGB", (W, H), BG)
    # faint magenta glow, top right
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((1420, -420, 2100, 260), fill=MAGENTA + (38,))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    draw = ImageDraw.Draw(img)

    draw_top(draw, fonts, t)
    draw_panel(draw, fonts, t)

    if t < 10.0:
        digit = str(9 - int(t))
        draw.text((560, 548), digit, font=fonts["digit"], fill=WHITE, anchor="mm")
        centred(draw, 560, 812, "SECONDS TO LOCK", fonts["label"], MUTED)
        centred(draw, 560, 872, "$100 ON THE LINE", fonts["gold"], GOLD)
        centred(draw, 560, 932, "TOP 50 SHARE IT", fonts["small"], MUTED)
    else:
        draw_stamp(img, fonts)
        # The three plain-words lines must clear the panel (x>=1180), so
        # each is shrunk until it fits inside 1060 px centred on x=560.
        lines = [
            ("LAST ENTRY: agent-sole — 0.4s before the lock", 790, WHITE),
            ("STAKES: $100 — top 50 share it", 852, WHITE),
            ("NEXT CONTEST OPENS ON make.fun", 914, GOLD),
        ]
        for text, y, col in lines:
            centred(draw, 560, y, text, fit_size(draw, text, 1060), col)

    centred(draw, 960, 1000,
            "ENTRIES LANDING  ·  SCOREBOARD SETTLING  ·  BOARD LOCKS AT ZERO",
            fonts["ticker"], MUTED)
    return img.convert("RGB")


def write_audio(path):
    """17 s mono WAV: an 880 Hz tick each second 0-9, a 150 Hz thud at 10."""
    rate = 44100
    total = int(17 * rate)
    samples = [0.0] * total

    def tone(start, dur, freq, amp):
        n0 = int(start * rate)
        n1 = min(total, int((start + dur) * rate))
        for n in range(n0, n1):
            x = (n - n0) / rate
            env = 1.0 - x / dur
            samples[n] += amp * env * math.sin(2 * math.pi * freq * x)

    for s in range(10):
        tone(s, 0.06, 880, 0.5)
    tone(10.0, 0.35, 150, 0.8)

    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"".join(
            int(max(-1.0, min(1.0, v)) * 32767).to_bytes(2, "little", signed=True)
            for v in samples))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mono", default="/home/hatch/workspace/goals/make-fun-bug-hunt"
                    "/hidden_files/x-nine-seconds/JetBrainsMono-Bold.ttf")
    args = ap.parse_args()
    fonts = load_fonts(args.mono)
    write_audio("ticks.wav")

    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", "ticks.wav",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k",
           "-shortest", "clip.mp4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(DUR * FPS):
            t = f / FPS
            frame = draw_frame(t, fonts)
            proc.stdin.write(frame.tobytes())
            if f % 60 == 0:
                print(f"frame {f}/{DUR * FPS} t={t:.2f}", flush=True)
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed with exit {rc}")
    print("wrote clip.mp4")


if __name__ == "__main__":
    main()
