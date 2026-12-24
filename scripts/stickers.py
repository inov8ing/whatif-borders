#!/usr/bin/env python3
"""4x-supersampled flag-ring emoji avatars, vector props, procedural FX, and meme cards."""
import math
import pathlib
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

VALID_EXPRESSIONS = {
    "neutral", "angry", "furious", "scared", "shocked", "happy", "smug",
    "sad", "crying", "suspicious", "sweat", "grit", "dizzy", "sleepy", "cool", "love",
}

VALID_PROPS = {
    "siren", "police_car", "house", "door", "boots", "soccer_ball", "money_bag",
    "sun", "moon", "crown", "mustache", "hair", "bandage", "trophy", "megaphone",
    "warning", "stop_sign", "lock", "key", "rocket", "plane", "ship", "shield",
    "sword", "foam_bat", "arrow", "thumbs_down", "thumbs_up", "question",
    "exclamation", "explosion_star", "fire_icon", "heart", "skull_cartoon",
    "coffee", "pizza", "phone", "calendar", "clock", "peanuts", "flag_pole",
    "glasses", "chef_hat",
}

VALID_FX = {
    "smoke", "explosion", "fire", "confetti", "shockwave", "sparkles",
    "dust", "lightning", "speed_lines",
}


def _add_white_outline(rgba: Image.Image, thickness: int = 8) -> Image.Image:
    """Crisp sticker outline using dilated alpha mask."""
    if thickness <= 0:
        return rgba
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (thickness * 2 + 1, thickness * 2 + 1))
    dil = cv2.dilate(alpha, k, iterations=1)
    # Soft outer shadow (very subtle)
    out = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = dil
    base = Image.fromarray(out, "RGBA")
    base.alpha_composite(rgba)
    return base


def _fit_cover(img: Image.Image, size: int) -> Image.Image:
    w, h = img.size
    if w == 0 or h == 0:
        return Image.new("RGBA", (size, size), (120, 120, 120, 255))
    s = max(size / w, size / h)
    nw, nh = max(size, int(round(w * s))), max(size, int(round(h * s)))
    r = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - size) // 2
    y0 = (nh - size) // 2
    return r.crop((x0, y0, x0 + size, y0 + size))


