#!/usr/bin/env python3
"""
Corgi Astronaut Slurping Ramen in Zero Gravity.

A single-file, standard-library-only procedural illustration.
The program rasterises an editorial-cartoon scene into a 1024x1024
RGB buffer with small signed-distance helpers (circles, ellipses,
rounded rectangles, thick strokes, polygons and arcs), then encodes
that buffer as a PNG with zlib/struct and writes /output/entry.png.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
NAVY_TOP = (13, 18, 46)
NAVY_BOT = (35, 48, 96)
SPACE = (10, 16, 42)
STAR = (255, 246, 205)
EARTH_BLUE = (43, 122, 214)
EARTH_DEEP = (24, 82, 170)
EARTH_GREEN = (72, 184, 112)
EARTH_GREEN_D = (43, 145, 91)
CLOUD = (245, 250, 255)
RIM = (196, 208, 224)
RIM_DARK = (112, 130, 154)
RIM_LIGHT = (238, 244, 252)
SUIT = (244, 247, 251)
SUIT_SHADE = (196, 210, 228)
SUIT_LINE = (126, 145, 172)
ORANGE = (238, 145, 55)
ORANGE_D = (205, 105, 32)
ORANGE_L = (255, 183, 92)
CREAM = (255, 243, 222)
PINK = (255, 158, 168)
PINK_D = (240, 105, 125)
INK = (38, 32, 42)
BROWN = (112, 66, 38)
RED = (214, 52, 60)
RED_D = (164, 34, 48)
YELLOW = (255, 205, 66)
NOODLE = (255, 214, 96)
NOODLE_D = (238, 176, 52)
BROTH = (245, 166, 72)
TEAL = (45, 196, 190)
GLASS = (190, 230, 255)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


class Canvas:
    """Tiny RGB raster with alpha blending and SDF-style anti-aliasing."""

    def __init__(self, width=W, height=H):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def blend(self, x, y, color, alpha):
        if alpha <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if alpha > 1.0:
            alpha = 1.0
        i = (y * self.w + x) * 3
        inv = 1.0 - alpha
        self.px[i] = int(color[0] * alpha + self.px[i] * inv)
        self.px[i + 1] = int(color[1] * alpha + self.px[i + 1] * inv)
        self.px[i + 2] = int(color[2] * alpha + self.px[i + 2] * inv)

    def bbox(self, x0, y0, x1, y1):
        return (max(0, int(math.floor(x0))), max(0, int(math.floor(y0))),
                min(self.w - 1, int(math.ceil(x1))),
                min(self.h - 1, int(math.ceil(y1))))

    def gradient_bg(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            for x in range(self.w):
                # A gentle diagonal glow toward the window (upper right).
                glow = clamp(1.0 - math.hypot(x - 760, y - 260) / 900.0)
                base = mix(top, bottom, t)
                col = mix(base, (58, 74, 132), glow * glow * 0.55)
                i = (y * self.w + x) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = col

    def circle(self, cx, cy, r, color, alpha=1.0):
        x0, y0, x1, y1 = self.bbox(cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = math.hypot(x - cx, y - cy) - r
                self.blend(x, y, color, alpha * clamp(0.5 - d))

    def ring(self, cx, cy, r, width, color, alpha=1.0):
        outer = r + width / 2.0
        x0, y0, x1, y1 = self.bbox(cx - outer - 2, cy - outer - 2,
                                   cx + outer + 2, cy + outer + 2)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = abs(math.hypot(x - cx, y - cy) - r) - width / 2.0
                self.blend(x, y, color, alpha * clamp(0.5 - d))

    def arc(self, cx, cy, r, width, a0, a1, color, alpha=1.0):
        """Arc from a0 to a1 radians (screen coords, y down)."""
        outer = r + width / 2.0
        x0, y0, x1, y1 = self.bbox(cx - outer - 2, cy - outer - 2,
                                   cx + outer + 2, cy + outer + 2)
        span = (a1 - a0) % (2 * math.pi)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                ang = math.atan2(y - cy, x - cx)
                if (ang - a0) % (2 * math.pi) > span:
                    continue
                d = abs(math.hypot(x - cx, y - cy) - r) - width / 2.0
                self.blend(x, y, color, alpha * clamp(0.5 - d))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        reach = max(rx, ry)
        x0, y0, x1, y1 = self.bbox(cx - reach - 2, cy - reach - 2,
                                   cx + reach + 2, cy + reach + 2)
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx, dy = x - cx, y - cy
                u = dx * cosr + dy * sinr
                v = -dx * sinr + dy * cosr
                q = math.hypot(u / rx, v / ry)
                # Approximate signed distance for a 1px soft edge.
                d = (q - 1.0) * min(rx, ry)
                self.blend(x, y, color, alpha * clamp(0.5 - d))

    def rounded_rect(self, cx, cy, w, h, radius, color, alpha=1.0, rot=0.0):
        reach = math.hypot(w, h) / 2.0
        x0, y0, x1, y1 = self.bbox(cx - reach - 2, cy - reach - 2,
                                   cx + reach + 2, cy + reach + 2)
        cosr, sinr = math.cos(rot), math.sin(rot)
        hw, hh = w / 2.0 - radius, h / 2.0 - radius
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx, dy = x - cx, y - cy
                u = abs(dx * cosr + dy * sinr) - hw
                v = abs(-dx * sinr + dy * cosr) - hh
                d = math.hypot(max(u, 0.0), max(v, 0.0)) + min(max(u, v), 0.0) - radius
                self.blend(x, y, color, alpha * clamp(0.5 - d))

    def polygon(self, points, color, alpha=1.0):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, y0, x1, y1 = self.bbox(min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2)
        n = len(points)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                inside = False
                dmin = 1e9
                for i in range(n):
                    ax, ay = points[i]
                    bx, by = points[(i + 1) % n]
                    if (ay > y) != (by > y):
                        xin = ax + (y - ay) * (bx - ax) / (by - ay)
                        if x < xin:
                            inside = not inside
                    dmin = min(dmin, dist_to_segment(x, y, ax, ay, bx, by))
                signed = -dmin if inside else dmin
                self.blend(x, y, color, alpha * clamp(0.5 - signed))

    def stroke(self, points, width, color, alpha=1.0):
        """Thick polyline with round caps and joins."""
        if len(points) < 2:
            return
        pad = width / 2.0 + 2
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, y0, x1, y1 = self.bbox(min(xs) - pad, min(ys) - pad,
                                   max(xs) + pad, max(ys) + pad)
        segs = list(zip(points, points[1:]))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = min(dist_to_segment(x, y, a[0], a[1], b[0], b[1])
                        for a, b in segs)
                self.blend(x, y, color, alpha * clamp(0.5 - (d - width / 2.0)))


def dist_to_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return math.hypot(px - ax, py - ay)
    t = clamp(((px - ax) * dx + (py - ay) * dy) / length2)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def bezier(p0, p1, p2, p3, steps=42):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def wave(x0, y0, x1, y1, amp, waves, phase=0.0, steps=60):
    pts = []
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    for i in range(steps + 1):
        t = i / steps
        off = math.sin(phase + t * waves * 2 * math.pi) * amp * math.sin(t * math.pi) ** 0.35
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    return pts


def sparkle(cv, cx, cy, size, color, alpha=0.95):
    cv.polygon([(cx, cy - size), (cx + size * 0.22, cy - size * 0.22),
                (cx + size, cy), (cx + size * 0.22, cy + size * 0.22),
                (cx, cy + size), (cx - size * 0.22, cy + size * 0.22),
                (cx - size, cy), (cx - size * 0.22, cy - size * 0.22)],
               color, alpha)


# 5x7 bitmap font, just the letters the caption needs.
FONT = {
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
}


def draw_text(cv, text, x, y, scale, color, shadow=(20, 24, 60)):
    for pass_i, (ox, oy, col) in enumerate([(5, 6, shadow), (0, 0, color)]):
        cx = x + ox
        for ch in text:
            if ch == ".":
                cx -= scale * 2.4  # tuck the full stop against the P
            glyph = FONT.get(ch)
            if glyph:
                for row_i, row in enumerate(glyph):
                    for col_i, bit in enumerate(row):
                        if bit == "1":
                            shear = (6 - row_i) * scale * 0.16
                            cv.rounded_rect(cx + shear + col_i * scale + scale / 2,
                                            y + oy + row_i * scale + scale / 2,
                                            scale * 1.28, scale * 1.28,
                                            scale * 0.30, col)
            cx += scale * 5.7


def draw_stars(cv, rng, count, region=None):
    for _ in range(count):
        if region:
            cx, cy, r = region
            ang = rng.uniform(0, 2 * math.pi)
            rad = r * math.sqrt(rng.random())
            x, y = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
        else:
            x, y = rng.uniform(0, W), rng.uniform(0, H)
        size = rng.choice([1.6, 2.0, 2.6, 3.4])
        cv.circle(x, y, size, STAR, rng.uniform(0.35, 0.95))


def draw_window(cv, rng):
    """Round spacecraft window with Earth, behind the corgi's right side."""
    cx, cy = 712, 336
    # Outer hull plate and rim.
    cv.circle(cx, cy, 308, (84, 100, 132))
    cv.circle(cx, cy, 296, RIM)
    cv.circle(cx, cy, 272, RIM_DARK)
    cv.circle(cx, cy, 262, SPACE)
    draw_stars(cv, rng, 90, region=(cx, cy, 252))
    # Earth, kept fully inside the glass so no clipping is needed.
    ex, ey, er = 768, 392, 188
    cv.circle(ex, ey, er + 10, (120, 200, 255), 0.35)   # atmosphere glow
    cv.circle(ex, ey, er, EARTH_BLUE)
    cv.ellipse(ex - 52, ey + 66, 150, 118, EARTH_DEEP, 0.55)  # terminator shade
    # Continents: overlapping soft blobs.
    for (bx, by, brx, bry, rot) in [
            (706, 302, 66, 40, -0.5), (756, 356, 50, 64, 0.4),
            (676, 406, 42, 30, 0.2), (820, 466, 58, 36, -0.3),
            (748, 512, 36, 22, 0.1), (856, 336, 36, 50, 0.6)]:
        cv.ellipse(bx, by, brx, bry, EARTH_GREEN, 0.95, rot)
        cv.circle(bx - brx * 0.55, by + bry * 0.35, bry * 0.62, EARTH_GREEN, 0.95)
        cv.circle(bx + brx * 0.5, by - bry * 0.4, bry * 0.55, EARTH_GREEN, 0.95)
        cv.ellipse(bx - 10, by - 8, brx * 0.5, bry * 0.5, EARTH_GREEN_D, 0.45, rot)
    # Clouds: thin wavy streaks, not saucers.
    for (x0, y0, x1, y1, ph) in [
            (648, 272, 806, 256, 0.4), (736, 408, 902, 424, 1.7),
            (632, 472, 756, 458, 2.9), (800, 520, 904, 534, 0.9),
            (716, 330, 812, 322, 4.1)]:
        cv.stroke(wave(x0, y0, x1, y1, 7, 1.8, phase=ph), 17, CLOUD, 0.82)
        cv.stroke(wave(x0 + 18, y0 + 13, x1 - 24, y1 + 13, 6, 1.6, phase=ph + 1),
                  11, CLOUD, 0.55)
    cv.circle(ex - 66, ey - 78, 34, CLOUD, 0.20)        # sunlit sheen
    # Glass reflection and rim hardware.
    cv.arc(cx, cy, 238, 15, math.radians(195), math.radians(268), GLASS, 0.28)
    cv.arc(cx, cy, 286, 8, math.radians(160), math.radians(300), RIM_LIGHT, 0.9)
    for k in range(12):
        ang = k * math.pi / 6 + 0.13
        bx, by = cx + 284 * math.cos(ang), cy + 284 * math.sin(ang)
        cv.circle(bx, by, 9, RIM_DARK)
        cv.circle(bx - 2, by - 2, 3.5, RIM_LIGHT)


