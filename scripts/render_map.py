#!/usr/bin/env python3
"""Deterministic @whatifborders-style Web Mercator video renderer (Python + OpenCV + Pillow + FFmpeg)."""
import argparse
import json
import math
import pathlib
import subprocess
import sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

from fetch_assets import DEFAULT_FLAG_DIR, GEOJSON_PATH, load_country_index, resolve_code, ensure_flags_for_codes, collect_episode_countries
from stickers import render_avatar, render_prop, render_fx, render_meme_image

SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent
RELIEF_PATH = SKILL_ROOT / "assets" / "maps" / "ne_relief_world.jpg"
FONTS_DIR = SKILL_ROOT / "assets" / "fonts"
REF_W, REF_H = 1080, 1920
MERC_LAT_MAX = 82.0


def lon_to_mx(lon: float) -> float:
    return (lon + 180.0) / 360.0


def lat_to_my(lat: float) -> float:
    lat_c = max(-MERC_LAT_MAX, min(MERC_LAT_MAX, float(lat)))
    rad = math.radians(lat_c)
    return (1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) * 0.5


def my_to_lat(my: float) -> float:
    n = math.pi * (1.0 - 2.0 * my)
    return math.degrees(math.atan(math.sinh(n)))


def ease_val(p: float, mode: str) -> float:
    p = max(0.0, min(1.0, p))
    if mode == "linear":
        return p
    if mode == "ease_in":
        return p * p * p
    if mode == "ease_out":
        return 1.0 - (1.0 - p) ** 3
    if mode == "ease_out_back":
        c1 = 1.70158
        c3 = c1 + 1.0
        return 1.0 + c3 * ((p - 1.0) ** 3) + c1 * ((p - 1.0) ** 2)
    if mode == "bounce":
        n1, d1 = 7.5625, 2.75
        if p < 1.0 / d1:
            return n1 * p * p
        if p < 2.0 / d1:
            p -= 1.5 / d1
            return n1 * p * p + 0.75
        if p < 2.5 / d1:
            p -= 2.25 / d1
            return n1 * p * p + 0.9375
        p -= 2.625 / d1
        return n1 * p * p + 0.984375
    # ease_in_out cubic
    return 4 * p * p * p if p < 0.5 else 1.0 - ((-2 * p + 2) ** 3) / 2.0


def hex_to_bgr(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))


