#!/usr/bin/env python3
"""End-to-end orchestrator: validate -> flags -> Kokoro TTS -> SFX mix -> render -> QA check."""
import argparse
import pathlib
import sys

from validate_episode import validate
from fetch_assets import ensure_flags_for_codes, collect_episode_countries
from voice import synth_beats
from mix_audio import mix_audio
from render_map import render_video
from check_export import check_video
import json


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("episode_json")
    ap.add_argument("--out-dir", default=None, help="Output folder (defaults to episode.json parent)")
    ap.add_argument("--preview", action="store_true", help="Render fast 540x960 draft preview")
    ap.add_argument("--final", action="store_true", help="Render full 1080x1920 final master")
    ap.add_argument("--voice", default=None)
    ap.add_argument("--speed", type=float, default=None)
    ap.add_argument("--align-words", action="store_true")
    ap.add_argument("--force-voice", action="store_true")
    ap.add_argument("--lufs", type=float, default=-14.0)
    args = ap.parse_args()

    ep_path = pathlib.Path(args.episode_json).resolve()
    out_dir = pathlib.Path(args.out_dir).resolve() if args.out_dir else ep_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1/6 Validating episode.json...")
    errors, warnings = validate(ep_path)
    for w in warnings:
        print(f"  WARN: {w}")
    if errors:
        for e in errors:
            print(f"  ERROR: {e}")
        sys.exit(1)

    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    print("2/6 Ensuring national flags...")
    ensure_flags_for_codes(collect_episode_countries(ep))

    print("3/6 Synthesizing Kokoro narration...")
    narr_wav = out_dir / "narration.wav"
    _, timing_json = synth_beats(
        ep_path, narr_wav, voice_override=args.voice, speed_override=args.speed,
        align_words=args.align_words, force=args.force_voice,
    )

    print("4/6 Mixing voice + procedural SFX (-14 LUFS)...")
    master_wav = out_dir / "master_audio.wav"
    mix_audio(ep_path, narr_wav, timing_json, master_wav, target_lufs=args.lufs)

    is_preview = args.preview or not args.final
    mode_tag = "preview" if is_preview else "final"
    out_mp4 = out_dir / f"{mode_tag}.mp4"
    qa_sheet = out_dir / f"{mode_tag}_qa_sheet.png"

    print(f"5/6 Rendering {mode_tag}.mp4...")
    render_video(ep_path, timing_json, master_wav, out_mp4, preview=is_preview)

    print("6/6 Verifying export & building QA contact sheet...")
    timing = json.loads(timing_json.read_text(encoding="utf-8"))
    out_cfg = ep.get("output", {})
    exp_w = 540 if is_preview else int(out_cfg.get("width", 1080))
    exp_h = 960 if is_preview else int(out_cfg.get("height", 1920))
    exp_fps = int(out_cfg.get("fps", 30))
    report = check_video(out_mp4, expected_dur=timing["duration"], expected_w=exp_w,
                         expected_h=exp_h, expected_fps=exp_fps, qa_sheet=qa_sheet)
    (out_dir / f"{mode_tag}_qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