def draw_backpack_and_tether(cv):
    # Life-support backpack peeking out on the left.
    cv.rounded_rect(196, 742, 150, 250, 42, SUIT_SHADE)
    cv.rounded_rect(196, 742, 128, 228, 36, (222, 232, 244))
    cv.rounded_rect(196, 664, 86, 34, 14, TEAL)
    cv.circle(170, 742, 17, RED)
    cv.circle(222, 742, 17, YELLOW)
    cv.rounded_rect(196, 812, 84, 16, 8, SUIT_LINE)
    cv.rounded_rect(196, 842, 84, 16, 8, SUIT_LINE)
    # Wavy tether drifting off-frame: pure zero-gravity punctuation.
    pts = bezier((150, 840), (40, 900), (120, 990), (8, 1030))
    cv.stroke(pts, 13, SUIT_LINE)
    cv.stroke(pts, 7, (226, 236, 248))


def draw_body(cv):
    """White astronaut suit: torso, arms, stubby floating legs."""
    # Legs first (behind torso), kicked out at playful angles.
    cv.stroke([(330, 900), (262, 962)], 92, SUIT)
    cv.stroke([(548, 900), (626, 950)], 92, SUIT)
    cv.ellipse(248, 976, 66, 40, (96, 110, 136), rot=0.5)    # boots
    cv.ellipse(644, 966, 66, 40, (96, 110, 136), rot=-0.45)
    cv.ellipse(238, 962, 40, 20, RIM_LIGHT, 0.8, rot=0.5)
    cv.ellipse(654, 952, 40, 20, RIM_LIGHT, 0.8, rot=-0.45)
    cv.stroke([(272, 908), (316, 956)], 15, RED)              # suit stripes
    cv.stroke([(606, 900), (566, 948)], 15, RED)
    # Left arm waving out to the side.
    cv.stroke([(292, 742), (196, 664), (150, 566)], 88, SUIT)
    cv.stroke([(292, 742), (196, 664), (150, 566)], 88, SUIT_SHADE, 0.0)
    cv.stroke([(158, 630), (232, 690)], 16, TEAL)
    cv.circle(146, 552, 47, ORANGE)                           # paw
    cv.circle(118, 522, 20, ORANGE)
    cv.circle(150, 510, 20, ORANGE)
    cv.circle(180, 524, 20, ORANGE)
    cv.ellipse(146, 560, 24, 18, PINK)                        # paw pad
    # Torso.
    cv.ellipse(438, 806, 218, 196, SUIT)
    cv.ellipse(438, 806, 218, 196, SUIT_SHADE, 0.0)
    cv.ellipse(520, 872, 150, 128, SUIT_SHADE, 0.45)          # soft shading
    cv.ellipse(360, 724, 130, 96, (255, 255, 255), 0.75)      # highlight
    # Chest control panel with chunky candy buttons.
    cv.rounded_rect(404, 806, 188, 146, 30, (222, 232, 244))
    cv.rounded_rect(404, 806, 188, 146, 30, SUIT_LINE, 0.0)
    cv.rounded_rect(372, 768, 104, 40, 12, (28, 44, 76))      # little screen
    cv.stroke(wave(332, 768, 412, 768, 8, 2.2), 6, TEAL)      # heartbeat line
    for (bx, by, col) in [(458, 758, RED), (458, 798, YELLOW),
                          (458, 838, TEAL), (348, 830, ORANGE),
                          (396, 830, PINK_D)]:
        cv.circle(bx, by, 17, col)
        cv.circle(bx - 5, by - 5, 5, (255, 255, 255), 0.85)
    # Mission patch: tiny ramen bowl badge.
    cv.circle(292, 762, 33, RED)
    cv.circle(292, 762, 26, CREAM)
    cv.ellipse(292, 766, 18, 11, RED)
    cv.stroke(wave(278, 756, 306, 756, 4, 2.0), 5, NOODLE_D)
    # Belt and collar ring.
    cv.arc(438, 806, 196, 20, math.radians(28), math.radians(152), SUIT_LINE, 0.85)
    cv.ellipse(438, 648, 132, 38, RIM)
    cv.ellipse(438, 642, 132, 38, RIM_LIGHT)
    cv.ellipse(438, 640, 102, 27, SUIT_SHADE)


