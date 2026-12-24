#!/usr/bin/env python3
"""Check environment readiness for the whatif-borders skill."""
import importlib.util
import json
import os
import pathlib
import shutil
import sys

SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent

REQUIRED_MODULES = [
    ("numpy", "pip install numpy"),
    ("PIL", "pip install pillow"),
    ("cv2", "pip install opencv-python"),
    ("shapely", "pip install shapely"),
    ("scipy", "pip install scipy"),
    ("requests", "pip install requests"),
    ("soundfile", "pip install soundfile"),
    ("jsonschema", "pip install jsonschema"),
]

OPTIONAL_MODULES = [
    ("kokoro_onnx", "Recommended local TTS backend"),
    ("kokoro", "Alternate PyTorch Kokoro TTS backend"),
    ("faster_whisper", "Optional word-level caption alignment"),
]


def find_kokoro_onnx_files():
    candidates = []
    env_m = os.environ.get("KOKORO_ONNX_MODEL")
    env_v = os.environ.get("KOKORO_ONNX_VOICES")
    if env_m and env_v:
        candidates.append((pathlib.Path(env_m), pathlib.Path(env_v)))
    home = pathlib.Path.home()
    for base in [
        home / ".cache" / "kokoro-onnx",
        home / ".local" / "share" / "kokoro-onnx",
        home / "kokoro",
        home / ".cache" / "kokoro",
    ]:
        if not base.exists():
            continue
        models = sorted(base.glob("kokoro*.onnx"))
        voices = sorted(base.glob("voices*.bin"))
        if models and voices:
            candidates.append((models[0], voices[0]))
    for m, v in candidates:
        if m.exists() and v.exists():
            return str(m), str(v)
    return None, None


def main():
    report = {
        "skill_root": str(SKILL_ROOT),
        "python": sys.version.split()[0],
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "modules": {},
        "optional": {},
        "assets": {},
        "kokoro": {},
        "ok": True,
    }

    for mod, hint in REQUIRED_MODULES:
        found = importlib.util.find_spec(mod) is not None
        report["modules"][mod] = found
        if not found:
            report["ok"] = False

    for mod, note in OPTIONAL_MODULES:
        report["optional"][mod] = importlib.util.find_spec(mod) is not None

    if not report["ffmpeg"] or not report["ffprobe"]:
        report["ok"] = False

    maps_dir = SKILL_ROOT / "assets" / "maps"
    fonts_dir = SKILL_ROOT / "assets" / "fonts"
    sfx_dir = SKILL_ROOT / "assets" / "sfx"
    report["assets"] = {
        "geojson": (maps_dir / "ne_50m_countries.geojson").exists(),
        "relief_map": (maps_dir / "ne_relief_world.jpg").exists(),
        "fonts": sorted(p.name for p in fonts_dir.glob("*.ttf")),
        "sfx_count": len(list(sfx_dir.glob("*.wav"))),
    }
    if not report["assets"]["geojson"] or not report["assets"]["relief_map"]:
        report["ok"] = False

    model_p, voices_p = find_kokoro_onnx_files()
    backend = "none"
    voice_count = 0
    if report["optional"]["kokoro_onnx"] and model_p and voices_p:
        backend = "kokoro_onnx"
        try:
            import numpy as np
            data = np.load(voices_p)
            voice_count = len(data.files)
        except Exception:
            voice_count = 0
    elif report["optional"]["kokoro"]:
        backend = "kokoro_pytorch"
    report["kokoro"] = {
        "backend": backend,
        "onnx_model": model_p,
        "onnx_voices": voices_p,
        "voice_count": voice_count,
        "http_env": os.environ.get("KOKORO_ENDPOINT", "http://127.0.0.1:8880/v1/audio/speech"),
    }

    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print(f"whatif-borders doctor ({report['skill_root']})")
        print(f"  Python:   {report['python']}")
        print(f"  FFmpeg:   {'OK' if report['ffmpeg'] else 'MISSING'}")
        print(f"  ffprobe:  {'OK' if report['ffprobe'] else 'MISSING'}")
        missing = [m for m, ok in report["modules"].items() if not ok]
        print(f"  Required libs: {'ALL OK' if not missing else 'MISSING: ' + ', '.join(missing)}")
        opt_ok = [m for m, ok in report["optional"].items() if ok]
        print(f"  Optional libs: {', '.join(opt_ok) if opt_ok else 'none'}")
        print(f"  GeoJSON:  {'OK' if report['assets']['geojson'] else 'MISSING'}")
        print(f"  Relief:   {'OK' if report['assets']['relief_map'] else 'MISSING'}")
        print(f"  Fonts:    {', '.join(report['assets']['fonts']) or 'MISSING'}")
        print(f"  SFX WAVs: {report['assets']['sfx_count']}")
        print(f"  Kokoro:   {backend} ({voice_count} voices)" + (f" [{model_p}]" if model_p else ""))
        print(f"  Status:   {'READY' if report['ok'] else 'INCOMPLETE'}")

    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