def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def load_font(name: str, px: int) -> ImageFont.FreeTypeFont:
    candidates = [
        FONTS_DIR / name,
        FONTS_DIR / "Rubik-Black.ttf",
        FONTS_DIR / "Montserrat-Black.ttf",
        FONTS_DIR / "Poppins-Black.ttf",
        pathlib.Path("C:/Windows/Fonts/impact.ttf"),
        pathlib.Path("C:/Windows/Fonts/arialbd.ttf"),
        pathlib.Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for p in candidates:
        if p.exists():
            return ImageFont.truetype(str(p), size=px)
    return ImageFont.load_default()


def build_mercator_basemap(relief_path: pathlib.Path, out_w: int = 4096) -> np.ndarray:
    """Reproject equirectangular Natural Earth relief raster into exact Web Mercator (EPSG:3857) world map."""
    cache = relief_path.with_name(f"ne_relief_merc_{out_w}.jpg")
    if cache.exists() and cache.stat().st_size > 100000:
        img = cv2.imread(str(cache))
        if img is not None:
            return img
    src = cv2.imread(str(relief_path))
    if src is None:
        raise RuntimeError(f"Could not read relief basemap: {relief_path}")
    sh, sw = src.shape[:2]
    out_h = out_w  # Square Web Mercator [-82..82]? Use exact y span of +/-82 deg
    # Map rows my in [lat_to_my(82), lat_to_my(-82)]
    my_top = lat_to_my(MERC_LAT_MAX)
    my_bot = lat_to_my(-MERC_LAT_MAX)
    # Use full 0..1 square Mercator mapping so mx/my match lon_to_mx/lat_to_my directly
    ys = np.linspace(0.0, 1.0, out_h, dtype=np.float32)
    lats = np.degrees(np.arctan(np.sinh(np.pi * (1.0 - 2.0 * ys))))
    src_y = np.clip((90.0 - lats) / 180.0 * (sh - 1), 0, sh - 1).astype(np.float32)
    xs = np.linspace(0.0, sw - 1, out_w, dtype=np.float32)
    map_x, map_y = np.meshgrid(xs, src_y)
    merc = cv2.remap(src, map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)

    # Slight vibrancy lift to match crisp @whatifborders teal ocean & sage terrain!
    hsv = cv2.cvtColor(merc, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.24, 0, 255)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.03, 0, 255)
    merc = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    cv2.imwrite(str(cache), merc, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    return merc


def extract_rings_merc(feature: dict) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """Return list of (outer_ring_merc, [hole_rings_merc]) normalized in [0..1] Web Mercator."""
    geom = feature["geometry"]
    gtype = geom["type"]
    polys = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
    result = []
    for poly in polys:
        if not poly:
            continue
        def conv(ring):
            arr = np.array([[lon_to_mx(pt[0]), lat_to_my(pt[1])] for pt in ring], dtype=np.float64)
            return arr
        outer = conv(poly[0])
        holes = [conv(r) for r in poly[1:]]
        result.append((outer, holes))
    return result


class WorldSceneData:
    def __init__(self, flag_dir: pathlib.Path = DEFAULT_FLAG_DIR):
        self.basemap = build_mercator_basemap(RELIEF_PATH, out_w=4096)
        self.bm_h, self.bm_w = self.basemap.shape[:2]
        self.by_iso3, self.lookup = load_country_index(GEOJSON_PATH)
        self.flag_dir = flag_dir
        self.rings_cache = {}
        self.bbox_cache = {}
        self.flag_cache = {}
        self.all_outers = []
        for iso3, entry in self.by_iso3.items():
            rings = extract_rings_merc(entry["feature"])
            self.rings_cache[iso3] = rings
            xs, ys = [], []
            for outer, _ in rings:
                self.all_outers.append(outer)
                xs.append(outer[:, 0])
                ys.append(outer[:, 1])
            if xs:
                all_x = np.concatenate(xs)
                all_y = np.concatenate(ys)
                self.bbox_cache[iso3] = (float(all_x.min()), float(all_y.min()), float(all_x.max()), float(all_y.max()))

    def resolve(self, code: str) -> str:
        return resolve_code(code, self.by_iso3, self.lookup)["iso3"]

    def get_flag_bgr(self, iso3: str) -> np.ndarray:
        if iso3 not in self.flag_cache:
            p = self.flag_dir / f"{iso3}.png"
            if not p.exists():
                entry = self.by_iso3[iso3]
                ensure_flags_for_codes([iso3], self.flag_dir)
            im = Image.open(p).convert("RGB")
            arr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
            self.flag_cache[iso3] = arr
        return self.flag_cache[iso3]

    def get_flag_pil(self, iso3: str) -> Image.Image:
        p = self.flag_dir / f"{iso3}.png"
        if not p.exists():
            ensure_flags_for_codes([iso3], self.flag_dir)
        return Image.open(p).convert("RGBA")


class CameraView:
    def __init__(self, lat: float, lon: float, span_lon: float, w: int, h: int):
        self.cx = lon_to_mx(lon)
        self.cy = lat_to_my(lat)
        self.span_x = max(0.01, float(span_lon) / 360.0)
        self.span_y = self.span_x * (h / w)
        self.w = w
        self.h = h
        self.x0 = self.cx - self.span_x * 0.5
        self.y0 = self.cy - self.span_y * 0.5

    def merc_to_px(self, mx: float, my: float) -> tuple[float, float]:
        return ((mx - self.x0) / self.span_x * self.w, (my - self.y0) / self.span_y * self.h)

    def ring_to_px(self, ring: np.ndarray, shift_dx: float = 0.0) -> np.ndarray:
        px = ((ring[:, 0] + shift_dx - self.x0) / self.span_x * self.w)
        py = ((ring[:, 1] - self.y0) / self.span_y * self.h)
        return np.stack([px, py], axis=1)


def interpolate_camera(c_prev: dict, c_cur: dict, p: float) -> tuple[float, float, float]:
    ease = ease_val(p, c_cur.get("ease", "ease_in_out"))
    lat = c_prev["lat"] + (c_cur["lat"] - c_prev["lat"]) * ease
    # Shortest longitude path
    dlon = ((c_cur["lon"] - c_prev["lon"] + 540.0) % 360.0) - 180.0
    lon = c_prev["lon"] + dlon * ease
    # Log-space zoom feels far more cinematic and natural
    sp0 = math.log(max(3.0, float(c_prev["span_lon"])))
    sp1 = math.log(max(3.0, float(c_cur["span_lon"])))
    span = math.exp(sp0 + (sp1 - sp0) * ease)
    return lat, lon, span


def sample_basemap(world: WorldSceneData, cam: CameraView) -> np.ndarray:
    """Fast affine crop from Mercator basemap with horizontal wrapping for seamless ocean/world."""
    w, h = cam.w, cam.h
    bw, bh = world.bm_w, world.bm_h
    sx = cam.span_x * bw / w
    sy = cam.span_y * bh / h
    # Check if viewport wraps horizontally across +/-180
    x_grid = (cam.x0 + (np.arange(w, dtype=np.float32) + 0.5) / w * cam.span_x) * bw
    y_grid = (cam.y0 + (np.arange(h, dtype=np.float32) + 0.5) / h * cam.span_y) * bh
    map_x = np.mod(x_grid, bw)[None, :]
    map_y = np.clip(y_grid, 0, bh - 1)[:, None]
    mx = np.broadcast_to(map_x, (h, w)).copy()
    my = np.broadcast_to(map_y, (h, w)).copy()
    return cv2.remap(world.basemap, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def _polygon_mask(world: WorldSceneData, iso3: str, cam: CameraView, transform: dict = None,
                  t_local: float = 0.0, ref_scale: float = 1.0) -> tuple[np.ndarray, list[np.ndarray], tuple[int, int, int, int]]:
    """Rasterize country polygon(s) (with holes) onto viewport uint8 mask, supporting live translate/scale/rotate."""
    w, h = cam.w, cam.h
    mask = np.zeros((h, w), dtype=np.uint8)
    rings = world.rings_cache[iso3]
    dx = dy = rot_deg = 0.0
    sc = 1.0
    if transform:
        st = float(transform.get("start", 0.0))
        dur = float(transform.get("duration", 0.45))
        p = ease_val((t_local - st) / max(dur, 1e-4), transform.get("ease", "ease_out_back"))
        dx = (float(transform.get("dx", 0.0)) + (float(transform.get("to_dx", transform.get("dx", 0.0))) - float(transform.get("dx", 0.0))) * p) * ref_scale
        dy = (float(transform.get("dy", 0.0)) + (float(transform.get("to_dy", transform.get("dy", 0.0))) - float(transform.get("dy", 0.0))) * p) * ref_scale
        sc = float(transform.get("scale", 1.0)) + (float(transform.get("to_scale", transform.get("scale", 1.0))) - float(transform.get("scale", 1.0))) * p
        rot_deg = float(transform.get("rotate", 0.0)) + (float(transform.get("to_rotate", transform.get("rotate", 0.0))) - float(transform.get("rotate", 0.0))) * p

    # Compute screen centroid of main bounding box for scale/rotation pivot
    bb = world.bbox_cache[iso3]
    best_shift = 0.0
    cx_raw = (bb[0] + bb[2]) * 0.5
    if cx_raw - cam.cx > 0.5:
        best_shift = -1.0
    elif cx_raw - cam.cx < -0.5:
        best_shift = 1.0
    piv_x, piv_y = cam.merc_to_px(cx_raw + best_shift, (bb[1] + bb[3]) * 0.5)
    cos_r, sin_r = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))

    draw_polys = []
    for shift in (-1.0, 0.0, 1.0):
        if bb[2] + shift < cam.x0 - 0.15 or bb[0] + shift > cam.x0 + cam.span_x + 0.15:
            continue
        if bb[3] < cam.y0 - 0.15 or bb[1] > cam.y0 + cam.span_y + 0.15:
            continue
        for outer, holes in rings:
            op = cam.ring_to_px(outer, shift_dx=shift)
            if transform:
                op = op - np.array([piv_x, piv_y])
                op = op * sc
                op = np.stack([op[:, 0] * cos_r - op[:, 1] * sin_r, op[:, 0] * sin_r + op[:, 1] * cos_r], axis=1)
                op = op + np.array([piv_x + dx, piv_y + dy])
            oi = np.round(op).astype(np.int32)
            # Quick reject tiny offscreen polygons
            if oi[:, 0].max() < -10 or oi[:, 0].min() > w + 10 or oi[:, 1].max() < -10 or oi[:, 1].min() > h + 10:
                continue
            cv2.fillPoly(mask, [oi], 255, cv2.LINE_AA)
            draw_polys.append(oi)
            for hr in holes:
                hp = cam.ring_to_px(hr, shift_dx=shift)
                if transform:
                    hp = (hp - np.array([piv_x, piv_y])) * sc
                    hp = np.stack([hp[:, 0] * cos_r - hp[:, 1] * sin_r, hp[:, 0] * sin_r + hp[:, 1] * cos_r], axis=1)
                    hp = hp + np.array([piv_x + dx, piv_y + dy])
                hi = np.round(hp).astype(np.int32)
                cv2.fillPoly(mask, [hi], 0, cv2.LINE_AA)
                draw_polys.append(hi)

    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return mask, draw_polys, (0, 0, 0, 0)
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return mask, draw_polys, bbox