def draw_head(cv):
    """The star: big corgi face inside the helmet bubble."""
    hx, hy = 438, 452
    # Ears: tall corgi triangles with pink inners.
    cv.polygon([(296, 392), (322, 196), (452, 330)], ORANGE_D)
    cv.polygon([(580, 392), (560, 196), (428, 330)], ORANGE_D)
    cv.polygon([(308, 378), (330, 232), (428, 330)], ORANGE)
    cv.polygon([(568, 378), (552, 232), (452, 330)], ORANGE)
    cv.polygon([(332, 350), (344, 258), (404, 330)], PINK)
    cv.polygon([(544, 350), (538, 258), (476, 330)], PINK)
    # Head.
    cv.ellipse(hx, hy, 198, 176, ORANGE)
    cv.ellipse(hx - 62, hy - 78, 118, 84, ORANGE_L, 0.65)     # sunlit top
    cv.ellipse(hx + 96, hy + 62, 104, 104, ORANGE_D, 0.35)    # cheek shade
    # White blaze down the forehead and the big cream muzzle.
    cv.ellipse(hx, hy - 72, 56, 108, CREAM)
    cv.ellipse(hx, hy + 92, 126, 88, CREAM)
    cv.ellipse(hx - 128, hy + 58, 58, 66, CREAM, 0.9)         # cheek fluff
    cv.ellipse(hx + 128, hy + 58, 58, 66, CREAM, 0.9)
    # Blush.
    cv.ellipse(hx - 138, hy + 44, 34, 20, PINK, 0.75, rot=-0.25)
    cv.ellipse(hx + 138, hy + 44, 34, 20, PINK, 0.75, rot=0.25)
    # Happy squeezed-shut eyes (upward arcs) + brows: mid-slurp bliss.
    cv.arc(hx - 86, hy + 6, 34, 13, math.radians(195), math.radians(345), INK)
    cv.arc(hx + 86, hy + 6, 34, 13, math.radians(195), math.radians(345), INK)
    cv.stroke(wave(hx - 122, hy - 62, hx - 52, hy - 74, 5, 0.5), 10, ORANGE_D)
    cv.stroke(wave(hx + 52, hy - 74, hx + 122, hy - 62, 5, 0.5), 10, ORANGE_D)
    # Nose and open slurping mouth.
    cv.ellipse(hx, hy + 66, 36, 26, INK)
    cv.ellipse(hx - 12, hy + 57, 12, 8, (255, 255, 255), 0.75)
    cv.stroke([(hx, hy + 90), (hx, hy + 104)], 8, INK)
    cv.ellipse(hx, hy + 132, 52, 42, (122, 36, 48))           # open mouth
    cv.ellipse(hx, hy + 150, 36, 24, PINK_D)                  # tongue
    cv.ellipse(hx - 8, hy + 142, 16, 9, PINK, 0.9)
    # Freckle dots on the muzzle.
    for (fx, fy) in [(-72, 96), (-52, 108), (56, 108), (76, 96)]:
        cv.circle(hx + fx, hy + fy, 4.5, ORANGE_D, 0.8)


