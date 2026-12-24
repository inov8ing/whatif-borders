#!/usr/bin/env python3
"""Deterministic procedural SFX synthesizer for whatif-borders (CC0, 48kHz mono WAV)."""
import argparse
import pathlib
import wave
import numpy as np
from scipy import signal

SR = 48000
DEFAULT_OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "sfx"


def _save(path: pathlib.Path, audio: np.ndarray, peak: float = 0.88):
    audio = np.asarray(audio, dtype=np.float32)
    m = float(np.max(np.abs(audio)))
    if m > 1e-6:
        audio = audio * (peak / m)
    # tiny fade in/out to avoid clicks
    fade = min(int(SR * 0.004), len(audio) // 4)
    if fade > 0:
        audio[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = np.clip(audio * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _t(dur: float) -> np.ndarray:
    return np.linspace(0, dur, int(SR * dur), endpoint=False, dtype=np.float32)


def _sweep(f0, f1, dur, exp=False):
    t = _t(dur)
    if exp and f0 > 0 and f1 > 0:
        k = (f1 / f0) ** (1.0 / max(dur, 1e-5))
        phase = 2 * np.pi * f0 * (k ** t - 1.0) / np.log(k)
    else:
        phase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) * t * t / max(dur, 1e-5))
    return np.sin(phase)


def _bp(noise, low, high, order=4):
    sos = signal.butter(order, [low / (SR / 2), min(high / (SR / 2), 0.98)], btype="bandpass", output="sos")
    return signal.sosfilt(sos, noise).astype(np.float32)


def _lp(noise, cutoff, order=4):
    sos = signal.butter(order, min(cutoff / (SR / 2), 0.98), btype="lowpass", output="sos")
    return signal.sosfilt(sos, noise).astype(np.float32)


def _hp(noise, cutoff, order=4):
    sos = signal.butter(order, max(cutoff / (SR / 2), 0.001), btype="highpass", output="sos")
    return signal.sosfilt(sos, noise).astype(np.float32)


def build_all(out_dir: pathlib.Path, force: bool = False):
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1337)
    sounds = {}

    # pop: snappy comic bubble pop
    t = _t(0.11)
    sw = _sweep(240, 980, 0.09, True)
    pop = sw * np.exp(-t[:len(sw)] * 34.0)
    sounds["pop"] = np.tanh(pop * 1.4)

    # whoosh: fast swipe / continent cut
    t = _t(0.32)
    n = rng.standard_normal(len(t)).astype(np.float32)
    env = np.sin(np.pi * t / 0.32) ** 1.6
    sounds["whoosh"] = (_bp(n, 350, 2600) * env + _bp(n, 1400, 4800) * (env ** 2) * 0.6)

    # boom: punchy short explosion
    t = _t(0.75)
    sub = _sweep(130, 32, 0.75, True) * np.exp(-t * 4.8)
    n = rng.standard_normal(len(t)).astype(np.float32)
    crumble = _lp(n, 900) * np.exp(-t * 5.2) * 0.9
    crack = _bp(n, 1200, 5200) * np.exp(-t * 28.0) * 0.65
    sounds["boom"] = np.tanh((sub * 1.15 + crumble + crack) * 1.5)

    # mega_boom: dramatic Finland-explodes blast
    t = _t(1.25)
    sub = _sweep(155, 24, 1.25, True) * np.exp(-t * 3.0)
    n = rng.standard_normal(len(t)).astype(np.float32)
    rumble = _lp(n, 680) * np.exp(-t * 2.9) * 1.15
    blast = _bp(n, 900, 6200) * np.exp(-t * 14.0) * 0.8
    sounds["mega_boom"] = np.tanh((sub * 1.25 + rumble + blast) * 1.8)

    # thud: heavy country landing on neighbor
    t = _t(0.28)
    sub = _sweep(150, 42, 0.28, True) * np.exp(-t * 14.0)
    n = _lp(rng.standard_normal(len(t)).astype(np.float32), 420) * np.exp(-t * 20.0) * 0.45
    sounds["thud"] = np.tanh((sub + n) * 1.4)

    # bonk: cartoonish hollow knock
    t = _t(0.20)
    w = _sweep(520, 175, 0.20, True) * np.exp(-t * 19.0)
    w2 = _sweep(980, 340, 0.20, True) * np.exp(-t * 28.0) * 0.4
    sounds["bonk"] = np.tanh((w + w2) * 1.35)

    # slide: smooth comic slide whistle up-down
    t = _t(0.45)
    f = 420 + 680 * np.sin(np.pi * t / 0.45) ** 0.9
    phase = 2 * np.pi * np.cumsum(f) / SR
    sounds["slide"] = np.sin(phase) * np.sin(np.pi * t / 0.45) ** 0.35

    # siren: brief police/emergency wail
    t = _t(0.85)
    f = 690 + 260 * np.sin(2 * np.pi * 2.6 * t)
    phase = 2 * np.pi * np.cumsum(f) / SR
    raw = signal.sawtooth(phase)
    env = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (0.85 - t) / 0.08)
    sounds["siren"] = _bp(raw, 450, 2600) * env

    # ding: clean bright bell
    t = _t(0.65)
    sounds["ding"] = (
        np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t * 5.2)
        + 0.45 * np.sin(2 * np.pi * 2637.0 * t) * np.exp(-t * 8.0)
        + 0.2 * np.sin(2 * np.pi * 3955.5 * t) * np.exp(-t * 12.0)
    )

    # buzzer: deadpan wrong-answer buzz
    t = _t(0.36)
    s = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.6 + np.sign(np.sin(2 * np.pi * 148 * t)) * 0.4
    sounds["buzzer"] = _lp(s.astype(np.float32), 1400) * np.minimum(1.0, (0.36 - t) / 0.04)

    # fire_crackle: sizzling flame burst
    t = _t(0.90)
    n = rng.standard_normal(len(t)).astype(np.float32)
    roar = _bp(n, 180, 950) * np.sin(np.pi * np.minimum(t / 0.90, 1.0)) ** 0.5 * 0.75
    pops = (rng.random(len(t)) > 0.996).astype(np.float32) * rng.uniform(0.4, 1.2, len(t)).astype(np.float32)
    pops = _hp(np.convolve(pops, np.exp(-np.arange(180) / 28.0), mode="same").astype(np.float32), 1600)
    sounds["fire_crackle"] = roar + pops * 1.1

    # cash: double register chime
    t = _t(0.55)
    s = np.zeros_like(t)
    m1 = t >= 0.0
    m2 = t >= 0.075
    s[m1] += np.sin(2 * np.pi * 1568 * t[m1]) * np.exp(-t[m1] * 8.0)
    s[m2] += np.sin(2 * np.pi * 2093 * (t[m2] - 0.075)) * np.exp(-(t[m2] - 0.075) * 6.0)
    n_short = _hp(rng.standard_normal(len(t)).astype(np.float32), 3500) * np.exp(-t * 45.0) * 0.4
    sounds["cash"] = s + n_short

    # stomp: cartoon kick/stomp
    t = _t(0.22)
    sounds["stomp"] = np.tanh((_sweep(210, 48, 0.22, True) * np.exp(-t * 15.0) + _bp(rng.standard_normal(len(t)).astype(np.float32), 300, 1800) * np.exp(-t * 32.0) * 0.5) * 1.5)

    # scratch: vinyl record scratch
    t = _t(0.32)
    f = 950 * np.exp(-t * 5.0) * (1 + 0.55 * np.sin(2 * np.pi * 18 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    sounds["scratch"] = _bp(np.sin(phase) + 0.4 * signal.sawtooth(phase), 350, 3200) * np.exp(-t * 5.5)

    # sparkle: magical twinkle chord
    t = _t(0.55)
    s = np.zeros_like(t)
    for i, freq in enumerate([1046.5, 1318.5, 1568.0, 2093.0]):
        dt = i * 0.055
        m = t >= dt
        s[m] += np.sin(2 * np.pi * freq * (t[m] - dt)) * np.exp(-(t[m] - dt) * 7.5)
    sounds["sparkle"] = s

    # alarm: urgent double beep
    t = _t(0.52)
    gate = (((t >= 0.0) & (t < 0.14)) | ((t >= 0.22) & (t < 0.36))).astype(np.float32)
    sounds["alarm"] = _lp(np.sign(np.sin(2 * np.pi * 980 * t)).astype(np.float32), 2600) * gate

    # cricket: awkward silence chirp
    t = _t(0.85)
    s = np.zeros_like(t)
    for start in [0.05, 0.45]:
        for k in range(3):
            a = start + k * 0.06
            m = (t >= a) & (t < a + 0.04)
            lt = t[m] - a
            s[m] += np.sin(2 * np.pi * 4350 * lt) * np.sin(np.pi * lt / 0.04)
    sounds["cricket"] = s * 0.85

    # victory: tiny upbeat 3-note fanfare
    t = _t(0.75)
    s = np.zeros_like(t)
    for dt, freq, d in [(0.0, 523.25, 0.14), (0.14, 659.25, 0.14), (0.28, 783.99, 0.42)]:
        m = (t >= dt) & (t < dt + d)
        lt = t[m] - dt
        s[m] += (np.sin(2 * np.pi * freq * lt) + 0.35 * np.sin(4 * np.pi * freq * lt)) * np.exp(-lt * (3.5 if d > 0.2 else 6.0))
    sounds["victory"] = _lp(s, 3600)

    # riser: short comedic tension build
    t = _t(0.70)
    n = rng.standard_normal(len(t)).astype(np.float32)
    env = (t / 0.70) ** 2.2
    sounds["riser"] = (_sweep(180, 1180, 0.70, True) * 0.55 + _bp(n, 600, 3800) * 0.55) * env

    # splat: squishy cartoon impact
    t = _t(0.26)
    n = rng.standard_normal(len(t)).astype(np.float32)
    f = 420 * np.exp(-t * 14.0) + 120 * np.sin(2 * np.pi * 24 * t)
    phase = 2 * np.pi * np.cumsum(np.maximum(f, 50)) / SR
    sounds["splat"] = np.tanh((np.sin(phase) * 0.8 + _bp(n, 280, 1900) * 0.85) * np.exp(-t * 11.0) * 1.4)

    created = []
    for name, arr in sorted(sounds.items()):
        p = out_dir / f"{name}.wav"
        if force or not p.exists():
            _save(p, np.asarray(arr, dtype=np.float32))
            created.append(name)
    print(f"SFX pack ready at {out_dir} ({len(sounds)} sounds; wrote {len(created)})")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    build_all(pathlib.Path(args.out_dir), force=args.force)


if __name__ == "__main__":
    main()
