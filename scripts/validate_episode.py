#!/usr/bin/env python3
"""Validate episode.json against schema, Natural Earth borders, SFX assets, and pacing rules."""
import argparse
import json
import pathlib
import sys
import jsonschema

from fetch_assets import load_country_index, resolve_code
from stickers import VALID_EXPRESSIONS, VALID_PROPS, VALID_FX

SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA_PATH = SKILL_ROOT / "schemas" / "episode.schema.json"
SFX_DIR = SKILL_ROOT / "assets" / "sfx"


def validate(episode_path: pathlib.Path) -> tuple[list[str], list[str]]:
    errors = []
    warnings = []
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for err in sorted(v.iter_errors(ep), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"Schema [{loc}]: {err.message}")

    by_iso3, lookup = load_country_index()
    seen_ids = set()
    total_words = 0
    has_camera = False

    for i, b in enumerate(ep.get("beats", [])):
        bid = b.get("id", f"idx{i}")
        if bid in seen_ids:
            errors.append(f"Duplicate beat id: '{bid}'")
        seen_ids.add(bid)

        if "camera" in b:
            has_camera = True
        elif not has_camera:
            errors.append(f"Beat '{bid}' has no camera and no previous camera to inherit")

        wc = len(b.get("text", "").split())
        total_words += wc
        if wc > 9:
            warnings.append(f"Beat '{bid}' has {wc} words (target 3-6 words for snappy deadpan cuts)")

        for c in b.get("countries", []):
            for field in ("code", "flag", "from_flag"):
                if c.get(field):
                    try:
                        resolve_code(c[field], by_iso3, lookup)
                    except KeyError as e:
                        errors.append(f"Beat '{bid}' country.{field}: {e}")

        for a in b.get("avatars", []):
            try:
                resolve_code(a["country"], by_iso3, lookup)
            except KeyError as e:
                errors.append(f"Beat '{bid}' avatar.country: {e}")
            expr = (a.get("expression") or "neutral").lower()
            if expr not in VALID_EXPRESSIONS:
                warnings.append(f"Beat '{bid}' unknown avatar expression '{expr}' (falls back to neutral)")
            if not (("lat" in a and "lon" in a) or ("x" in a and "y" in a)):
                errors.append(f"Beat '{bid}' avatar needs (lat, lon) or (x, y)")

        for p in b.get("props", []):
            pname = p["name"].lower()
            if pname not in VALID_PROPS:
                warnings.append(f"Beat '{bid}' unknown prop '{pname}' (uses fallback badge)")
            if not (("lat" in p and "lon" in p) or ("x" in p and "y" in p)):
                errors.append(f"Beat '{bid}' prop '{pname}' needs (lat, lon) or (x, y)")

        for fx in b.get("fx", []):
            if fx["type"].lower() not in VALID_FX:
                errors.append(f"Beat '{bid}' unsupported fx type '{fx['type']}'")
            if not (("lat" in fx and "lon" in fx) or ("x" in fx and "y" in fx)):
                errors.append(f"Beat '{bid}' fx '{fx['type']}' needs (lat, lon) or (x, y)")

        for im in b.get("images", []):
            ip = pathlib.Path(im["path"])
            if not ip.is_absolute():
                ip = episode_path.parent / ip
            if not ip.exists():
                errors.append(f"Beat '{bid}' image not found: {ip}")

        for sx in b.get("sfx", []):
            sp = SFX_DIR / f"{sx['sound']}.wav"
            if not sp.exists():
                errors.append(f"Beat '{bid}' missing SFX wav: {sp.name} (run sfx_pack.py?)")

    if total_words < 55:
        warnings.append(f"Total script is short ({total_words} words; typical target 85-115 words for 30-45s)")
    elif total_words > 140:
        warnings.append(f"Total script is long ({total_words} words; typical target 85-115 words for 30-45s)")

    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("episode_json")
    args = ap.parse_args()
    errors, warnings = validate(pathlib.Path(args.episode_json))
    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}")
    if errors:
        print(f"FAILED ({len(errors)} errors, {len(warnings)} warnings)")
        sys.exit(1)
    print(f"VALID (0 errors, {len(warnings)} warnings)")


if __name__ == "__main__":
    main()
