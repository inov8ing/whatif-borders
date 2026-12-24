#!/usr/bin/env python3
"""Resolve country codes against bundled Natural Earth 50m GeoJSON and cache national flags."""
import argparse
import json
import pathlib
import sys
import requests

SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent
GEOJSON_PATH = SKILL_ROOT / "assets" / "maps" / "ne_50m_countries.geojson"
DEFAULT_FLAG_DIR = SKILL_ROOT / "assets" / "flags"

# Natural Earth quirks where ISO_A2 / ISO_A3 is "-99"
MANUAL_ISO2 = {
    "FRA": "fr",
    "NOR": "no",
    "CYP": "cy",
    "KOS": "xk",
    "XKX": "xk",
    "SOM": "so",
    "TWN": "tw",
    "SOL": "so",
}

ALIASES = {
    "UK": "GBR",
    "ENGLAND": "GBR",
    "BRITAIN": "GBR",
    "GREAT BRITAIN": "GBR",
    "UNITED STATES": "USA",
    "US": "USA",
    "AMERICA": "USA",
    "RUSSIA": "RUS",
    "TURKEY": "TUR",
    "TÜRKIYE": "TUR",
    "SOUTH KOREA": "KOR",
    "NORTH KOREA": "PRK",
    "UAE": "ARE",
    "CZECHIA": "CZE",
    "CZECH REPUBLIC": "CZE",
    "DR CONGO": "COD",
    "VIETNAM": "VNM",
    "IRAN": "IRN",
    "SYRIA": "SYR",
    "VENEZUELA": "VEN",
    "BOLIVIA": "BOL",
    "TANZANIA": "TZA",
    "LAOS": "LAO",
    "MOLDOVA": "MDA",
    "NORTH MACEDONIA": "MKD",
    "HOLLAND": "NLD",
    "NETHERLANDS": "NLD",
}


def load_country_index(geojson_path: pathlib.Path = GEOJSON_PATH):
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    by_iso3 = {}
    lookup = {}
    for feat in data["features"]:
        props = feat.get("properties", {})
        iso3 = props.get("ISO_A3")
        adm0 = props.get("ADM0_A3")
        if not iso3 or iso3 == "-99":
            iso3 = adm0 or props.get("SOV_A3")
        iso2 = props.get("ISO_A2")
        if not iso2 or iso2 == "-99":
            iso2 = props.get("ISO_A2_EH")
        if (not iso2 or iso2 == "-99") and iso3 in MANUAL_ISO2:
            iso2 = MANUAL_ISO2[iso3]
        iso3_u = str(iso3).upper()
        iso2_l = str(iso2).lower() if iso2 and iso2 != "-99" else ""
        if iso3_u in MANUAL_ISO2 and not iso2_l:
            iso2_l = MANUAL_ISO2[iso3_u]
        entry = {
            "iso3": iso3_u,
            "iso2": iso2_l,
            "name": props.get("NAME") or props.get("ADMIN") or iso3_u,
            "feature": feat,
        }
        # Keep the larger feature if duplicate ISO3 (rare)
        if iso3_u not in by_iso3:
            by_iso3[iso3_u] = entry
        for key in [
            iso3_u,
            adm0,
            props.get("ISO_A3_EH"),
            props.get("BRK_A3"),
            iso2_l.upper() if iso2_l else None,
            props.get("NAME"),
            props.get("NAME_LONG"),
            props.get("ADMIN"),
            props.get("FORMAL_EN"),
        ]:
            if key and str(key) != "-99":
                lookup[str(key).upper()] = iso3_u
    return by_iso3, lookup


def resolve_code(code: str, by_iso3: dict, lookup: dict):
    raw = str(code).strip().upper()
    if raw in ALIASES:
        raw = ALIASES[raw]
    iso3 = lookup.get(raw)
    if not iso3 or iso3 not in by_iso3:
        raise KeyError(f"Unknown country code or name: '{code}'")
    return by_iso3[iso3]


def fetch_flag(iso3: str, iso2: str, flag_dir: pathlib.Path = DEFAULT_FLAG_DIR, width: int = 640) -> pathlib.Path:
    flag_dir.mkdir(parents=True, exist_ok=True)
    out = flag_dir / f"{iso3.upper()}.png"
    if out.exists() and out.stat().st_size > 200:
        return out
    if not iso2 or len(iso2) != 2:
        raise RuntimeError(f"No ISO-2 mapping for '{iso3}' — place {out.name} manually in {flag_dir}")
    # Prefer flagcdn.com (Public Domain flag rasters); fallback to lipis/flag-icons PNG on GitHub
    urls = [
        f"https://flagcdn.com/w{width}/{iso2.lower()}.png",
        f"https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{iso2.lower()}.svg",
    ]
    headers = {"User-Agent": "whatif-borders/1.0"}
    last_err = None
    for url in urls:
        if not url.endswith(".png"):
            continue
        try:
            r = requests.get(url, headers=headers, timeout=25)
            r.raise_for_status()
            if r.content[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError("Response was not a valid PNG")
            out.write_bytes(r.content)
            return out
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Could not download flag for {iso3} ({iso2}): {last_err}")


def collect_episode_countries(episode: dict) -> list[str]:
    codes = set()
    for beat in episode.get("beats", []):
        for c in beat.get("countries", []):
            if c.get("code"):
                codes.add(c["code"])
            if c.get("flag"):
                codes.add(c["flag"])
            if c.get("from_flag"):
                codes.add(c["from_flag"])
        for a in beat.get("avatars", []):
            if a.get("country"):
                codes.add(a["country"])
    return sorted(codes)


def ensure_flags_for_codes(codes: list[str], flag_dir: pathlib.Path = DEFAULT_FLAG_DIR) -> dict[str, pathlib.Path]:
    by_iso3, lookup = load_country_index()
    result = {}
    for code in codes:
        entry = resolve_code(code, by_iso3, lookup)
        iso3 = entry["iso3"]
        result[iso3] = fetch_flag(iso3, entry["iso2"], flag_dir=flag_dir)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("flags", help="Download flags for comma-separated country codes")
    p1.add_argument("codes")
    p1.add_argument("--cache-dir", default=str(DEFAULT_FLAG_DIR))
    p2 = sub.add_parser("episode", help="Download all flags referenced by an episode.json")
    p2.add_argument("episode_json")
    p2.add_argument("--cache-dir", default=str(DEFAULT_FLAG_DIR))
    p3 = sub.add_parser("lookup", help="Resolve a country name or ISO code")
    p3.add_argument("query")
    args = ap.parse_args()

    if args.cmd == "lookup":
        by_iso3, lookup = load_country_index()
        e = resolve_code(args.query, by_iso3, lookup)
        print(json.dumps({k: e[k] for k in ("iso3", "iso2", "name")}, indent=2))
    elif args.cmd == "flags":
        codes = [c.strip() for c in args.codes.split(",") if c.strip()]
        res = ensure_flags_for_codes(codes, pathlib.Path(args.cache_dir))
        for k, v in sorted(res.items()):
            print(f"  {k} -> {v}")
    else:
        ep = json.loads(pathlib.Path(args.episode_json).read_text(encoding="utf-8"))
        codes = collect_episode_countries(ep)
        res = ensure_flags_for_codes(codes, pathlib.Path(args.cache_dir))
        print(f"Cached {len(res)} flags in {args.cache_dir}: {', '.join(sorted(res))}")


if __name__ == "__main__":
    main()