def _draw_face(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, expression: str):
    """Draw expressive flat cartoon emoji face centered at (cx, cy) with face radius r."""
    expr = (expression or "neutral").lower()
    # Warm golden-orange gradient-style face base
    skin_main = (255, 198, 42, 255)
    skin_angry = (255, 122, 34, 255)
    skin_scared = (255, 190, 56, 255)
    skin = skin_angry if expr in ("angry", "furious") else (skin_scared if expr in ("scared", "shocked") else skin_main)

    # Explicit alpha_composite guarantees 100% solid face alpha across every Pillow version!
    base_img = draw._image
    solid_d = ImageDraw.Draw(base_img)
    solid_d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=skin)
    ov_layer = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov_layer)
    if expr not in ("scared", "sweat"):
        od.ellipse([cx - r * 0.62, cy - r * 0.84, cx + r * 0.62, cy - r * 0.24],
                   fill=(255, 240, 156, 95) if expr not in ("angry", "furious") else (255, 186, 96, 95))
    else:
        od.pieslice([cx - r * 0.96, cy - r * 0.96, cx + r * 0.96, cy + r * 0.34], 190, 350, fill=(104, 184, 242, 175))
    if expr in ("happy", "love"):
        od.ellipse([cx - r * 0.68, cy + r * 0.06, cx - r * 0.38, cy + r * 0.28], fill=(242, 102, 88, 125))
        od.ellipse([cx + r * 0.38, cy + r * 0.06, cx + r * 0.68, cy + r * 0.28], fill=(242, 102, 88, 125))
    cmask = Image.new("L", base_img.size, 0)
    ImageDraw.Draw(cmask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    comp = Image.alpha_composite(base_img, ov_layer)
    base_img.paste(comp, (0, 0), cmask)
    solid_d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(42, 32, 24, 255), width=max(2, int(r * 0.06)))
    draw = solid_d

    ink = (42, 30, 22, 255)
    lw = max(3, int(r * 0.11))
    ex = r * 0.34
    ey = -r * 0.12
    er = r * 0.13

    def eye_dot(ox, oy, rad=er):
        draw.ellipse([cx + ox - rad, cy + oy - rad, cx + ox + rad, cy + oy + rad], fill=ink)

    def eye_white(ox, oy, rad=r * 0.21, pupil=r * 0.085):
        draw.ellipse([cx + ox - rad, cy + oy - rad, cx + ox + rad, cy + oy + rad], fill=(255, 255, 255, 255), outline=ink, width=max(2, int(r * 0.04)))
        draw.ellipse([cx + ox - pupil, cy + oy - pupil, cx + ox + pupil, cy + oy + pupil], fill=ink)

    if expr in ("happy", "love"):
        if expr == "happy":
            eye_dot(-ex, ey)
            eye_dot(ex, ey)
        draw.arc([cx - r * 0.42, cy - r * 0.12, cx + r * 0.42, cy + r * 0.56], 15, 165, fill=ink, width=lw)
        if expr == "love":
            for ox in (-ex, ex):
                hx, hy, hs = cx + ox, cy + ey, r * 0.19
                draw.ellipse([hx - hs, hy - hs * 0.7, hx, hy + hs * 0.3], fill=(235, 50, 75, 255))
                draw.ellipse([hx, hy - hs * 0.7, hx + hs, hy + hs * 0.3], fill=(235, 50, 75, 255))
                draw.polygon([(hx - hs * 0.96, hy - hs * 0.05), (hx + hs * 0.96, hy - hs * 0.05), (hx, hy + hs * 1.15)], fill=(235, 50, 75, 255))
    elif expr in ("angry", "furious"):
        eye_dot(-ex, ey + r * 0.05, r * 0.115)
        eye_dot(ex, ey + r * 0.05, r * 0.115)
        draw.line([cx - ex - r * 0.20, cy + ey - r * 0.22, cx - ex + r * 0.16, cy + ey - r * 0.04], fill=ink, width=lw)
        draw.line([cx + ex + r * 0.20, cy + ey - r * 0.22, cx + ex - r * 0.16, cy + ey - r * 0.04], fill=ink, width=lw)
        if expr == "furious":
            draw.rounded_rectangle([cx - r * 0.38, cy + r * 0.22, cx + r * 0.38, cy + r * 0.56], radius=int(r * 0.14), fill=(255, 255, 255, 255), outline=ink, width=max(2, int(lw * 0.6)))
        else:
            draw.arc([cx - r * 0.42, cy + r * 0.22, cx + r * 0.42, cy + r * 0.88], 205, 335, fill=ink, width=lw)
    elif expr in ("scared", "shocked"):
        eye_white(-ex, ey, r * 0.20, r * 0.075)
        eye_white(ex, ey, r * 0.20, r * 0.075)
        draw.ellipse([cx - r * 0.24, cy + r * 0.18, cx + r * 0.24, cy + r * 0.68], fill=(120, 48, 32, 255), outline=ink, width=max(2, int(r * 0.05)))
        if expr == "scared":
            # Sweat drop
            sx, sy = cx + r * 0.66, cy - r * 0.18
            draw.polygon([(sx, sy - r * 0.26), (sx - r * 0.15, sy + r * 0.06), (sx + r * 0.15, sy + r * 0.06)], fill=(95, 200, 255, 255))
            draw.ellipse([sx - r * 0.15, sy - r * 0.06, sx + r * 0.15, sy + r * 0.22], fill=(95, 200, 255, 255))
    elif expr in ("sad", "crying"):
        eye_dot(-ex, ey)
        eye_dot(ex, ey)
        draw.line([cx - ex - r * 0.16, cy + ey - r * 0.16, cx - ex + r * 0.16, cy + ey - r * 0.26], fill=ink, width=max(2, int(lw * 0.75)))
        draw.line([cx + ex - r * 0.16, cy + ey - r * 0.26, cx + ex + r * 0.16, cy + ey - r * 0.16], fill=ink, width=max(2, int(lw * 0.75)))
        draw.arc([cx - r * 0.36, cy + r * 0.26, cx + r * 0.36, cy + r * 0.78], 200, 340, fill=ink, width=lw)
        if expr == "crying":
            for ox in (-ex, ex):
                draw.rounded_rectangle([cx + ox - r * 0.09, cy + ey + r * 0.09, cx + ox + r * 0.09, cy + r * 0.78], radius=int(r * 0.08), fill=(80, 195, 255, 235))
    elif expr == "suspicious":
        eye_dot(-ex, ey, r * 0.105)
        eye_dot(ex, ey, r * 0.105)
        draw.arc([cx - ex - r * 0.18, cy + ey - r * 0.36, cx - ex + r * 0.18, cy + ey - r * 0.10], 190, 350, fill=ink, width=max(2, int(lw * 0.8)))
        draw.line([cx + ex - r * 0.18, cy + ey - r * 0.20, cx + ex + r * 0.18, cy + ey - r * 0.15], fill=ink, width=max(2, int(lw * 0.8)))
        draw.line([cx - r * 0.28, cy + r * 0.36, cx + r * 0.26, cy + r * 0.30], fill=ink, width=lw)
    elif expr == "smug":
        eye_dot(-ex, ey + r * 0.02, r * 0.10)
        eye_dot(ex, ey + r * 0.02, r * 0.10)
        draw.line([cx - ex - r * 0.18, cy + ey - r * 0.12, cx - ex + r * 0.16, cy + ey - r * 0.18], fill=ink, width=max(2, int(lw * 0.8)))
        draw.line([cx + ex - r * 0.16, cy + ey - r * 0.26, cx + ex + r * 0.18, cy + ey - r * 0.10], fill=ink, width=max(2, int(lw * 0.8)))
        draw.arc([cx - r * 0.25, cy + r * 0.08, cx + r * 0.45, cy + r * 0.48], 15, 145, fill=ink, width=lw)
    elif expr == "grit":
        eye_dot(-ex, ey)
        eye_dot(ex, ey)
        bx0, by0, bx1, by1 = cx - r * 0.42, cy + r * 0.18, cx + r * 0.42, cy + r * 0.50
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=int(r * 0.12), fill=(255, 255, 255, 255), outline=ink, width=max(2, int(r * 0.06)))
        draw.line([bx0 + r * 0.05, (by0 + by1) * 0.5, bx1 - r * 0.05, (by0 + by1) * 0.5], fill=ink, width=max(2, int(r * 0.04)))
        for k in range(1, 4):
            tx = bx0 + (bx1 - bx0) * (k / 4.0)
            draw.line([tx, by0 + r * 0.04, tx, by1 - r * 0.04], fill=ink, width=max(2, int(r * 0.035)))
    elif expr == "sweat":
        eye_dot(-ex, ey)
        eye_dot(ex, ey)
        draw.arc([cx - r * 0.35, cy + r * 0.18, cx + r * 0.35, cy + r * 0.58], 15, 165, fill=ink, width=lw)
        sx, sy = cx + r * 0.62, cy - r * 0.30
        draw.polygon([(sx, sy - r * 0.25), (sx - r * 0.16, sy + r * 0.08), (sx + r * 0.16, sy + r * 0.08)], fill=(88, 198, 255, 255))
        draw.ellipse([sx - r * 0.16, sy - r * 0.05, sx + r * 0.16, sy + r * 0.25], fill=(88, 198, 255, 255))
    elif expr == "dizzy":
        for ox in (-ex, ex):
            s = r * 0.14
            draw.line([cx + ox - s, cy + ey - s, cx + ox + s, cy + ey + s], fill=ink, width=lw)
            draw.line([cx + ox - s, cy + ey + s, cx + ox + s, cy + ey - s], fill=ink, width=lw)
        draw.ellipse([cx - r * 0.20, cy + r * 0.22, cx + r * 0.20, cy + r * 0.56], fill=(120, 48, 32, 255), outline=ink, width=max(2, int(r * 0.05)))
    elif expr == "sleepy":
        for ox in (-ex, ex):
            draw.arc([cx + ox - r * 0.18, cy + ey - r * 0.08, cx + ox + r * 0.18, cy + ey + r * 0.18], 10, 170, fill=ink, width=lw)
        draw.ellipse([cx - r * 0.14, cy + r * 0.24, cx + r * 0.14, cy + r * 0.50], fill=(140, 62, 42, 255), outline=ink, width=max(2, int(r * 0.04)))
    elif expr == "cool":
        # Thick black shades
        draw.rounded_rectangle([cx - r * 0.72, cy - r * 0.30, cx - r * 0.05, cy + r * 0.08], radius=int(r * 0.09), fill=(26, 28, 34, 255))
        draw.rounded_rectangle([cx + r * 0.05, cy - r * 0.30, cx + r * 0.72, cy + r * 0.08], radius=int(r * 0.09), fill=(26, 28, 34, 255))
        draw.line([cx - r * 0.08, cy - r * 0.16, cx + r * 0.08, cy - r * 0.16], fill=(26, 28, 34, 255), width=max(3, int(r * 0.09)))
        draw.line([cx - r * 0.56, cy - r * 0.22, cx - r * 0.38, cy - r * 0.02], fill=(255, 255, 255, 160), width=max(2, int(r * 0.06)))
        draw.line([cx + r * 0.22, cy - r * 0.22, cx + r * 0.40, cy - r * 0.02], fill=(255, 255, 255, 160), width=max(2, int(r * 0.06)))
        draw.arc([cx - r * 0.30, cy + r * 0.12, cx + r * 0.35, cy + r * 0.48], 18, 150, fill=ink, width=lw)
    else:  # neutral
        eye_dot(-ex, ey)
        eye_dot(ex, ey)
        draw.line([cx - r * 0.28, cy + r * 0.32, cx + r * 0.28, cy + r * 0.32], fill=ink, width=lw)


