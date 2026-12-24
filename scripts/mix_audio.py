#!/usr/bin/env python3
"""Mix narration WAV + beat-timed procedural SFX and master to -14 LUFS / -1.0 dBTP."""
import argparse
import json
import pathlib
import subprocess
import tempfile
import wave
import numpy as np
import soundfile as sf

SR = 48000
SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent
SFX_DIR = SKILL_ROOT / "assets" / "sfx"


def _load_mono_48k(path: pathlib.Path) -> np.ndarray:
    data, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if sr != SR:
        # Linear resample (fast, accurate enough for SFX; narration uses ffmpeg high-quality resample)
        n_out = int(round(len(data) * SR / sr))
        x_old = np.linspace(0, 1, len(data), endpoint=False)
        x_new = np.linspace(0, 1, n_out, endpoint=False)
        data = np.interp(x_new, x_old, data).astype(np.float32)
    return data


def mix_audio(episode_path: pathlib.Path, narration_wav: pathlib.Path, timing_json: pathlib.Path,
              out_wav: pathlib.Path, sfx_dir: pathlib.Path = SFX_DIR, target_lufs: float = -14.0):
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    timing = json.loads(timing_json.read_text(encoding="utf-8"))
    beat_times = {b["id"]: b for b in timing["beats"]}
    total_dur = float(timing["duration"])
    total_samples = int(round(total_dur * SR))

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = pathlib.Path(tmpdir)
        narr_48 = tmp / "narr_48k.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(narration_wav), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_f32le", str(narr_48)],
            check=True,
        )
        mix = _load_mono_48k(narr_48)
        if len(mix) < total_samples:
            mix = np.pad(mix, (0, total_samples - len(mix)))
        else:
            mix = mix[:total_samples]

        sfx_cache = {}
        placed = 0
        for b in ep.get("beats", []):
            bt = beat_times.get(b["id"])
            if not bt:
                continue
            for ev in b.get("sfx", []):
                name = ev["sound"]
                wav_p = sfx_dir / f"{name}.wav"
                if not wav_p.exists():
                    continue
                if name not in sfx_cache:
                    sfx_cache[name] = _load_mono_48k(wav_p)
                clip = sfx_cache[name]
                gain = 10.0 ** (float(ev.get("gain_db", -4.5)) / 20.0)
                t_sec = max(0.0, float(bt["start"]) + float(ev.get("at", 0.0)))
                i0 = int(round(t_sec * SR))
                if i0 >= total_samples:
                    continue
                n = min(len(clip), total_samples - i0)
                mix[i0:i0 + n] += clip[:n] * gain
                placed += 1

        # Soft limiter before loudnorm to keep peaks smooth
        mix = np.tanh(mix * 1.05) * 0.94
        raw_mix = tmp / "raw_mix.wav"
        sf.write(str(raw_mix), np.column_stack([mix, mix]), SR, subtype="PCM_24")

        # Two-pass loudnorm targeting -14.0 LUFS / -1.0 dBTP (punchy social shorts)
        p1 = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-i", str(raw_mix),
                "-af", f"loudnorm=I={target_lufs}:TP=-1.0:LRA=7:print_format=json",
                "-f", "null", "-",
            ],
            capture_output=True, text=True, check=True,
        )
        txt = p1.stderr
        j0 = txt.rfind("{")
        j1 = txt.rfind("}")
        stats = json.loads(txt[j0:j1 + 1])
        af = (
            f"loudnorm=I={target_lufs}:TP=-1.0:LRA=7:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(raw_mix), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
            check=True,
        )
    print(f"Mastered audio {out_wav}: {total_dur:.2f}s | {placed} SFX placed | target {target_lufs} LUFS")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("episode_json")
    ap.add_argument("narration_wav")
    ap.add_argument("timing_json")
    ap.add_argument("output_wav")
    ap.add_argument("--lufs", type=float, default=-14.0)
    args = ap.parse_args()
    mix_audio(
        pathlib.Path(args.episode_json),
        pathlib.Path(args.narration_wav),
        pathlib.Path(args.timing_json),
        pathlib.Path(args.output_wav),
        target_lufs=args.lufs,
    )


if __name__ == "__main__":
    main()