def _fit_flag_to_bbox(flag_bgr: np.ndarray, bw: int, bh: int) -> np.ndarray:
    """Fit flag cleanly across country bbox without cropping away vertical tricolor stripes on tall countries."""
    fh, fw = flag_bgr.shape[:2]
    bw, bh = max(1, bw), max(1, bh)
    sx, sy = bw / fw, bh / fh
    s_cover = max(sx, sy)
    s_contain = min(sx, sy)
    # Prevent extreme crop (e.g. tall GBR/ITA/CHL showing only the center stripe of a 2:1 tricolor!)
    if s_cover > s_contain * 1.45:
        return cv2.resize(flag_bgr, (bw, bh), interpolation=cv2.INTER_LINEAR)
    nw, nh = max(bw, int(round(fw * s_cover))), max(bh, int(round(fh * s_cover)))
    res = cv2.resize(flag_bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = (nw - bw) // 2
    y0 = (nh - bh) // 2
    return res[y0:y0 + bh, x0:x0 + bw]


def draw_country_layer(frame: np.ndarray, world: WorldSceneData, cam: CameraView,
                       c: dict, t_local: float, ref_scale: float):
    mode = c.get("mode", "flag")
    if mode == "hide":
        return
    iso3 = world.resolve(c["code"])
    mask, polys, (x0, y0, x1, y1) = _polygon_mask(world, iso3, cam, transform=c.get("transform"), t_local=t_local, ref_scale=ref_scale)
    if x1 <= x0 or y1 <= y0:
        return
    bw, bh = x1 - x0, y1 - y0
    sub_mask = mask[y0:y1, x0:x1]
    alpha = (sub_mask.astype(np.float32) / 255.0) * float(c.get("opacity", 1.0))

    if mode == "flag":
        f_iso = world.resolve(c.get("flag", iso3))
        fill = _fit_flag_to_bbox(world.get_flag_bgr(f_iso), bw, bh)
    elif mode == "scorched":
        fill = np.full((bh, bw, 3), (38, 36, 36), dtype=np.uint8)
    elif mode == "solid":
        fill = np.full((bh, bw, 3), hex_to_bgr(c.get("color", "#FFD426")), dtype=np.uint8)
    elif mode == "burn":
        # Vibrant animated orange-yellow-red heatmap glow across polygon (matches V2 France burning!)
        yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        cx_l, cy_l = bw * 0.5, bh * 0.52
        dist = np.sqrt(((xx - cx_l) / max(1.0, bw * 0.52)) ** 2 + ((yy - cy_l) / max(1.0, bh * 0.52)) ** 2)
        wave = 0.14 * np.sin(xx / max(10.0, bw * 0.08) + t_local * 9.0) * np.cos(yy / max(10.0, bh * 0.08) - t_local * 7.0)
        heat = np.clip(1.12 - dist + wave, 0.0, 1.0)
        # BGR gradient: red (12, 24, 215) -> orange (20, 118, 255) -> bright yellow (72, 232, 255)
        b = np.clip(12 + heat * 56, 0, 255)
        g = np.clip(24 + heat * 208, 0, 255)
        r = np.clip(208 + heat * 47, 0, 255)
        fill = np.stack([b, g, r], axis=-1).astype(np.uint8)
    elif mode in ("flag_swap", "annex_sweep"):
        f_from = world.resolve(c.get("from_flag", iso3))
        f_to = world.resolve(c.get("flag", iso3))
        a_img = _fit_flag_to_bbox(world.get_flag_bgr(f_from), bw, bh)
        b_img = _fit_flag_to_bbox(world.get_flag_bgr(f_to), bw, bh)
        st = float(c.get("start", 0.0))
        dur = float(c.get("duration", 0.55))
        p = ease_val((t_local - st) / max(dur, 1e-4), "ease_in_out")
        if mode == "flag_swap":
            fill = cv2.addWeighted(b_img, p, a_img, 1.0 - p, 0)
        else:
            direction = c.get("direction", "left")
            if direction == "left":
                edge = np.linspace(0, 1, bw, dtype=np.float32)[None, :]
                wmask = np.clip((p * 1.15 - edge) * 14.0, 0, 1)[:, :, None]
            elif direction == "right":
                edge = np.linspace(1, 0, bw, dtype=np.float32)[None, :]
                wmask = np.clip((p * 1.15 - edge) * 14.0, 0, 1)[:, :, None]
            elif direction == "top":
                edge = np.linspace(0, 1, bh, dtype=np.float32)[:, None]
                wmask = np.clip((p * 1.15 - edge) * 14.0, 0, 1)[:, :, None]
            elif direction == "bottom":
                edge = np.linspace(1, 0, bh, dtype=np.float32)[:, None]
                wmask = np.clip((p * 1.15 - edge) * 14.0, 0, 1)[:, :, None]
            else:
                yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
                edge = np.sqrt(((xx - bw * 0.5) / max(1, bw * 0.5)) ** 2 + ((yy - bh * 0.5) / max(1, bh * 0.5)) ** 2) / 1.42
                wmask = np.clip((p * 1.15 - edge) * 14.0, 0, 1)[:, :, None]
            fill = (b_img * wmask + a_img * (1.0 - wmask)).astype(np.uint8)
    else:
        fill = _fit_flag_to_bbox(world.get_flag_bgr(iso3), bw, bh)

    roi = frame[y0:y1, x0:x1].astype(np.float32)
    a3 = alpha[:, :, None]
    frame[y0:y1, x0:x1] = np.clip(fill.astype(np.float32) * a3 + roi * (1.0 - a3), 0, 255).astype(np.uint8)

    border_w = max(1, int(round(float(c.get("border_width", 2.8)) * ref_scale)))
    border_col = hex_to_bgr(c.get("border_color", "#15181B"))
    if border_w > 0 and polys:
        cv2.polylines(frame, polys, True, border_col, border_w, cv2.LINE_AA)


def draw_subtle_world_borders(frame: np.ndarray, world: WorldSceneData, cam: CameraView, ref_scale: float):
    w, h = cam.w, cam.h
    thick = max(1, int(round(1.8 * ref_scale)))
    col = (58, 72, 62)  # crisp muted olive-charcoal BGR
    segs = []
    for outer in world.all_outers:
        xmin, xmax = float(outer[:, 0].min()), float(outer[:, 0].max())
        ymin, ymax = float(outer[:, 1].min()), float(outer[:, 1].max())
        if ymax < cam.y0 - 0.05 or ymin > cam.y0 + cam.span_y + 0.05:
            continue
        for shift in (-1.0, 0.0, 1.0):
            if xmax + shift < cam.x0 - 0.05 or xmin + shift > cam.x0 + cam.span_x + 0.05:
                continue
            pts = np.round(cam.ring_to_px(outer, shift_dx=shift)).astype(np.int32)
            segs.append(pts)
    if segs:
        cv2.polylines(frame, segs, True, col, thick, cv2.LINE_AA)


def apply_lighting(frame: np.ndarray, lighting: str):
    if lighting == "night":
        # Rich slate-blue night tint (matches V1 "one night" mood shift!)
        tint = np.full_like(frame, (78, 42, 18))  # dark blue-slate BGR
        cv2.addWeighted(frame, 0.56, tint, 0.44, -6, frame)
    elif lighting == "tension":
        tint = np.full_like(frame, (44, 34, 24))
        cv2.addWeighted(frame, 0.72, tint, 0.28, -4, frame)
    elif lighting == "chaos":
        tint = np.full_like(frame, (18, 28, 92))
        cv2.addWeighted(frame, 0.86, tint, 0.14, 0, frame)


def composite_rgba_sticker(frame_bgr: np.ndarray, sticker: Image.Image, cx: float, cy: float,
                           scale: float = 1.0, rotate_deg: float = 0.0, alpha_mult: float = 1.0,
                           flip_x: bool = False):
    if alpha_mult <= 0.01 or scale <= 0.02:
        return
    im = sticker
    if flip_x:
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if abs(scale - 1.0) > 0.015:
        nw = max(2, int(round(im.width * scale)))
        nh = max(2, int(round(im.height * scale)))
        im = im.resize((nw, nh), Image.Resampling.BILINEAR)
    if abs(rotate_deg) > 0.5:
        im = im.rotate(-rotate_deg, resample=Image.Resampling.BILINEAR, expand=True)
    arr = np.array(im)
    sh, sw = arr.shape[:2]
    fh, fw = frame_bgr.shape[:2]
    x0 = int(round(cx - sw * 0.5))
    y0 = int(round(cy - sh * 0.5))
    # Clip overlap box cleanly
    ix0, iy0 = max(0, x0), max(0, y0)
    ix1, iy1 = min(fw, x0 + sw), min(fh, y0 + sh)
    if ix1 <= ix0 or iy1 <= iy0:
        return
    sx0, sy0 = ix0 - x0, iy0 - y0
    sx1, sy1 = sx0 + (ix1 - ix0), sy0 + (iy1 - iy0)
    patch = arr[sy0:sy1, sx0:sx1]
    a = (patch[:, :, 3:4].astype(np.float32) / 255.0) * alpha_mult
    rgb = patch[:, :, :3][:, :, ::-1].astype(np.float32)  # RGB -> BGR
    roi = frame_bgr[iy0:iy1, ix0:ix1].astype(np.float32)
    frame_bgr[iy0:iy1, ix0:ix1] = np.clip(rgb * a + roi * (1.0 - a), 0, 255).astype(np.uint8)


def _motion_state(motion: str, t_rel: float, dur_life: float = None) -> tuple[float, float, float, float, float]:
    """Return (scale, rotate_deg, dx_frac, dy_frac, alpha)."""
    sc, rot, dx, dy, alpha = 1.0, 0.0, 0.0, 0.0, 1.0
    if motion == "pop":
        if t_rel < 0.22:
            sc = max(0.05, ease_val(t_rel / 0.22, "ease_out_back"))
    elif motion == "bounce":
        if t_rel < 0.35:
            sc = max(0.05, ease_val(t_rel / 0.22, "ease_out_back"))
        dy = -abs(math.sin(t_rel * 7.5)) * 0.14
    elif motion == "shake":
        if t_rel < 0.18:
            sc = max(0.1, ease_val(t_rel / 0.18, "ease_out_back"))
        dx = math.sin(t_rel * 48.0) * 0.08
        rot = math.sin(t_rel * 36.0) * 5.0
    elif motion == "wobble":
        rot = math.sin(t_rel * 11.0) * 8.0
        sc = 1.0 + 0.04 * math.sin(t_rel * 8.0)
    elif motion == "spin":
        rot = t_rel * 360.0
    elif motion == "pulse":
        sc = 1.0 + 0.09 * math.sin(t_rel * 10.0)
    elif motion == "fade":
        alpha = min(1.0, t_rel / 0.25)
    elif motion == "fly":
        dy = math.sin(t_rel * 8.0) * 0.06
        rot = math.sin(t_rel * 8.0) * 4.0
    if dur_life is not None and t_rel > dur_life - 0.18:
        alpha *= max(0.0, (dur_life - t_rel) / 0.18)
    return sc, rot, dx, dy, alpha


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], []
    for w in words:
        cand = " ".join(cur + [w])
        box = draw.textbbox((0, 0), cand, font=font, stroke_width=0)
        if box[2] - box[0] <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def draw_hook_banner(frame_bgr: np.ndarray, text: str, font_name: str, t_global: float, hook_dur: float, ref_scale: float):
    if not text or t_global > hook_dur:
        return
    h, w = frame_bgr.shape[:2]
    # Crisp pop-in + clean fade out right at end
    sc = 1.0
    if t_global < 0.18:
        sc = max(0.5, ease_val(t_global / 0.18, "ease_out_back"))
    alpha = 1.0
    if t_global > hook_dur - 0.18:
        alpha = max(0.0, (hook_dur - t_global) / 0.18)

    font_px = max(24, int(round(68 * ref_scale * min(1.06, sc))))
    stroke = max(3, int(round(11 * ref_scale)))
    font = load_font(font_name, font_px)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    lines = _wrap_lines(d, text.upper(), font, int(w * 0.86))
    line_h = int(font_px * 1.16)
    y_start = int(h * 0.115)
    for idx, line in enumerate(lines):
        bbox = d.textbbox((0, 0), line, font=font, stroke_width=stroke)
        lw = bbox[2] - bbox[0]
        x = (w - lw) // 2
        y = y_start + idx * line_h
        # Soft drop shadow
        d.text((x + int(4 * ref_scale), y + int(6 * ref_scale)), line, font=font,
               fill=(0, 0, 0, int(130 * alpha)), stroke_width=stroke, stroke_fill=(0, 0, 0, int(130 * alpha)))
        d.text((x, y), line, font=font, fill=(255, 255, 255, int(255 * alpha)),
               stroke_width=stroke, stroke_fill=(12, 14, 18, int(255 * alpha)))
    composite_rgba_sticker(frame_bgr, overlay, w * 0.5, h * 0.5, scale=1.0, alpha_mult=1.0)