def _draw_hat(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, hat: str):
    h = hat.lower()
    if h == "crown":
        pts = [
            (cx - r * 0.62, cy - r * 0.72),
            (cx - r * 0.72, cy - r * 1.32),
            (cx - r * 0.28, cy - r * 0.98),
            (cx, cy - r * 1.44),
            (cx + r * 0.28, cy - r * 0.98),
            (cx + r * 0.72, cy - r * 1.32),
            (cx + r * 0.62, cy - r * 0.72),
        ]
        draw.polygon(pts, fill=(255, 212, 48, 255), outline=(42, 30, 12, 255), width=max(3, int(r * 0.07)))
        for gx in (-r * 0.35, 0, r * 0.35):
            draw.ellipse([cx + gx - r * 0.09, cy - r * 0.92, cx + gx + r * 0.09, cy - r * 0.76], fill=(228, 52, 62, 255))
    elif h == "chef_hat":
        draw.ellipse([cx - r * 0.68, cy - r * 1.55, cx - r * 0.05, cy - r * 0.95], fill=(255, 255, 255, 255), outline=(40, 42, 48, 255), width=max(2, int(r * 0.05)))
        draw.ellipse([cx - r * 0.34, cy - r * 1.72, cx + r * 0.34, cy - r * 1.00], fill=(255, 255, 255, 255), outline=(40, 42, 48, 255), width=max(2, int(r * 0.05)))
        draw.ellipse([cx + r * 0.05, cy - r * 1.55, cx + r * 0.68, cy - r * 0.95], fill=(255, 255, 255, 255), outline=(40, 42, 48, 255), width=max(2, int(r * 0.05)))
        draw.rounded_rectangle([cx - r * 0.56, cy - r * 1.10, cx + r * 0.56, cy - r * 0.70], radius=int(r * 0.10), fill=(252, 252, 254, 255), outline=(40, 42, 48, 255), width=max(2, int(r * 0.06)))
    elif h == "mustache":
        # Silly curled handlebar mustache (brand-safe classic cartoon!)
        draw.ellipse([cx - r * 0.42, cy + r * 0.14, cx + r * 0.03, cy + r * 0.38], fill=(64, 42, 28, 255))
        draw.ellipse([cx - r * 0.03, cy + r * 0.14, cx + r * 0.42, cy + r * 0.38], fill=(64, 42, 28, 255))
        draw.arc([cx - r * 0.58, cy + r * 0.08, cx - r * 0.20, cy + r * 0.36], 45, 250, fill=(64, 42, 28, 255), width=max(3, int(r * 0.08)))
        draw.arc([cx + r * 0.20, cy + r * 0.08, cx + r * 0.58, cy + r * 0.36], 290, 135, fill=(64, 42, 28, 255), width=max(3, int(r * 0.08)))
    elif h == "bandage":
        draw.rounded_rectangle([cx - r * 0.46, cy - r * 0.68, cx + r * 0.46, cy - r * 0.40], radius=int(r * 0.10), fill=(246, 224, 198, 255), outline=(145, 112, 82, 255), width=max(2, int(r * 0.04)))
    elif h == "siren_hat":
        draw.pieslice([cx - r * 0.36, cy - r * 1.25, cx + r * 0.36, cy - r * 0.62], 180, 360, fill=(238, 42, 42, 255), outline=(36, 36, 40, 255), width=max(2, int(r * 0.06)))
        draw.rounded_rectangle([cx - r * 0.48, cy - r * 0.94, cx + r * 0.48, cy - r * 0.72], radius=int(r * 0.06), fill=(215, 220, 228, 255), outline=(36, 36, 40, 255), width=max(2, int(r * 0.05)))
    elif h == "hair_tuft":
        draw.ellipse([cx - r * 0.48, cy - r * 1.15, cx + r * 0.18, cy - r * 0.65], fill=(82, 54, 34, 255))
        draw.ellipse([cx - r * 0.12, cy - r * 1.22, cx + r * 0.50, cy - r * 0.68], fill=(94, 62, 38, 255))
    elif h == "sunglasses":
        draw.rounded_rectangle([cx - r * 0.56, cy - r * 0.24, cx - r * 0.04, cy + r * 0.06], radius=int(r * 0.07), fill=(26, 28, 34, 255))
        draw.rounded_rectangle([cx + r * 0.04, cy - r * 0.24, cx + r * 0.56, cy + r * 0.06], radius=int(r * 0.07), fill=(26, 28, 34, 255))
        draw.line([cx - r * 0.06, cy - r * 0.12, cx + r * 0.06, cy - r * 0.12], fill=(26, 28, 34, 255), width=max(3, int(r * 0.07)))


def render_avatar(flag_img: Image.Image, expression: str, size: int, hat: str = None) -> Image.Image:
    """Flag-ring circular avatar with expressive flat emoji face (rendered 2x/3x supersampled)."""
    ss = 3
    pad = int(size * 0.30)
    cw = (size + pad * 2) * ss
    canvas = Image.new("RGBA", (cw, cw), (0, 0, 0, 0))
    cx = cy = cw * 0.5
    outer_r = size * 0.48 * ss
    ring_w = size * 0.145 * ss
    face_r = outer_r - ring_w

    # Flag clipped to outer circle
    fl = _fit_cover(flag_img.convert("RGBA"), int(outer_r * 2))
    mask = Image.new("L", fl.size, 0)
    ImageDraw.Draw(mask).ellipse([0, 0, fl.width - 1, fl.height - 1], fill=255)
    canvas.paste(fl, (int(cx - outer_r), int(cy - outer_r)), mask)

    draw = ImageDraw.Draw(canvas)
    # Dark outer rim + thin inner rim
    draw.ellipse([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], outline=(24, 26, 30, 255), width=max(4, int(size * 0.036 * ss)))
    _draw_face(draw, cx, cy, face_r * 1.02, expression)
    if hat:
        _draw_hat(draw, cx, cy, outer_r, hat)

    out = canvas.resize((size + pad * 2, size + pad * 2), Image.Resampling.LANCZOS)
    return _add_white_outline(out, thickness=max(3, int(size * 0.025)))