def draw_helmet(cv):
    """Glass bubble over the head, drawn after the face."""
    hx, hy, r = 438, 438, 282
    cv.circle(hx, hy, r, GLASS, 0.10)
    cv.ring(hx, hy, r, 17, RIM_LIGHT, 0.95)
    cv.ring(hx, hy, r - 14, 5, GLASS, 0.55)
    # Big diagonal reflection streaks.
    cv.arc(hx, hy, r - 52, 24, math.radians(202), math.radians(248), (255, 255, 255), 0.20)
    cv.arc(hx, hy, r - 92, 11, math.radians(208), math.radians(238), (255, 255, 255), 0.18)
    cv.arc(hx, hy, r - 40, 12, math.radians(18), math.radians(64), (255, 255, 255), 0.18)
    # Helmet side lamp.
    cv.circle(hx + r - 6, hy + 118, 21, RIM_DARK)
    cv.circle(hx + r - 6, hy + 118, 13, YELLOW)
    cv.circle(hx + r - 11, hy + 112, 4.5, (255, 255, 255))


def draw_ramen(cv):
    """Instant-ramen bowl, chopsticks, and the heroic noodle strand."""
    bx, by = 694, 786
    # Right suit arm reaching to the chopsticks (behind the bowl).
    cv.stroke([(596, 748), (700, 664), (788, 592)], 82, SUIT)
    # Noodle strand from bowl up to the mouth: three wavy ribbons.
    for off, col, wid in [(-13, NOODLE_D, 11), (0, NOODLE, 12), (13, NOODLE_D, 10)]:
        pts = wave(bx - 58 + off, by - 66, 452 + off // 2, 578, 20, 2.5,
                   phase=off * 0.22)
        cv.stroke(pts, wid, col)
    # A loose noodle escaping into zero gravity.
    cv.stroke(wave(612, 640, 556, 560, 20, 2.4, phase=1.2), 9, NOODLE)
    cv.stroke(wave(612, 640, 556, 560, 20, 2.4, phase=1.2), 4, NOODLE_D, 0.6)
    # Bowl body: red trapezoid with a foot and a cream band.
    cv.polygon([(bx - 196, by - 46), (bx + 196, by - 46),
                (bx + 128, by + 118), (bx - 128, by + 118)], RED)
    cv.polygon([(bx - 196, by - 46), (bx - 60, by - 46),
                (bx - 78, by + 118), (bx - 128, by + 118)], RED_D, 0.55)
    cv.rounded_rect(bx, by + 132, 168, 30, 12, RED_D)         # foot
    cv.stroke([(bx - 172, by + 22), (bx + 172, by + 22)], 15, CREAM, 0.9)
    for k in range(-2, 3):                                     # band dots
        cv.circle(bx + k * 62, by + 58, 10, YELLOW)
    # Rim and broth surface.
    cv.ellipse(bx, by - 46, 202, 58, CREAM)
    cv.ellipse(bx, by - 48, 184, 48, BROTH)
    cv.ellipse(bx - 40, by - 58, 110, 30, (250, 190, 105), 0.8)
    # Noodle nest: overlapping wavy strokes.
    for i, (ny, amp, ph) in enumerate([(-66, 9, 0.0), (-52, 11, 1.4),
                                       (-38, 9, 2.6), (-58, 8, 4.0)]):
        cv.stroke(wave(bx - 150, by + ny, bx + 150, by + ny, amp, 5.5, phase=ph),
                  11, NOODLE if i % 2 == 0 else NOODLE_D)
    # Toppings: narutomaki swirls, egg halves, spring onions, nori.
    for (tx, ty) in [(bx - 118, by - 58), (bx + 96, by - 40)]:
        cv.circle(tx, ty, 27, (255, 252, 246))
        cv.arc(tx, ty, 15, 8, 0.3, 5.2, PINK_D)
        cv.circle(tx, ty, 5, PINK_D)
    for (tx, ty, rot) in [(bx + 30, by - 70, -0.3), (bx - 34, by - 34, 0.25)]:
        cv.ellipse(tx, ty, 34, 24, (255, 252, 246), rot=rot)
        cv.ellipse(tx, ty, 17, 13, (255, 170, 40), rot=rot)
    cv.polygon([(bx + 128, by - 96), (bx + 182, by - 128),
                (bx + 196, by - 52), (bx + 146, by - 34)], (28, 74, 58))
    rng = random.Random(7)
    for _ in range(14):
        gx = bx + rng.uniform(-160, 160)
        gy = by - 48 + rng.uniform(-30, 30)
        cv.ring(gx, gy, rng.uniform(4, 7), 3.5, (74, 190, 96))
    # Chopsticks held high, pinching a dangling noodle bundle.
    for off in (-17, 0, 17):
        cv.stroke(wave(792 + off, 742, 778 + off, 646, 14, 2.3, phase=off),
                  10, NOODLE if off == 0 else NOODLE_D)
    cv.stroke([(792, 532), (744, 748)], 14, BROWN)
    cv.stroke([(836, 552), (792, 758)], 14, (140, 88, 48))
    cv.stroke([(792, 532), (744, 748)], 5, (196, 138, 84))
    # Paw gripping the sticks, toes curled over the top.
    cv.ellipse(806, 578, 50, 44, ORANGE, rot=-0.35)
    cv.circle(772, 546, 20, ORANGE)
    cv.circle(808, 534, 20, ORANGE)
    cv.circle(842, 548, 19, ORANGE)
    cv.ellipse(808, 592, 24, 17, PINK, rot=-0.3)
    # Steam curls (they still rise, even in space, for comedy).
    for sx in (bx - 92, bx + 6, bx + 104):
        cv.stroke(wave(sx, by - 118, sx + 14, by - 196, 15, 1.6), 10,
                  (255, 255, 255), 0.34)