def chunk_words(words: list[dict], max_words: int = 3, max_chars: int = 18) -> list[list[dict]]:
    if not words:
        return []
    chunks = []
    cur = []
    cur_chars = 0
    for w in words:
        wl = len(w["w"])
        if cur and (len(cur) >= max_words or cur_chars + 1 + wl > max_chars):
            chunks.append(cur)
            cur = []
            cur_chars = 0
        cur.append(w)
        cur_chars += (wl + (1 if len(cur) > 1 else 0))
        if w["w"].endswith((".", "!", "?", ",")):
            chunks.append(cur)
            cur = []
            cur_chars = 0
    if cur:
        # Merge orphan 1-word tail only if combined width stays compact
        if chunks and len(cur) == 1 and len(chunks[-1]) < 3 and sum(len(x["w"]) + 1 for x in chunks[-1]) + len(cur[0]["w"]) <= max_chars + 2:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks


def draw_captions(frame_bgr: np.ndarray, words: list[dict], t_global: float,
                  font_name: str, highlight_hex: str, y_frac: float, ref_scale: float):
    if not words:
        return
    chunks = chunk_words(words, max_words=3)
    active_chunk = None
    active_idx = -1
    for ch in chunks:
        if ch[0]["s"] - 0.04 <= t_global <= ch[-1]["e"] + 0.14:
            active_chunk = ch
            break
    if not active_chunk:
        return
    for i, wd in enumerate(active_chunk):
        if wd["s"] - 0.03 <= t_global <= wd["e"] + 0.04:
            active_idx = i
            break
    if active_idx == -1:
        active_idx = len(active_chunk) - 1 if t_global >= active_chunk[-1]["e"] else 0

    h, w = frame_bgr.shape[:2]
    font_px = max(22, int(round(64 * ref_scale)))
    stroke = max(3, int(round(10.5 * ref_scale)))
    font = load_font(font_name, font_px)
    hi_rgb = hex_to_rgb(highlight_hex)

    # Render inline word-by-word with exact measured spacing
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    display_words = [x["w"].upper() for x in active_chunk]
    space_w = int(font_px * 0.28)
    widths = [tmp.textbbox((0, 0), dw, font=font, stroke_width=0)[2] for dw in display_words]
    total_w = sum(widths) + space_w * (len(display_words) - 1)
    # Shrink slightly if chunk is wide
    while total_w > w * 0.88 and font_px > 20:
        font_px -= 3
        font = load_font(font_name, font_px)
        space_w = int(font_px * 0.28)
        widths = [tmp.textbbox((0, 0), dw, font=font, stroke_width=0)[2] for dw in display_words]
        total_w = sum(widths) + space_w * (len(display_words) - 1)

    pad = stroke + int(14 * ref_scale)
    top_pad = pad
    band_h = int(font_px * 1.42) + pad * 2
    band = Image.new("RGBA", (total_w + pad * 2, band_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    xc = pad
    # Center vertically accounting for baseline/descenders
    sample_box = d.textbbox((0, 0), "HY", font=font, stroke_width=0)
    text_h = sample_box[3] - sample_box[1]
    y_draw = (band_h - text_h) // 2 - sample_box[1]
    for i, (dw, ww) in enumerate(zip(display_words, widths)):
        col = (*hi_rgb, 255) if i == active_idx else (255, 255, 255, 255)
        d.text((xc + int(3 * ref_scale), y_draw + int(5 * ref_scale)), dw, font=font,
               fill=(0, 0, 0, 150), stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
        d.text((xc, y_draw), dw, font=font, fill=col, stroke_width=stroke, stroke_fill=(10, 12, 16, 255))
        xc += ww + space_w

    composite_rgba_sticker(frame_bgr, band, w * 0.5, h * y_frac, scale=1.0)


def _anchor_pos(spec: dict, cam: CameraView, p_move: float) -> tuple[float, float]:
    if "lat" in spec and "lon" in spec:
        lat0, lon0 = float(spec["lat"]), float(spec["lon"])
        lat1 = float(spec.get("to_lat", lat0))
        lon1 = float(spec.get("to_lon", lon0))
        lat = lat0 + (lat1 - lat0) * p_move
        dlon = ((lon1 - lon0 + 540.0) % 360.0) - 180.0
        lon = lon0 + dlon * p_move
        mx, my = lon_to_mx(lon), lat_to_my(lat)
        # Shortest wrap relative to camera center
        if mx - cam.cx > 0.5:
            mx -= 1.0
        elif mx - cam.cx < -0.5:
            mx += 1.0
        return cam.merc_to_px(mx, my)
    x0, y0 = float(spec["x"]), float(spec["y"])
    x1 = float(spec.get("to_x", x0))
    y1 = float(spec.get("to_y", y0))
    return ((x0 + (x1 - x0) * p_move) * cam.w, (y0 + (y1 - y0) * p_move) * cam.h)


def render_video(episode_path: pathlib.Path, timing_path: pathlib.Path, master_audio: pathlib.Path,
                 out_mp4: pathlib.Path, preview: bool = False):
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    timing = json.loads(timing_path.read_text(encoding="utf-8"))
    out_cfg = ep.get("output", {})
    defaults = ep.get("defaults", {})

    w = 540 if preview else int(out_cfg.get("width", REF_W))
    h = 960 if preview else int(out_cfg.get("height", REF_H))
    fps = int(out_cfg.get("fps", 30))
    font_name = out_cfg.get("font", "Montserrat-Black.ttf")
    crf = 24 if preview else int(out_cfg.get("crf", 19))
    preset = "veryfast" if preview else "medium"
    ref_scale = w / REF_W

    ensure_flags_for_codes(collect_episode_countries(ep))
    world = WorldSceneData()

    # Pre-build sticker caches (avatars, props, meme images) for blinding render speed!
    avatar_cache = {}
    prop_cache = {}
    img_cache = {}

    beats_ep = ep["beats"]
    t_map = {b["id"]: b for b in timing["beats"]}
    total_dur = float(timing["duration"])
    total_frames = int(round(total_dur * fps))

    # Build resolved state list (inheriting camera & optional countries)
    resolved_beats = []
    prev_cam = None
    prev_countries = []
    prev_lighting = defaults.get("lighting", "day")
    for b in beats_ep:
        bt = t_map[b["id"]]
        cam_cfg = b.get("camera", prev_cam)
        if b.get("inherit_countries") and prev_countries:
            merged = {world.resolve(c["code"]): dict(c) for c in prev_countries}
            for c in b.get("countries", []):
                merged[world.resolve(c["code"])] = dict(c)
            countries = list(merged.values())
        else:
            countries = list(b.get("countries", []))
        lighting = b.get("lighting", prev_lighting)
        resolved_beats.append({
            "ep": b,
            "t": bt,
            "cam": cam_cfg,
            "prev_cam": prev_cam or cam_cfg,
            "countries": countries,
            "lighting": lighting,
        })
        prev_cam = cam_cfg
        prev_countries = countries
        prev_lighting = lighting

        # Warm sticker caches
        for a in b.get("avatars", []):
            iso3 = world.resolve(a["country"])
            sz = max(24, int(round(float(a.get("size", 180)) * ref_scale)))
            key = (iso3, (a.get("expression") or "neutral").lower(), sz, a.get("hat"))
            if key not in avatar_cache:
                avatar_cache[key] = render_avatar(world.get_flag_pil(iso3), key[1], sz, hat=a.get("hat"))
        for p in b.get("props", []):
            sz = max(20, int(round(float(p.get("size", 150)) * ref_scale)))
            key = (p["name"].lower(), sz, p.get("color"))
            if key not in prop_cache:
                prop_cache[key] = render_prop(key[0], sz, color=key[2])
        for im in b.get("images", []):
            ip = pathlib.Path(im["path"])
            if not ip.is_absolute():
                ip = episode_path.parent / ip
            sz = max(40, int(round(float(im.get("size", 260)) * ref_scale)))
            key = (str(ip), sz, im.get("style", "card"))
            if key not in img_cache:
                img_cache[key] = render_meme_image(ip, sz, style=key[2])

    hook_text = ep.get("hook_text", "")
    # Auto-align hook exit to end of beat 1 when hook_duration is omitted or 0
    hook_dur = float(ep["hook_duration"]) if ep.get("hook_duration") is not None else float(resolved_beats[0]["t"]["end"])
    hi_hex = defaults.get("caption_highlight", "#FEE336")
    cap_y = float(defaults.get("caption_y_frac", 0.71))

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-i", str(master_audio),
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    bi = 0
    rng_shake = np.random.default_rng(7)
    try:
        for fi in range(total_frames):
            t_g = fi / fps
            while bi + 1 < len(resolved_beats) and t_g >= resolved_beats[bi]["t"]["end"]:
                bi += 1
            rb = resolved_beats[bi]
            bep = rb["ep"]
            bt = rb["t"]
            t_local = max(0.0, t_g - bt["start"])
            b_dur = max(0.1, bt["end"] - bt["start"])

            cam_cur = rb["cam"]
            if bep.get("cut") or bi == 0 or cam_cur.get("ease") == "cut":
                lat, lon, span = cam_cur["lat"], cam_cur["lon"], cam_cur["span_lon"]
            else:
                pan_dur = float(cam_cur.get("pan_duration", min(0.45, b_dur * 0.5)))
                lat, lon, span = interpolate_camera(rb["prev_cam"], cam_cur, t_local / max(0.05, pan_dur))
            # Subtle alive micro-zoom drift
            drift = float(cam_cur.get("drift", 0.025))
            span = span * (1.0 - drift * (t_local / b_dur))
            # Impact shake
            shake = float(cam_cur.get("shake", 0.0)) * ref_scale
            if shake > 0.1:
                decay = max(0.0, 1.0 - t_local / min(0.65, b_dur))
                lon += math.sin(fi * 2.1) * shake * decay * 0.015
                lat += math.cos(fi * 2.7) * shake * decay * 0.008

            cam = CameraView(lat, lon, span, w, h)
            frame = sample_basemap(world, cam)
            draw_subtle_world_borders(frame, world, cam, ref_scale)

            for c in rb["countries"]:
                draw_country_layer(frame, world, cam, c, t_local, ref_scale)

            apply_lighting(frame, rb["lighting"])

            # Procedural FX under/around stickers
            for fx in bep.get("fx", []):
                st = float(fx.get("at", 0.0))
                dur = float(fx.get("duration", 1.0))
                if st <= t_local <= st + dur:
                    fx_x, fx_y = _anchor_pos(fx, cam, 0.0)
                    render_fx(frame, fx["type"], fx_x, fx_y, float(fx.get("size", 280)) * ref_scale,
                              (t_local - st) / max(0.05, dur), seed=int(fx.get("seed", 1)))

            # Props
            for p in bep.get("props", []):
                st = float(p.get("at", 0.0))
                life = p.get("duration")
                if t_local < st or (life is not None and t_local > st + float(life)):
                    continue
                t_rel = t_local - st
                mdur = float(p.get("move_duration", max(0.25, b_dur - st)))
                pm = ease_val(t_rel / max(0.05, mdur), "ease_in_out")
                px, py = _anchor_pos(p, cam, pm)
                sc, rot_m, dx_f, dy_f, alpha = _motion_state(p.get("motion", "pop"), t_rel, float(life) if life else None)
                sz = max(20, int(round(float(p.get("size", 150)) * ref_scale)))
                r0 = float(p.get("rotate", 0.0))
                r1 = float(p.get("to_rotate", r0))
                rot = r0 + (r1 - r0) * pm + rot_m
                sticker = prop_cache[(p["name"].lower(), sz, p.get("color"))]
                composite_rgba_sticker(frame, sticker, px + dx_f * sz, py + dy_f * sz,
                                       scale=sc, rotate_deg=rot, alpha_mult=alpha, flip_x=bool(p.get("flip_x", False)))

            # Avatars
            for a in bep.get("avatars", []):
                st = float(a.get("at", 0.0))
                life = a.get("duration")
                if t_local < st or (life is not None and t_local > st + float(life)):
                    continue
                t_rel = t_local - st
                mdur = float(a.get("move_duration", max(0.25, b_dur - st)))
                pm = ease_val(t_rel / max(0.05, mdur), "ease_in_out")
                ax, ay = _anchor_pos(a, cam, pm)
                sc, rot_m, dx_f, dy_f, alpha = _motion_state(a.get("motion", "pop"), t_rel, float(life) if life else None)
                sh_amp = float(a.get("shake", 0.0)) * ref_scale
                if sh_amp > 0:
                    ax += math.sin(fi * 2.9) * sh_amp
                    ay += math.cos(fi * 3.7) * sh_amp * 0.6
                iso3 = world.resolve(a["country"])
                sz = max(24, int(round(float(a.get("size", 180)) * ref_scale)))
                sticker = avatar_cache[(iso3, (a.get("expression") or "neutral").lower(), sz, a.get("hat"))]
                composite_rgba_sticker(frame, sticker, ax + dx_f * sz, ay + dy_f * sz,
                                       scale=sc, rotate_deg=rot_m, alpha_mult=alpha)

            # Optional user-supplied meme images
            for im in bep.get("images", []):
                st = float(im.get("at", 0.0))
                life = im.get("duration")
                if t_local < st or (life is not None and t_local > st + float(life)):
                    continue
                t_rel = t_local - st
                ix, iy = _anchor_pos(im, cam, 0.0)
                sc, rot_m, dx_f, dy_f, alpha = _motion_state(im.get("motion", "pop"), t_rel, float(life) if life else None)
                ip = pathlib.Path(im["path"])
                if not ip.is_absolute():
                    ip = episode_path.parent / ip
                sz = max(40, int(round(float(im.get("size", 260)) * ref_scale)))
                sticker = img_cache[(str(ip), sz, im.get("style", "card"))]
                composite_rgba_sticker(frame, sticker, ix + dx_f * sz, iy + dy_f * sz,
                                       scale=sc, rotate_deg=rot_m, alpha_mult=alpha)

            # Top premise hook banner
            draw_hook_banner(frame, hook_text, font_name, t_g, hook_dur, ref_scale)

            # Word-highlighted lower-middle captions
            if bep.get("show_caption", True) and bep.get("caption", None) != "":
                words = bt["words"]
                if bep.get("caption"):
                    # Preserve timing across custom caption words
                    cap_tokens = bep["caption"].split()
                    if len(cap_tokens) == len(words):
                        words = [{"w": ct, "s": wd["s"], "e": wd["e"]} for ct, wd in zip(cap_tokens, words)]
                draw_captions(frame, words, t_g, font_name, hi_hex, cap_y, ref_scale)

            proc.stdin.write(frame.tobytes())
            if fi > 0 and fi % (fps * 5) == 0:
                print(f"  Rendered {fi}/{total_frames} frames ({t_g:.1f}s / {total_dur:.1f}s)", flush=True)
    finally:
        if proc.stdin:
            proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg encode failed with code {ret}")
    print(f"Rendered {'PREVIEW' if preview else 'FINAL'}: {out_mp4} ({w}x{h} @ {fps}fps, {total_dur:.2f}s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("episode_json")
    ap.add_argument("timing_json")
    ap.add_argument("master_audio")
    ap.add_argument("output_mp4")
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    render_video(
        pathlib.Path(args.episode_json),
        pathlib.Path(args.timing_json),
        pathlib.Path(args.master_audio),
        pathlib.Path(args.output_mp4),
        preview=args.preview,
    )


if __name__ == "__main__":
    main()