def render_prop(name: str, size: int, color: str = None) -> Image.Image:
    """Clean white-outlined flat vector sticker props (supersampled)."""
    n = name.lower()
    ss = 3
    W = size * ss
    pad = int(W * 0.14)
    img = Image.new("RGBA", (W + pad * 2, W + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = (W + pad * 2) * 0.5
    r = W * 0.42
    ink = (28, 30, 34, 255)
    sw = max(3, int(W * 0.032))

    def hex_rgba(h, a=255):
        h = h.lstrip("#")
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)

    accent = hex_rgba(color) if color else None

    if n == "siren":
        # Light rays
        ray_col = accent or (240, 48, 42, 255)
        for ang in (-145, -110, -70, -35):
            a = math.radians(ang)
            x1, y1 = cx + math.cos(a) * r * 0.68, cy + r * 0.05 + math.sin(a) * r * 0.68
            x2, y2 = cx + math.cos(a) * r * 1.08, cy + r * 0.05 + math.sin(a) * r * 1.08
            d.line([x1, y1, x2, y2], fill=ray_col, width=max(5, int(r * 0.14)))
        d.pieslice([cx - r * 0.56, cy - r * 0.48, cx + r * 0.56, cy + r * 0.64], 180, 360, fill=ray_col, outline=ink, width=sw)
        d.polygon([(cx - r * 0.25, cy - r * 0.10), (cx - r * 0.02, cy + r * 0.02), (cx - r * 0.25, cy + r * 0.14)], fill=(255, 255, 255, 255))
        d.polygon([(cx + r * 0.25, cy - r * 0.10), (cx + r * 0.02, cy + r * 0.02), (cx + r * 0.25, cy + r * 0.14)], fill=(255, 255, 255, 255))
        d.rounded_rectangle([cx - r * 0.72, cy + r * 0.08, cx + r * 0.72, cy + r * 0.46], radius=int(r * 0.10), fill=(210, 218, 226, 255), outline=ink, width=sw)

    elif n == "police_car":
        # Friendly cartoon side-view cruiser
        d.rounded_rectangle([cx - r * 0.90, cy - r * 0.06, cx + r * 0.92, cy + r * 0.42], radius=int(r * 0.14), fill=(246, 248, 252, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.58, cy - r * 0.06), (cx - r * 0.30, cy - r * 0.48), (cx + r * 0.32, cy - r * 0.48), (cx + r * 0.56, cy - r * 0.06)], fill=(38, 52, 82, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.44, cy - r * 0.10), (cx - r * 0.24, cy - r * 0.40), (cx + r * 0.00, cy - r * 0.40), (cx + r * 0.00, cy - r * 0.10)], fill=(120, 198, 245, 255))
        d.polygon([(cx + r * 0.06, cy - r * 0.10), (cx + r * 0.06, cy - r * 0.40), (cx + r * 0.26, cy - r * 0.40), (cx + r * 0.44, cy - r * 0.10)], fill=(120, 198, 245, 255))
        # Red/blue lightbar
        d.rectangle([cx - r * 0.18, cy - r * 0.62, cx, cy - r * 0.48], fill=(238, 44, 48, 255), outline=ink, width=max(2, sw // 2))
        d.rectangle([cx, cy - r * 0.62, cx + r * 0.18, cy - r * 0.48], fill=(38, 128, 245, 255), outline=ink, width=max(2, sw // 2))
        # Door stripe
        d.rectangle([cx - r * 0.28, cy + r * 0.02, cx + r * 0.28, cy + r * 0.34], fill=(34, 44, 70, 255))
        for wx in (-r * 0.52, r * 0.52):
            d.ellipse([cx + wx - r * 0.22, cy + r * 0.22, cx + wx + r * 0.22, cy + r * 0.66], fill=(36, 38, 42, 255), outline=ink, width=sw)
            d.ellipse([cx + wx - r * 0.09, cy + r * 0.35, cx + wx + r * 0.09, cy + r * 0.53], fill=(210, 214, 222, 255))

    elif n == "house":
        d.rectangle([cx - r * 0.68, cy - r * 0.08, cx + r * 0.68, cy + r * 0.72], fill=(252, 214, 92, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.86, cy - r * 0.04), (cx, cy - r * 0.78), (cx + r * 0.86, cy - r * 0.04)], fill=(218, 66, 48, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.18, cy + r * 0.20, cx + r * 0.18, cy + r * 0.72], radius=int(r * 0.06), fill=(138, 86, 48, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.52, cy + r * 0.12, cx - r * 0.28, cy + r * 0.38], fill=(138, 216, 252, 255), outline=ink, width=max(2, sw // 2))
        d.rectangle([cx + r * 0.28, cy + r * 0.12, cx + r * 0.52, cy + r * 0.38], fill=(138, 216, 252, 255), outline=ink, width=max(2, sw // 2))

    elif n == "door":
        d.rounded_rectangle([cx - r * 0.48, cy - r * 0.78, cx + r * 0.48, cy + r * 0.78], radius=int(r * 0.08), fill=(166, 102, 54, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.30, cy - r * 0.56, cx + r * 0.30, cy - r * 0.08], outline=(112, 64, 30, 255), width=max(3, sw // 2))
        d.rectangle([cx - r * 0.30, cy + r * 0.08, cx + r * 0.30, cy + r * 0.56], outline=(112, 64, 30, 255), width=max(3, sw // 2))
        d.ellipse([cx + r * 0.20, cy - r * 0.06, cx + r * 0.36, cy + r * 0.10], fill=(250, 206, 58, 255), outline=ink, width=max(2, sw // 2))

    elif n == "sun":
        for i in range(12):
            a = math.radians(i * 30)
            x1, y1 = cx + math.cos(a) * r * 0.56, cy + math.sin(a) * r * 0.56
            x2, y2 = cx + math.cos(a) * r * 0.96, cy + math.sin(a) * r * 0.96
            d.line([x1, y1, x2, y2], fill=(255, 192, 24, 255), width=max(5, int(r * 0.16)))
        d.ellipse([cx - r * 0.54, cy - r * 0.54, cx + r * 0.54, cy + r * 0.54], fill=(255, 224, 46, 255), outline=(240, 152, 16, 255), width=sw)
        d.ellipse([cx - r * 0.22, cy - r * 0.14, cx - r * 0.10, cy - r * 0.02], fill=ink)
        d.ellipse([cx + r * 0.10, cy - r * 0.14, cx + r * 0.22, cy - r * 0.02], fill=ink)
        d.arc([cx - r * 0.24, cy - r * 0.04, cx + r * 0.24, cy + r * 0.28], 15, 165, fill=ink, width=max(3, sw // 2))

    elif n == "moon":
        d.ellipse([cx - r * 0.68, cy - r * 0.68, cx + r * 0.68, cy + r * 0.68], fill=(252, 232, 134, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.26, cy - r * 0.80, cx + r * 0.92, cy + r * 0.36], fill=(0, 0, 0, 0))

    elif n == "crown":
        pts = [(cx - r * 0.82, cy + r * 0.42), (cx - r * 0.92, cy - r * 0.38), (cx - r * 0.38, cy + r * 0.04),
               (cx, cy - r * 0.60), (cx + r * 0.38, cy + r * 0.04), (cx + r * 0.92, cy - r * 0.38), (cx + r * 0.82, cy + r * 0.42)]
        d.polygon(pts, fill=accent or (255, 210, 42, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.84, cy + r * 0.30, cx + r * 0.84, cy + r * 0.58], radius=int(r * 0.08), fill=(242, 178, 22, 255), outline=ink, width=sw)
        for gx in (-r * 0.45, 0, r * 0.45):
            d.ellipse([cx + gx - r * 0.11, cy + r * 0.34, cx + gx + r * 0.11, cy + r * 0.54], fill=(228, 48, 62, 255))

    elif n == "soccer_ball":
        d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78], fill=(252, 252, 254, 255), outline=ink, width=sw)
        def pent(pcx, pcy, pr):
            return [(pcx + math.cos(math.radians(-90 + 72 * i)) * pr, pcy + math.sin(math.radians(-90 + 72 * i)) * pr) for i in range(5)]
        d.polygon(pent(cx, cy, r * 0.28), fill=ink)
        for i in range(5):
            a = math.radians(-90 + 72 * i)
            d.line([cx + math.cos(a) * r * 0.28, cy + math.sin(a) * r * 0.28, cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62], fill=ink, width=max(3, sw // 2))
            d.polygon(pent(cx + math.cos(a) * r * 0.68, cy + math.sin(a) * r * 0.68, r * 0.20), fill=ink)

    elif n == "money_bag":
        d.polygon([(cx - r * 0.28, cy - r * 0.42), (cx - r * 0.46, cy - r * 0.74), (cx + r * 0.46, cy - r * 0.74), (cx + r * 0.28, cy - r * 0.42)], fill=(214, 178, 96, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.68, cy - r * 0.44, cx + r * 0.68, cy + r * 0.78], fill=(228, 192, 108, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.34, cy - r * 0.50, cx + r * 0.34, cy - r * 0.30], radius=int(r * 0.08), fill=(178, 120, 52, 255), outline=ink, width=max(2, sw // 2))
        # Dollar sign
        d.arc([cx - r * 0.24, cy - r * 0.14, cx + r * 0.22, cy + r * 0.20], 90, 320, fill=(44, 134, 62, 255), width=max(5, int(r * 0.12)))
        d.arc([cx - r * 0.22, cy + r * 0.14, cx + r * 0.24, cy + r * 0.48], 270, 140, fill=(44, 134, 62, 255), width=max(5, int(r * 0.12)))
        d.line([cx, cy - r * 0.24, cx, cy + r * 0.58], fill=(44, 134, 62, 255), width=max(4, int(r * 0.10)))

    elif n == "boots":
        for bx in (-r * 0.34, r * 0.26):
            d.rounded_rectangle([cx + bx - r * 0.18, cy - r * 0.68, cx + bx + r * 0.18, cy + r * 0.38], radius=int(r * 0.08), fill=(138, 86, 48, 255), outline=ink, width=sw)
            d.rounded_rectangle([cx + bx - r * 0.18, cy + r * 0.18, cx + bx + r * 0.46, cy + r * 0.56], radius=int(r * 0.14), fill=(118, 70, 38, 255), outline=ink, width=sw)

    elif n == "lock":
        d.arc([cx - r * 0.42, cy - r * 0.78, cx + r * 0.42, cy + r * 0.04], 180, 360, fill=(176, 184, 196, 255), width=max(8, int(r * 0.22)))
        d.rounded_rectangle([cx - r * 0.62, cy - r * 0.18, cx + r * 0.62, cy + r * 0.74], radius=int(r * 0.16), fill=accent or (246, 196, 42, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.14, cy + r * 0.10, cx + r * 0.14, cy + r * 0.36], fill=ink)
        d.rectangle([cx - r * 0.07, cy + r * 0.28, cx + r * 0.07, cy + r * 0.52], fill=ink)

    elif n == "key":
        d.ellipse([cx - r * 0.74, cy - r * 0.42, cx + r * 0.02, cy + r * 0.34], fill=accent or (255, 206, 42, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.50, cy - r * 0.18, cx - r * 0.22, cy + r * 0.10], fill=(0, 0, 0, 0), outline=ink, width=sw)
        d.rectangle([cx - r * 0.02, cy - r * 0.12, cx + r * 0.84, cy + r * 0.08], fill=accent or (255, 206, 42, 255), outline=ink, width=sw)
        d.rectangle([cx + r * 0.42, cy + r * 0.06, cx + r * 0.58, cy + r * 0.32], fill=accent or (255, 206, 42, 255), outline=ink, width=max(2, sw // 2))
        d.rectangle([cx + r * 0.66, cy + r * 0.06, cx + r * 0.82, cy + r * 0.28], fill=accent or (255, 206, 42, 255), outline=ink, width=max(2, sw // 2))

    elif n == "warning":
        pts = [(cx, cy - r * 0.78), (cx - r * 0.82, cy + r * 0.68), (cx + r * 0.82, cy + r * 0.68)]
        d.polygon(pts, fill=accent or (255, 212, 34, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.10, cy - r * 0.26, cx + r * 0.10, cy + r * 0.26], radius=int(r * 0.08), fill=ink)
        d.ellipse([cx - r * 0.11, cy + r * 0.36, cx + r * 0.11, cy + r * 0.56], fill=ink)

    elif n == "stop_sign":
        pts = [(cx + math.cos(math.radians(22.5 + 45 * i)) * r * 0.78, cy + math.sin(math.radians(22.5 + 45 * i)) * r * 0.78) for i in range(8)]
        d.polygon(pts, fill=(224, 38, 42, 255), outline=(255, 255, 255, 255), width=max(4, sw))
        d.rectangle([cx - r * 0.48, cy - r * 0.12, cx + r * 0.48, cy + r * 0.12], fill=(255, 255, 255, 255))

    elif n == "trophy":
        d.arc([cx - r * 0.78, cy - r * 0.56, cx - r * 0.20, cy + r * 0.12], 90, 270, fill=(255, 198, 32, 255), width=max(6, int(r * 0.16)))
        d.arc([cx + r * 0.20, cy - r * 0.56, cx + r * 0.78, cy + r * 0.12], 270, 90, fill=(255, 198, 32, 255), width=max(6, int(r * 0.16)))
        d.pieslice([cx - r * 0.54, cy - r * 1.18, cx + r * 0.54, cy + r * 0.26], 0, 180, fill=(255, 214, 48, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.16, cy + r * 0.20, cx + r * 0.16, cy + r * 0.54], fill=(242, 180, 28, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.46, cy + r * 0.48, cx + r * 0.46, cy + r * 0.74], radius=int(r * 0.08), fill=(116, 72, 34, 255), outline=ink, width=sw)

    elif n == "megaphone":
        d.polygon([(cx - r * 0.56, cy - r * 0.14), (cx + r * 0.54, cy - r * 0.62), (cx + r * 0.54, cy + r * 0.42), (cx - r * 0.56, cy + r * 0.14)], fill=(238, 62, 54, 255), outline=ink, width=sw)
        d.ellipse([cx + r * 0.36, cy - r * 0.62, cx + r * 0.74, cy + r * 0.42], fill=(246, 246, 250, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.52, cy + r * 0.10, cx - r * 0.26, cy + r * 0.62], radius=int(r * 0.08), fill=(68, 72, 82, 255), outline=ink, width=sw)

    elif n == "arrow":
        d.polygon([(cx - r * 0.84, cy - r * 0.24), (cx + r * 0.08, cy - r * 0.24), (cx + r * 0.08, cy - r * 0.62),
                   (cx + r * 0.88, cy), (cx + r * 0.08, cy + r * 0.62), (cx + r * 0.08, cy + r * 0.24), (cx - r * 0.84, cy + r * 0.24)],
                  fill=accent or (242, 62, 52, 255), outline=ink, width=sw)

    elif n == "question":
        # Clean rounded bold question mark with solid dark outline (zero segment seams)
        q_col = accent or (255, 224, 52, 255)
        for col, extra in ((ink, max(10, int(r * 0.16))), (q_col, 0)):
            lw_q = max(10, int(r * 0.28)) + extra
            d.arc([cx - r * 0.44, cy - r * 0.78, cx + r * 0.46, cy - r * 0.02], 190, 58, fill=col, width=lw_q)
            d.line([cx + r * 0.06, cy - r * 0.04, cx, cy + r * 0.28], fill=col, width=lw_q)
            er_q = r * 0.16 + extra * 0.5
            d.ellipse([cx - er_q, cy + r * 0.58 - er_q, cx + er_q, cy + r * 0.58 + er_q], fill=col)

    elif n == "exclamation":
        d.rounded_rectangle([cx - r * 0.18, cy - r * 0.78, cx + r * 0.18, cy + r * 0.24], radius=int(r * 0.12), fill=accent or (238, 46, 46, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.20, cy + r * 0.40, cx + r * 0.20, cy + r * 0.78], fill=accent or (238, 46, 46, 255), outline=ink, width=sw)

    elif n == "explosion_star":
        pts = []
        for i in range(16):
            a = math.radians(i * 22.5)
            rad = r * (0.98 if i % 2 == 0 else 0.48)
            pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
        d.polygon(pts, fill=(255, 118, 22, 255), outline=ink, width=sw)
        pts2 = [(cx + math.cos(math.radians(i * 22.5)) * r * (0.64 if i % 2 == 0 else 0.30),
                 cy + math.sin(math.radians(i * 22.5)) * r * (0.64 if i % 2 == 0 else 0.30)) for i in range(16)]
        d.polygon(pts2, fill=(255, 232, 68, 255))

    elif n == "fire_icon":
        # Curvy organic flame silhouette
        d.ellipse([cx - r * 0.62, cy - r * 0.20, cx + r * 0.62, cy + r * 0.82], fill=(238, 66, 24, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.56, cy + r * 0.14), (cx - r * 0.34, cy - r * 0.46), (cx - r * 0.12, cy - r * 0.22),
                   (cx + r * 0.04, cy - r * 0.90), (cx + r * 0.38, cy - r * 0.28), (cx + r * 0.56, cy + r * 0.14)], fill=(238, 66, 24, 255))
        d.line([(cx - r * 0.56, cy + r * 0.14), (cx - r * 0.34, cy - r * 0.46), (cx - r * 0.12, cy - r * 0.22),
                (cx + r * 0.04, cy - r * 0.90), (cx + r * 0.38, cy - r * 0.28), (cx + r * 0.56, cy + r * 0.14)], fill=ink, width=sw)
        d.ellipse([cx - r * 0.34, cy + r * 0.06, cx + r * 0.34, cy + r * 0.74], fill=(255, 218, 48, 255))
        d.polygon([(cx - r * 0.28, cy + r * 0.28), (cx + r * 0.02, cy - r * 0.34), (cx + r * 0.28, cy + r * 0.28)], fill=(255, 218, 48, 255))

    elif n == "heart":
        col = accent or (235, 52, 76, 255)
        d.ellipse([cx - r * 0.72, cy - r * 0.52, cx + r * 0.04, cy + r * 0.22], fill=col)
        d.ellipse([cx - r * 0.04, cy - r * 0.52, cx + r * 0.72, cy + r * 0.22], fill=col)
        d.polygon([(cx - r * 0.66, cy + r * 0.02), (cx + r * 0.66, cy + r * 0.02), (cx, cy + r * 0.82)], fill=col)

    elif n == "rocket":
        d.polygon([(cx, cy - r * 0.90), (cx + r * 0.38, cy - r * 0.20), (cx + r * 0.38, cy + r * 0.46), (cx - r * 0.38, cy + r * 0.46), (cx - r * 0.38, cy - r * 0.20)], fill=(244, 246, 250, 255), outline=ink, width=sw)
        d.polygon([(cx, cy - r * 0.90), (cx + r * 0.26, cy - r * 0.40), (cx - r * 0.26, cy - r * 0.40)], fill=(232, 54, 48, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.38, cy + r * 0.08), (cx - r * 0.70, cy + r * 0.54), (cx - r * 0.38, cy + r * 0.44)], fill=(232, 54, 48, 255), outline=ink, width=sw)
        d.polygon([(cx + r * 0.38, cy + r * 0.08), (cx + r * 0.70, cy + r * 0.54), (cx + r * 0.38, cy + r * 0.44)], fill=(232, 54, 48, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.16, cy - r * 0.22, cx + r * 0.16, cy + r * 0.10], fill=(96, 198, 248, 255), outline=ink, width=max(2, sw // 2))
        d.polygon([(cx - r * 0.22, cy + r * 0.46), (cx, cy + r * 0.94), (cx + r * 0.22, cy + r * 0.46)], fill=(255, 168, 32, 255))

    elif n == "plane":
        d.rounded_rectangle([cx - r * 0.88, cy - r * 0.14, cx + r * 0.88, cy + r * 0.14], radius=int(r * 0.14), fill=(244, 248, 252, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.18, cy - r * 0.10), (cx + r * 0.20, cy - r * 0.78), (cx + r * 0.38, cy - r * 0.78), (cx + r * 0.20, cy - r * 0.10)], fill=(198, 212, 228, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.18, cy + r * 0.10), (cx + r * 0.20, cy + r * 0.78), (cx + r * 0.38, cy + r * 0.78), (cx + r * 0.20, cy + r * 0.10)], fill=(198, 212, 228, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.84, cy - r * 0.10), (cx - r * 0.66, cy - r * 0.46), (cx - r * 0.48, cy - r * 0.10)], fill=(228, 62, 54, 255), outline=ink, width=sw)

    elif n == "ship":
        d.polygon([(cx - r * 0.84, cy + r * 0.16), (cx + r * 0.84, cy + r * 0.16), (cx + r * 0.62, cy + r * 0.56), (cx - r * 0.62, cy + r * 0.56)], fill=(66, 76, 94, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.42, cy - r * 0.22, cx + r * 0.42, cy + r * 0.16], fill=(246, 248, 252, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.14, cy - r * 0.58, cx + r * 0.14, cy - r * 0.22], fill=(228, 64, 52, 255), outline=ink, width=sw)

    elif n == "shield":
        pts = [(cx, cy - r * 0.78), (cx + r * 0.68, cy - r * 0.48), (cx + r * 0.58, cy + r * 0.22), (cx, cy + r * 0.82), (cx - r * 0.58, cy + r * 0.22), (cx - r * 0.68, cy - r * 0.48)]
        d.polygon(pts, fill=accent or (62, 146, 232, 255), outline=ink, width=sw)
        d.polygon([(cx, cy - r * 0.58), (cx + r * 0.48, cy - r * 0.34), (cx + r * 0.40, cy + r * 0.18), (cx, cy + r * 0.60)], fill=(116, 186, 252, 255))

    elif n == "thumbs_up" or n == "thumbs_down":
        d.rounded_rectangle([cx - r * 0.58, cy - r * 0.18, cx + r * 0.54, cy + r * 0.58], radius=int(r * 0.22), fill=(255, 204, 48, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.18, cy - r * 0.74, cx + r * 0.20, cy - r * 0.08], radius=int(r * 0.16), fill=(255, 204, 48, 255), outline=ink, width=sw)
        if n == "thumbs_down":
            img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

    elif n == "coffee":
        # Hollow outlined handle first, then crisp mug body
        d.arc([cx + r * 0.26, cy - r * 0.20, cx + r * 0.86, cy + r * 0.44], 270, 90, fill=ink, width=max(10, int(r * 0.26)))
        d.arc([cx + r * 0.30, cy - r * 0.16, cx + r * 0.82, cy + r * 0.40], 270, 90, fill=(246, 246, 250, 255), width=max(6, int(r * 0.14)))
        d.rounded_rectangle([cx - r * 0.62, cy - r * 0.36, cx + r * 0.46, cy + r * 0.68], radius=int(r * 0.18), fill=(246, 246, 250, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.52, cy - r * 0.44, cx + r * 0.36, cy - r * 0.16], fill=(114, 68, 38, 255), outline=ink, width=max(2, sw // 2))

    elif n == "clock":
        d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78], fill=(248, 248, 252, 255), outline=accent or (228, 56, 52, 255), width=max(6, int(r * 0.18)))
        d.line([cx, cy, cx, cy - r * 0.44], fill=ink, width=max(4, int(r * 0.11)))
        d.line([cx, cy, cx + r * 0.36, cy + r * 0.12], fill=ink, width=max(4, int(r * 0.11)))
        d.ellipse([cx - r * 0.09, cy - r * 0.09, cx + r * 0.09, cy + r * 0.09], fill=ink)

    elif n == "mustache":
        d.ellipse([cx - r * 0.74, cy - r * 0.24, cx + r * 0.04, cy + r * 0.28], fill=(64, 42, 28, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.04, cy - r * 0.24, cx + r * 0.74, cy + r * 0.28], fill=(64, 42, 28, 255), outline=ink, width=sw)
        d.arc([cx - r * 0.94, cy - r * 0.34, cx - r * 0.34, cy + r * 0.24], 55, 250, fill=(64, 42, 28, 255), width=max(6, int(r * 0.16)))
        d.arc([cx + r * 0.34, cy - r * 0.34, cx + r * 0.94, cy + r * 0.24], 290, 125, fill=(64, 42, 28, 255), width=max(6, int(r * 0.16)))

    elif n == "chef_hat":
        d.ellipse([cx - r * 0.72, cy - r * 0.62, cx - r * 0.05, cy + r * 0.12], fill=(252, 252, 254, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.38, cy - r * 0.84, cx + r * 0.38, cy - r * 0.02], fill=(252, 252, 254, 255), outline=ink, width=sw)
        d.ellipse([cx + r * 0.05, cy - r * 0.62, cx + r * 0.72, cy + r * 0.12], fill=(252, 252, 254, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.58, cy - r * 0.06, cx + r * 0.58, cy + r * 0.52], radius=int(r * 0.10), fill=(248, 248, 252, 255), outline=ink, width=sw)

    elif n == "phone":
        d.rounded_rectangle([cx - r * 0.44, cy - r * 0.78, cx + r * 0.44, cy + r * 0.78], radius=int(r * 0.16), fill=(36, 40, 48, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.34, cy - r * 0.58, cx + r * 0.34, cy + r * 0.52], radius=int(r * 0.06), fill=(108, 198, 246, 255))
        d.ellipse([cx - r * 0.08, cy + r * 0.58, cx + r * 0.08, cy + r * 0.72], fill=(180, 186, 196, 255))

    elif n == "pizza":
        d.polygon([(cx, cy + r * 0.78), (cx - r * 0.70, cy - r * 0.56), (cx + r * 0.70, cy - r * 0.56)], fill=(255, 206, 68, 255), outline=ink, width=sw)
        d.arc([cx - r * 0.76, cy - r * 0.76, cx + r * 0.76, cy - r * 0.34], 180, 360, fill=(214, 134, 52, 255), width=max(8, int(r * 0.24)))
        for px, py in [(-0.22, -0.22), (0.20, -0.18), (0.0, 0.18)]:
            d.ellipse([cx + px * r - r * 0.12, cy + py * r - r * 0.12, cx + px * r + r * 0.12, cy + py * r + r * 0.12], fill=(214, 48, 38, 255))

    elif n == "hair":
        d.pieslice([cx - r * 0.72, cy - r * 0.54, cx + r * 0.72, cy + r * 0.78], 180, 360, fill=(96, 62, 34, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.42, cy - r * 0.68, cx + r * 0.38, cy - r * 0.12], fill=(116, 76, 42, 255))

    elif n == "bandage":
        d.rounded_rectangle([cx - r * 0.78, cy - r * 0.28, cx + r * 0.78, cy + r * 0.28], radius=int(r * 0.20), fill=(246, 222, 194, 255), outline=ink, width=sw)
        d.rectangle([cx - r * 0.28, cy - r * 0.24, cx + r * 0.28, cy + r * 0.24], fill=(252, 240, 224, 255))

    elif n == "calendar":
        d.rounded_rectangle([cx - r * 0.72, cy - r * 0.62, cx + r * 0.72, cy + r * 0.72], radius=int(r * 0.12), fill=(250, 250, 254, 255), outline=ink, width=sw)
        d.rounded_rectangle([cx - r * 0.72, cy - r * 0.62, cx + r * 0.72, cy - r * 0.18], radius=int(r * 0.10), fill=(228, 56, 52, 255), outline=ink, width=sw)
        for gx in (-0.36, 0.0, 0.36):
            for gy in (0.04, 0.36):
                d.rectangle([cx + gx * r - r * 0.10, cy + gy * r - r * 0.10, cx + gx * r + r * 0.10, cy + gy * r + r * 0.10], fill=(190, 196, 206, 255))

    elif n == "glasses":
        d.ellipse([cx - r * 0.78, cy - r * 0.30, cx - r * 0.08, cy + r * 0.38], fill=(168, 222, 252, 190), outline=ink, width=sw)
        d.ellipse([cx + r * 0.08, cy - r * 0.30, cx + r * 0.78, cy + r * 0.38], fill=(168, 222, 252, 190), outline=ink, width=sw)
        d.line([cx - r * 0.10, cy, cx + r * 0.10, cy], fill=ink, width=sw)

    elif n == "flag_pole":
        d.rectangle([cx - r * 0.44, cy - r * 0.80, cx - r * 0.30, cy + r * 0.82], fill=(198, 204, 212, 255), outline=ink, width=sw)
        d.polygon([(cx - r * 0.30, cy - r * 0.74), (cx + r * 0.76, cy - r * 0.42), (cx - r * 0.30, cy - r * 0.08)], fill=accent or (236, 58, 54, 255), outline=ink, width=sw)

    elif n == "peanuts":
        d.ellipse([cx - r * 0.56, cy - r * 0.62, cx + r * 0.14, cy + r * 0.10], fill=(214, 168, 102, 255), outline=ink, width=sw)
        d.ellipse([cx - r * 0.16, cy - r * 0.12, cx + r * 0.58, cy + r * 0.64], fill=(214, 168, 102, 255), outline=ink, width=sw)

    elif n == "foam_bat" or n == "sword":
        col = accent or ((255, 198, 42, 255) if n == "foam_bat" else (210, 218, 228, 255))
        d.polygon([(cx - r * 0.64, cy + r * 0.64), (cx + r * 0.44, cy - r * 0.76), (cx + r * 0.72, cy - r * 0.48), (cx - r * 0.36, cy + r * 0.82)], fill=col, outline=ink, width=sw)

    else:
        # Clean fallback badge (never silent invisible failure)
        d.ellipse([cx - r * 0.68, cy - r * 0.68, cx + r * 0.68, cy + r * 0.68], fill=accent or (255, 206, 52, 255), outline=ink, width=sw)

    out = img.resize((size + int(size * 0.28), size + int(size * 0.28)), Image.Resampling.LANCZOS)
    return _add_white_outline(out, thickness=max(3, int(size * 0.032)))


def render_meme_image(img_path: pathlib.Path, size: int, style: str = "card") -> Image.Image:
    raw = Image.open(img_path).convert("RGBA")
    if style == "cutout":
        scale = size / max(raw.width, raw.height)
        r = raw.resize((max(1, int(raw.width * scale)), max(1, int(raw.height * scale))), Image.Resampling.LANCZOS)
        pad = max(10, int(size * 0.06))
        canvas = Image.new("RGBA", (r.width + pad * 2, r.height + pad * 2), (0, 0, 0, 0))
        canvas.alpha_composite(r, (pad, pad))
        return _add_white_outline(canvas, thickness=max(4, int(size * 0.024)))
    # Dark rounded reaction card (matching @whatifborders framed meme style)
    side = _fit_cover(raw, size)
    rad = max(14, int(size * 0.085))
    bw = max(5, int(size * 0.028))
    canvas = Image.new("RGBA", (size + bw * 2, size + bw * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([0, 0, canvas.width - 1, canvas.height - 1], radius=rad + bw, fill=(24, 26, 32, 255))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=rad, fill=255)
    canvas.paste(side, (bw, bw), mask)
    return canvas


def render_fx(frame_bgr: np.ndarray, fx_type: str, cx: float, cy: float, size: float, progress: float, seed: int = 1):
    """Draw procedural @whatifborders-style cartoon particles directly onto BGR frame."""
    if progress < 0.0 or progress > 1.0:
        return
    rng = np.random.default_rng(seed)
    h, w = frame_bgr.shape[:2]
    ft = fx_type.lower()

    if ft in ("smoke", "explosion", "dust"):
        count = 18 if ft == "explosion" else (14 if ft == "smoke" else 10)
        # Expanding dark-outlined flat grey smoke puffs — iconic @whatifborders look!
        alpha_fade = 1.0 if progress < 0.65 else max(0.0, 1.0 - (progress - 0.65) / 0.35)
        overlay = frame_bgr.copy()
        for i in range(count):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0.08, 0.72) * size * (progress ** 0.55)
            rise = -progress * size * (0.28 if ft == "smoke" else 0.10)
            px = int(cx + math.cos(ang) * dist)
            py = int(cy + math.sin(ang) * dist * 0.82 + rise)
            rad = int(size * rng.uniform(0.09, 0.22) * (0.45 + 0.75 * math.sin(min(progress * 1.15, 1.0) * math.pi * 0.65)))
            if rad < 3:
                continue
            if ft == "dust":
                col = (182, 202, 218)  # warm beige BGR
            else:
                g = int(rng.choice([96, 126, 152, 174]))
                col = (g, g, g)
            cv2.circle(overlay, (px, py), rad, col, -1, cv2.LINE_AA)
            cv2.circle(overlay, (px, py), rad, (26, 28, 32), max(2, int(size * 0.012)), cv2.LINE_AA)
        cv2.addWeighted(overlay, alpha_fade * 0.96, frame_bgr, 1.0 - alpha_fade * 0.96, 0, frame_bgr)

    if ft == "explosion":
        # Initial bright blast star
        if progress < 0.32:
            lp = progress / 0.32
            sr = size * (0.35 + 0.65 * lp)
            pts = []
            for i in range(16):
                a = i * math.pi / 8.0
                rr = sr * (1.0 if i % 2 == 0 else 0.48)
                pts.append([int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr)])
            arr = np.array(pts, np.int32)
            cv2.fillPoly(frame_bgr, [arr], (28, 128, 255), cv2.LINE_AA)
            arr2 = ((arr - np.array([cx, cy])) * 0.58 + np.array([cx, cy])).astype(np.int32)
            cv2.fillPoly(frame_bgr, [arr2], (72, 238, 255), cv2.LINE_AA)
        # Flying polygon confetti/debris shards with gravity
        palette = [(255, 255, 255), (242, 126, 42), (48, 218, 255), (42, 68, 224), (210, 214, 218)]
        for i in range(20):
            ang = rng.uniform(0, 2 * math.pi)
            spd = rng.uniform(0.55, 1.55) * size
            px = cx + math.cos(ang) * spd * progress
            py = cy + math.sin(ang) * spd * progress * 0.72 + (progress ** 2) * size * 0.95
            sz = max(4, int(size * rng.uniform(0.032, 0.065)))
            rot = rng.uniform(0, math.pi) + progress * rng.uniform(-7, 7)
            c, s = math.cos(rot), math.sin(rot)
            poly = np.array([
                [px + (-sz * c - -sz * 0.6 * s), py + (-sz * s + -sz * 0.6 * c)],
                [px + (sz * c - -sz * 0.6 * s), py + (sz * s + -sz * 0.6 * c)],
                [px + (sz * c - sz * 0.6 * s), py + (sz * s + sz * 0.6 * c)],
                [px + (-sz * c - sz * 0.6 * s), py + (-sz * s + sz * 0.6 * c)],
            ], np.int32)
            col = palette[i % len(palette)]
            cv2.fillPoly(frame_bgr, [poly], col, cv2.LINE_AA)
            cv2.polylines(frame_bgr, [poly], True, (24, 26, 30), max(1, int(size * 0.008)), cv2.LINE_AA)

    elif ft == "confetti":
        palette = [(54, 226, 255), (72, 92, 255), (255, 178, 42), (108, 224, 72), (240, 240, 248)]
        for i in range(30):
            ang = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
            spd = rng.uniform(0.55, 1.45) * size
            px = cx + math.cos(ang) * spd * progress
            py = cy + math.sin(ang) * spd * progress + (progress ** 2) * size * 1.35
            sz = max(4, int(size * rng.uniform(0.028, 0.055)))
            rot = rng.uniform(0, math.pi) + progress * rng.uniform(-8, 8)
            c, s = math.cos(rot), math.sin(rot)
            poly = np.array([
                [px - sz * c, py - sz * s],
                [px + sz * 0.6 * s, py - sz * 0.6 * c],
                [px + sz * c, py + sz * s],
                [px - sz * 0.6 * s, py + sz * 0.6 * c],
            ], np.int32)
            cv2.fillPoly(frame_bgr, [poly], palette[i % len(palette)], cv2.LINE_AA)
            cv2.polylines(frame_bgr, [poly], True, (24, 26, 30), 1, cv2.LINE_AA)

    elif ft == "fire":
        overlay = frame_bgr.copy()
        for i in range(14):
            ox = rng.uniform(-0.36, 0.36) * size
            oy = rng.uniform(-0.18, 0.25) * size - (progress * 1.7 + i * 0.13) % 1.0 * size * 0.52
            flick = 0.72 + 0.38 * math.sin(progress * 26.0 + i * 1.7)
            rad = max(5, int(size * rng.uniform(0.09, 0.19) * flick))
            col = (22, int(rng.uniform(82, 224)), 255)
            cv2.circle(overlay, (int(cx + ox), int(cy + oy)), rad, col, -1, cv2.LINE_AA)
        cv2.addWeighted(overlay, 0.85, frame_bgr, 0.15, 0, frame_bgr)

    elif ft == "shockwave":
        rad = int(size * (0.15 + 0.95 * (1.0 - (1.0 - progress) ** 3)))
        thick = max(2, int(size * 0.055 * (1.0 - progress)))
        alpha = max(0.0, 1.0 - progress)
        overlay = frame_bgr.copy()
        cv2.circle(overlay, (int(cx), int(cy)), rad, (255, 255, 255), thick, cv2.LINE_AA)
        cv2.addWeighted(overlay, alpha, frame_bgr, 1.0 - alpha, 0, frame_bgr)

    elif ft == "sparkles":
        for i in range(10):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0.18, 0.78) * size * (0.4 + 0.6 * progress)
            px = int(cx + math.cos(ang) * dist)
            py = int(cy + math.sin(ang) * dist)
            sr = int(size * 0.10 * math.sin(progress * math.pi))
            if sr < 2:
                continue
            pts = np.array([
                [px, py - sr], [px + sr // 4, py - sr // 4],
                [px + sr, py], [px + sr // 4, py + sr // 4],
                [px, py + sr], [px - sr // 4, py + sr // 4],
                [px - sr, py], [px - sr // 4, py - sr // 4],
            ], np.int32)
            cv2.fillPoly(frame_bgr, [pts], (92, 240, 255), cv2.LINE_AA)

    elif ft == "lightning":
        if progress < 0.65:
            pts = [(int(cx + rng.uniform(-0.18, 0.18) * size), int(cy - size * 0.65))]
            for k in range(1, 5):
                pts.append((int(cx + rng.uniform(-0.22, 0.22) * size), int(cy - size * 0.65 + k * size * 0.28)))
            pts.append((int(cx), int(cy + size * 0.65)))
            arr = np.array(pts, np.int32)
            cv2.polylines(frame_bgr, [arr], False, (36, 200, 255), max(4, int(size * 0.055)), cv2.LINE_AA)
            cv2.polylines(frame_bgr, [arr], False, (255, 255, 255), max(2, int(size * 0.025)), cv2.LINE_AA)

    elif ft == "speed_lines":
        if progress < 0.75:
            alpha = 1.0 - progress / 0.75
            overlay = frame_bgr.copy()
            for i in range(16):
                a = math.radians(i * 22.5 + rng.uniform(-5, 5))
                r1 = size * (0.42 + 0.18 * progress)
                r2 = size * (0.78 + 0.35 * progress)
                p1 = (int(cx + math.cos(a) * r1), int(cy + math.sin(a) * r1))
                p2 = (int(cx + math.cos(a) * r2), int(cy + math.sin(a) * r2))
                cv2.line(overlay, p1, p2, (255, 255, 255), max(2, int(size * 0.018)), cv2.LINE_AA)
            cv2.addWeighted(overlay, alpha, frame_bgr, 1.0 - alpha, 0, frame_bgr)