def draw_floating_bits(cv):
    """Zero-gravity garnish: broth droplets, onion rings, a stray egg."""
    drops = [(566, 512, 13), (606, 470, 9), (532, 448, 8), (812, 620, 11),
             (862, 690, 8), (300, 372, 9), (238, 470, 7), (884, 560, 7),
             (648, 566, 7), (496, 648, 8)]
    for (x, y, r) in drops:
        cv.circle(x, y, r, BROTH, 0.92)
        cv.circle(x - r * 0.35, y - r * 0.35, r * 0.34, (255, 240, 200), 0.95)
    for (x, y, r) in [(588, 414, 11), (842, 632, 10), (268, 300, 10),
                      (908, 452, 9), (520, 700, 9)]:
        cv.ring(x, y, r, 5, (74, 190, 96))
    # A whole egg drifting by, unbothered.
    cv.ellipse(150, 300, 46, 36, (255, 252, 246), rot=0.5)
    cv.circle(122, 318, 22, (255, 252, 246))
    cv.circle(178, 282, 20, (255, 252, 246))
    cv.circle(152, 300, 19, (255, 170, 40))
    cv.circle(145, 293, 6, (255, 220, 140))
    # Fish-cake slice on the loose.
    cv.circle(916, 780, 30, (255, 252, 246))
    cv.arc(916, 780, 16, 9, 0.6, 5.6, PINK_D)
    cv.circle(916, 780, 5.5, PINK_D)
    # Sparkles for cartoon shine.
    for (x, y, s) in [(118, 150, 26), (930, 128, 30), (872, 896, 24),
                      (96, 760, 20), (560, 168, 20)]:
        sparkle(cv, x, y, s, YELLOW, 0.9)


def render():
    cv = Canvas()
    rng = random.Random(20261223)
    cv.gradient_bg(NAVY_TOP, NAVY_BOT)
    draw_stars(cv, rng, 150)
    draw_window(cv, rng)
    # Cabin floor hint: a soft dark sweep along the bottom.
    cv.ellipse(512, 1160, 760, 220, (18, 24, 56), 0.85)
    draw_backpack_and_tether(cv)
    draw_body(cv)
    draw_head(cv)
    draw_ramen(cv)
    draw_helmet(cv)
    draw_floating_bits(cv)
    draw_text(cv, "SLURP.", 52, 54, 12, YELLOW)
    return cv


def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter type: none
        raw.extend(cv.px[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = render()
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "entry.png")
        size = write_png(canvas, out_path)
    except OSError:
        # Local fallback only; the harness path above stays the contract.
        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "entry.png")
        size = write_png(canvas, out_path)
    print(f"wrote {out_path}: {canvas.w}x{canvas.h}, {size} bytes")


if __name__ == "__main__":
    main()
