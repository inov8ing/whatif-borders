#!/usr/bin/env python3
"""Verify rendered MP4 technical health, decode integrity, loudness, sync, and QA sheet."""
import argparse
import json
import pathlib
import subprocess
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw


def check_video(video_path: pathlib.Path, expected_dur: float = None,
                expected_w: int = None, expected_h: int = None, expected_fps: int = None,
                qa_sheet: pathlib.Path = None) -> dict:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(video_path)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout)
    v_stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a_stream = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    errors = []

    if not v_stream:
        errors.append("No video stream found")
    if not a_stream:
        errors.append("No audio stream found")

    dur = float(info["format"]["duration"])
    v_dur = float(v_stream.get("duration", dur)) if v_stream else 0.0
    a_dur = float(a_stream.get("duration", dur)) if a_stream else 0.0
    w = int(v_stream["width"]) if v_stream else 0
    h = int(v_stream["height"]) if v_stream else 0
    fps_str = v_stream.get("avg_frame_rate", "0/1") if v_stream else "0/1"
    num, den = fps_str.split("/")
    fps = float(num) / max(1.0, float(den))

    if expected_w and w != expected_w:
        errors.append(f"Width mismatch: got {w}, expected {expected_w}")
    if expected_h and h != expected_h:
        errors.append(f"Height mismatch: got {h}, expected {expected_h}")
    if expected_fps and abs(fps - expected_fps) > 0.2:
        errors.append(f"FPS mismatch: got {fps:.2f}, expected {expected_fps}")
    if expected_dur and abs(dur - expected_dur) > 0.35:
        errors.append(f"Duration mismatch: got {dur:.2f}s, expected {expected_dur:.2f}s")
    if v_stream and a_stream and abs(v_dur - a_dur) > 0.25:
        errors.append(f"A/V sync drift: video={v_dur:.2f}s audio={a_dur:.2f}s")

    # Full decode check
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video_path), "-f", "null", "-"], capture_output=True, text=True)
    if dec.returncode != 0 or dec.stderr.strip():
        errors.append(f"Decode errors: {dec.stderr.strip()[:240]}")

    # Loudness check
    ln = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video_path), "-af", "loudnorm=I=-14:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    loud = {}
    if "{" in ln.stderr:
        j0, j1 = ln.stderr.rfind("{"), ln.stderr.rfind("}")
        try:
            loud = json.loads(ln.stderr[j0:j1 + 1])
        except Exception:
            pass

    if qa_sheet:
        make_qa_sheet(video_path, qa_sheet, dur)

    result = {
        "file": str(video_path),
        "bytes": video_path.stat().st_size,
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "duration": round(dur, 3),
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "pix_fmt": v_stream.get("pix_fmt") if v_stream else None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "sample_rate": a_stream.get("sample_rate") if a_stream else None,
        "input_i_lufs": loud.get("input_i"),
        "input_tp_db": loud.get("input_tp"),
        "errors": errors,
        "ok": len(errors) == 0,
    }
    return result


def make_qa_sheet(video_path: pathlib.Path, out_path: pathlib.Path, dur: float, count: int = 20):
    cap = cv2.VideoCapture(str(video_path))
    times = np.linspace(0.15, max(0.2, dur - 0.15), count)
    cols, rows = 5, int(np.ceil(count / 5))
    tw, th = 270, 480
    canvas = Image.new("RGB", (cols * tw, rows * (th + 24)), (18, 18, 22))
    draw = ImageDraw.Draw(canvas)
    for i, t in enumerate(times):
        cap.set(cv2.CAP_PROP_POS_MSEC, float(t) * 1000.0)
        ok, frame = cap.read()
        if not ok:
            continue
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        x, y = c * tw, r * (th + 24)
        canvas.paste(im, (x, y + 24))
        draw.text((x + 6, y + 5), f"t={t:05.2f}s", fill=(240, 240, 245))
    cap.release()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out_path))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--width", type=int, default=None)
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--qa-sheet", default=None)
    args = ap.parse_args()
    res = check_video(
        pathlib.Path(args.video),
        expected_dur=args.duration,
        expected_w=args.width,
        expected_h=args.height,
        expected_fps=args.fps,
        qa_sheet=pathlib.Path(args.qa_sheet) if args.qa_sheet else None,
    )
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
