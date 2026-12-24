#!/usr/bin/env python3
"""Local Kokoro ONNX voice synthesizer with beat-exact timing and word-level caption spans."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import wave
import numpy as np

SR = 24000


def find_kokoro_onnx():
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


def trim_silence(samples: np.ndarray, sr: int = SR, thresh_db: float = -42.0, pad_ms: float = 28.0) -> np.ndarray:
    if len(samples) == 0:
        return samples
    thresh = 10.0 ** (thresh_db / 20.0)
    win = max(1, int(sr * 0.008))
    env = np.convolve(np.abs(samples), np.ones(win) / win, mode="same")
    idx = np.where(env > thresh)[0]
    if len(idx) == 0:
        return samples
    pad = int(sr * pad_ms / 1000.0)
    a = max(0, int(idx[0]) - pad)
    b = min(len(samples), int(idx[-1]) + pad)
    trimmed = samples[a:b].copy()
    # Micro fades to keep joins pop-free
    f = min(int(sr * 0.006), len(trimmed) // 4)
    if f > 0:
        trimmed[:f] *= np.linspace(0, 1, f, dtype=np.float32)
        trimmed[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return trimmed


def normalize_to_wav(src: pathlib.Path, dst: pathlib.Path, sr: int = SR):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(dst)],
        check=True,
    )


def estimate_word_timings(text: str, start: float, end: float) -> list[dict]:
    """Weighted word spans by spoken length + punctuation pause weight."""
    tokens = text.split()
    if not tokens:
        return []
    dur = max(0.08, end - start)
    weights = []
    for tok in tokens:
        clean = re.sub(r"[^A-Za-z0-9]", "", tok)
        base = max(1.6, len(clean) ** 0.78)
        if tok.endswith((",", ";", ":")):
            base += 1.2
        elif tok.endswith((".", "!", "?")):
            base += 0.8
        weights.append(base)
    total = sum(weights)
    cursor = start
    out = []
    for tok, w in zip(tokens, weights):
        wd = dur * (w / total)
        out.append({"w": tok, "s": round(cursor, 3), "e": round(cursor + wd, 3)})
        cursor += wd
    out[-1]["e"] = round(end, 3)
    return out


def align_words_whisper(wav_path: pathlib.Path, beats: list[dict]):
    """Refine word timings using local faster-whisper when installed."""
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return False
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(wav_path), word_timestamps=True, beam_size=3)
    all_words = []
    for seg in segments:
        for w in (seg.words or []):
            all_words.append({"w": w.word.strip(), "s": float(w.start), "e": float(w.end)})
    if not all_words:
        return False
    # Map whisper words inside each beat's known [speech_start, speech_end] window
    for b in beats:
        s0, s1 = b["start"] - 0.08, b["speech_end"] + 0.08
        hits = [w for w in all_words if s0 <= (w["s"] + w["e"]) * 0.5 <= s1]
        expected_tokens = b["text"].split()
        if len(hits) == len(expected_tokens) and len(hits) > 0:
            b["words"] = [
                {"w": tok, "s": round(max(b["start"], hw["s"]), 3), "e": round(min(b["speech_end"], hw["e"]), 3)}
                for tok, hw in zip(expected_tokens, hits)
            ]
    return True


def write_wav(path: pathlib.Path, samples: np.ndarray, sr: int = SR):
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def detect_backend(requested: str):
    model_p, voices_p = find_kokoro_onnx()
    if requested == "auto":
        if model_p and voices_p:
            try:
                import kokoro_onnx  # noqa: F401
                return "onnx", model_p, voices_p
            except Exception:
                pass
        try:
            import kokoro  # noqa: F401
            return "python", None, None
        except Exception:
            pass
        return "http", None, None
    return requested, model_p, voices_p


PITCH_PRESETS_ST = {
    "high": 3.2,
    "up": 1.8,
    "normal": 0.0,
    "mid": 0.0,
    "down": -2.0,
    "deep": -4.2,
    "ultra_deep": -6.0,
}

_HAS_RUBBERBAND = None


def has_rubberband() -> bool:
    global _HAS_RUBBERBAND
    if _HAS_RUBBERBAND is None:
        try:
            res = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=False)
            _HAS_RUBBERBAND = "rubberband" in (res.stdout + res.stderr)
        except Exception:
            _HAS_RUBBERBAND = False
    return _HAS_RUBBERBAND


def apply_pitch_shift(samples: np.ndarray, semitones: float, tmp_dir: pathlib.Path, idx: int,
                      sr: int = SR, formant_shift_below_st: float = -3.8) -> np.ndarray:
    """Shift pitch smoothly in semitones using FFmpeg rubberband (with asetrate+atempo fallback)."""
    st = float(max(-8.0, min(5.5, semitones)))
    if abs(st) < 0.08:
        return samples
    ratio = 2.0 ** (st / 12.0)
    in_wav = tmp_dir / f"p_in_{idx}.wav"
    out_wav = tmp_dir / f"p_out_{idx}.wav"
    write_wav(in_wav, samples, sr)
    if has_rubberband():
        # Preserve formants for high/normal/down so Adam stays natural; allow slight chest shift on deep drops!
        formant = "shifted" if st <= formant_shift_below_st else "preserved"
        af = f"rubberband=pitch={ratio:.5f}:formant={formant}:pitchq=quality"
    else:
        # Fallback if FFmpeg lacks librubberband: asetrate + compensating atempo chain
        tempo = 1.0 / ratio
        tempos = []
        while tempo < 0.5:
            tempos.append("atempo=0.5")
            tempo *= 2.0
        while tempo > 2.0:
            tempos.append("atempo=2.0")
            tempo *= 0.5
        tempos.append(f"atempo={tempo:.5f}")
        af = f"asetrate={int(round(sr * ratio))},aresample={sr}," + ",".join(tempos)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(in_wav), "-af", af, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    with wave.open(str(out_wav), "rb") as wf:
        out = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    return out if len(out) > int(sr * 0.05) else samples


def resolve_beat_pitch_st(beats: list[dict], idx: int, pitch_arc: str = "auto") -> float:
    """Resolve explicit pitch preset/semitones or generate the @whatifborders HIGH -> mid -> DEEP comedic staircase."""
    b = beats[idx]
    if b.get("pitch_st") is not None:
        return float(b["pitch_st"])
    if b.get("pitch"):
        key = str(b["pitch"]).strip().lower()
        if key in PITCH_PRESETS_ST:
            return PITCH_PRESETS_ST[key]
        try:
            return float(key)
        except ValueError:
            raise ValueError(f"Unknown pitch preset '{b['pitch']}' on beat '{b['id']}'")
    if pitch_arc != "auto":
        return 0.0
    # Auto comedic arc modeled directly on both @whatifborders reference pitch contours:
    # - Beat 0 (hook question): neutral
    # - Last beat (short punchline button): ultra_deep / deep
    # - Hard cut resets a mini-arc HIGH (+3.2), steps down to mid/down (0.0 / -2.0), lands DEEP (-4.2)
    if idx == 0:
        return 0.0
    if idx == len(beats) - 1:
        return PITCH_PRESETS_ST["ultra_deep"] if len(b["text"].split()) <= 4 else PITCH_PRESETS_ST["deep"]
    # Count steps since last hard cut
    steps_in_arc = 0
    for j in range(idx, 0, -1):
        if beats[j].get("cut"):
            break
        steps_in_arc += 1
    if b.get("cut"):
        return PITCH_PRESETS_ST["high"]
    wc = len(b["text"].split())
    if wc <= 2:
        return PITCH_PRESETS_ST["deep"]
    pattern = [PITCH_PRESETS_ST["high"], PITCH_PRESETS_ST["down"], PITCH_PRESETS_ST["deep"], PITCH_PRESETS_ST["up"], PITCH_PRESETS_ST["deep"]]
    return pattern[steps_in_arc % len(pattern)]


def synth_beats(episode_path: pathlib.Path, out_wav: pathlib.Path, backend: str = "auto",
                voice_override: str = None, speed_override: float = None,
                lang_override: str = None, align_words: bool = False,
                lead_in: float = 0.08, tail_hold: float = 0.55, force: bool = False):
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    v_cfg = ep.get("voice", {})
    defaults = ep.get("defaults", {})
    voice = voice_override or v_cfg.get("name", "am_adam")
    speed = float(speed_override if speed_override is not None else v_cfg.get("speed", 1.12))
    lang = lang_override or v_cfg.get("lang", "en-us")
    pitch_arc = str(v_cfg.get("pitch_arc", "auto")).lower()
    default_pause = float(defaults.get("pause_after", 0.38))

    beats = ep["beats"]
    chosen, model_p, voices_p = detect_backend(backend)
    beat_pitches = [resolve_beat_pitch_st(beats, i, pitch_arc=pitch_arc) for i in range(len(beats))]

    # Cache key so unchanged scripts reuse narration instantly
    sig_payload = {
        "backend": chosen,
        "voice": voice,
        "speed": speed,
        "lang": lang,
        "pitch_arc": pitch_arc,
        "rubberband": has_rubberband(),
        "lead_in": lead_in,
        "tail_hold": tail_hold,
        "beats": [
            {"id": b["id"], "text": b["text"], "pause_after": b.get("pause_after", default_pause), "pitch_st": round(st, 2)}
            for b, st in zip(beats, beat_pitches)
        ],
    }
    cache_key = hashlib.sha256(json.dumps(sig_payload, sort_keys=True).encode("utf-8")).hexdigest()
    timing_path = out_wav.with_suffix(".timing.json")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if not force and out_wav.exists() and timing_path.exists():
        meta = json.loads(timing_path.read_text(encoding="utf-8"))
        if meta.get("cache_key") == cache_key:
            print(f"Reusing cached narration: {out_wav} ({meta['duration']:.2f}s)")
            return out_wav, timing_path

    # Init TTS engine once
    onnx_engine = None
    pt_pipeline = None
    http_opener = None
    http_endpoint = os.environ.get("KOKORO_ENDPOINT", "http://127.0.0.1:8880/v1/audio/speech")

    if chosen == "onnx":
        if not model_p or not voices_p:
            raise RuntimeError("kokoro_onnx model/voices files not found. Set KOKORO_ONNX_MODEL and KOKORO_ONNX_VOICES.")
        from kokoro_onnx import Kokoro
        onnx_engine = Kokoro(model_p, voices_p)
    elif chosen == "python":
        from kokoro import KPipeline
        pt_lang = "b" if lang.lower().startswith("en-gb") or voice.startswith("b") else "a"
        pt_pipeline = KPipeline(lang_code=pt_lang)
    elif chosen == "http":
        url = urllib.parse.urlsplit(http_endpoint)
        if url.scheme not in ("http", "https") or url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Only loopback Kokoro HTTP endpoints are allowed")
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                raise ValueError("Refusing redirect from Kokoro endpoint")
        http_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    else:
        raise ValueError(f"Unsupported Kokoro backend: {chosen}")

    chunks = [np.zeros(int(SR * lead_in), dtype=np.float32)]
    cursor = len(chunks[0])
    timing_beats = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = pathlib.Path(tmpdir)
        for i, b in enumerate(beats):
            text = b["text"].strip()
            pause_after = float(b.get("pause_after", default_pause))
            if i == len(beats) - 1:
                pause_after = max(pause_after, tail_hold)

            if chosen == "onnx":
                samples, sr = onnx_engine.create(text, voice=voice, speed=speed, lang=lang)
                samples = np.asarray(samples, dtype=np.float32)
                if sr != SR:
                    raw_p = tmp / f"b{i}.wav"
                    norm_p = tmp / f"b{i}_n.wav"
                    write_wav(raw_p, samples, sr)
                    normalize_to_wav(raw_p, norm_p, SR)
                    with wave.open(str(norm_p), "rb") as wf:
                        samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
            elif chosen == "python":
                parts = [audio for _, _, audio in pt_pipeline(text, voice=voice, speed=speed) if audio is not None]
                if not parts:
                    raise RuntimeError(f"Kokoro returned empty audio for beat {b['id']}")
                samples = np.concatenate(parts).astype(np.float32)
            else:
                payload = json.dumps({"model": "kokoro", "input": text, "voice": voice, "speed": speed, "response_format": "wav"}).encode()
                req = urllib.request.Request(http_endpoint, data=payload, headers={"Content-Type": "application/json"})
                raw_p = tmp / f"b{i}.wav"
                norm_p = tmp / f"b{i}_n.wav"
                with http_opener.open(req, timeout=180) as resp:
                    raw_p.write_bytes(resp.read())
                normalize_to_wav(raw_p, norm_p, SR)
                with wave.open(str(norm_p), "rb") as wf:
                    samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768.0

            samples = trim_silence(samples, SR)
            if len(samples) < int(SR * 0.08):
                raise RuntimeError(f"Synthesized beat '{b['id']}' is too short (<0.08s)")

            pitch_st = beat_pitches[i]
            if abs(pitch_st) >= 0.08:
                samples = apply_pitch_shift(samples, pitch_st, tmp, i, SR)
                samples = trim_silence(samples, SR)

            beat_start = cursor / SR
            speech_end = (cursor + len(samples)) / SR
            gap = np.zeros(int(SR * pause_after), dtype=np.float32)
            beat_end = (cursor + len(samples) + len(gap)) / SR

            chunks.append(samples)
            chunks.append(gap)
            cursor += len(samples) + len(gap)

            timing_beats.append({
                "id": b["id"],
                "text": text,
                "start": round(beat_start, 3),
                "speech_end": round(speech_end, 3),
                "end": round(beat_end, 3),
                "speech_duration": round(speech_end - beat_start, 3),
                "pause_after": round(pause_after, 3),
                "pitch_st": round(pitch_st, 2),
                "words": estimate_word_timings(text, beat_start, speech_end),
            })

    full = np.concatenate(chunks)
    # Peak-normalize voice track safely to -1.5 dBFS before mixing SFX + loudnorm
    peak = float(np.max(np.abs(full)))
    if peak > 1e-6:
        full = full * (0.84 / peak)
    write_wav(out_wav, full, SR)

    aligned = False
    if align_words:
        aligned = align_words_whisper(out_wav, timing_beats)

    total_dur = len(full) / SR
    word_count = sum(len(b["text"].split()) for b in timing_beats)
    meta = {
        "cache_key": cache_key,
        "backend": chosen,
        "voice": voice,
        "speed": speed,
        "lang": lang,
        "pitch_arc": pitch_arc,
        "pitch_engine": "rubberband" if has_rubberband() else "asetrate_atempo",
        "sample_rate": SR,
        "duration": round(total_dur, 3),
        "word_count": word_count,
        "wpm": round(word_count / (total_dur / 60.0), 1) if total_dur > 0 else 0,
        "word_alignment": "faster_whisper" if aligned else "weighted_estimate",
        "beats": timing_beats,
    }
    timing_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Synthesized {out_wav}: {total_dur:.2f}s | {len(timing_beats)} beats | {word_count} words ({meta['wpm']} WPM) | backend={chosen} voice={voice}")
    return out_wav, timing_path


def list_voices():
    _, voices_p = find_kokoro_onnx()
    if not voices_p:
        sys.exit("Could not locate voices-v1.0.bin. Set KOKORO_ONNX_VOICES.")
    data = np.load(voices_p)
    voices = sorted(data.files)
    print(f"Kokoro ONNX voices ({len(voices)}) at {voices_p}:")
    print("  " + ", ".join(voices))


def sample_voices(voices_csv: str, out_dir: pathlib.Path, text: str, speed: float):
    model_p, voices_p = find_kokoro_onnx()
    if not model_p or not voices_p:
        sys.exit("kokoro_onnx model/voices not found.")
    from kokoro_onnx import Kokoro
    engine = Kokoro(model_p, voices_p)
    out_dir.mkdir(parents=True, exist_ok=True)
    for v in [x.strip() for x in voices_csv.split(",") if x.strip()]:
        lang = "en-gb" if v.startswith("b") else "en-us"
        samples, sr = engine.create(text, voice=v, speed=speed, lang=lang)
        samples = trim_silence(np.asarray(samples, dtype=np.float32), sr)
        dest = out_dir / f"{v}.wav"
        write_wav(dest, samples, sr)
        print(f"  {dest} ({len(samples)/sr:.2f}s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("synth", help="Synthesize episode.json beats with local Kokoro")
    s1.add_argument("episode_json")
    s1.add_argument("output_wav")
    s1.add_argument("--backend", choices=["auto", "onnx", "python", "http"], default="auto")
    s1.add_argument("--voice", default=None)
    s1.add_argument("--speed", type=float, default=None)
    s1.add_argument("--lang", default=None)
    s1.add_argument("--align-words", action="store_true")
    s1.add_argument("--force", action="store_true")

    sub.add_parser("list-voices", help="List available local Kokoro ONNX voices")

    s3 = sub.add_parser("sample", help="Generate short audition clips for candidate voices")
    s3.add_argument("--voices", default="am_adam,am_onyx,bm_george,bm_daniel")
    s3.add_argument("--out-dir", default="voice_samples")
    s3.add_argument("--text", default="What if every country swapped flags with its neighbor? Finland explodes. Nobody knows why.")
    s3.add_argument("--speed", type=float, default=1.12)

    args = ap.parse_args()
    if args.cmd == "list-voices":
        list_voices()
    elif args.cmd == "sample":
        sample_voices(args.voices, pathlib.Path(args.out_dir), args.text, args.speed)
    else:
        synth_beats(
            pathlib.Path(args.episode_json),
            pathlib.Path(args.output_wav),
            backend=args.backend,
            voice_override=args.voice,
            speed_override=args.speed,
            lang_override=args.lang,
            align_words=args.align_words,
            force=args.force,
        )


if __name__ == "__main__":
    main()
