---
name: whatif-borders
description: Create vertical 9:16 absurd "What If" geopolitical border-comedy short videos (1080x1920 @ 30fps) inspired by @whatifborders — shaded relief map, clipped national flags, annexation/burning/sliding country physics, flag-ring emoji avatars, procedural cartoon smoke/explosion FX, word-highlighted yellow captions, procedural SFX, and local Kokoro ONNX voiceover. Use this skill whenever the user wants to make a "What If" map video, funny geography short, border-comedy reel/TikTok/Short, country-meme animation, countryball-style explainer, or asks to research, script, voice, or render an absurd geopolitical short video.
---

# What If Borders (`whatif-borders`)

Produce complete, punchy, upload-ready vertical `1080×1920 @ 30fps` absurd border-comedy shorts (`30–45s`, `-14 LUFS`, zero clutter/watermarks) using pure Python, bundled Public Domain Natural Earth relief & borders, procedural cartoon FX/SFX, and local **Kokoro ONNX** narration. Fully portable across **Claude Code, Codex, OpenCode, Gemini CLI, Antigravity**, or any coding agent with Python + FFmpeg.

All relative paths below resolve from this skill's directory (`<skill-dir>`). Keep project outputs inside the user's project folder (e.g., `./<episode-slug>/`).

## Workflow: 3 Lightweight Creative Approval Gates

Unless the user explicitly asks for fully autonomous execution ("skip gates" / "make it straight to final"), pause cleanly at each creative gate below:

### Gate 1 — Topic Approval
- Do one focused web search (if accessible) for quirky historical/geographical facts or trending border trivia; never invent statistics or promise virality. If web search is unavailable, pitch original clever geopolitical premises transparently.
- Present **3–5 ranked "What If...?" premises**, each with: exact hook line, core running callback gag, 4–6 featured countries, and why the map physics will look funny.
- **Stop for the user's pick.** (Skip if the user already supplied the topic.)

### Gate 2 — Script Approval
- Read `references/script-formula.md` before drafting.
- Write **18–24 micro-beats (`85–115 words`, `3–6 words/beat`, `30–45s`)** following the 5-act escalating structure with **one absurd running callback** and a deadpan twist ending (`"...for some reason"` / bookend reversal).
- Keep humor **clever, meme-savvy, and brand-safe/monetizable** (no slurs, hate speech, real-world tragedy/extremist imagery, or graphic violence).
- Present the spoken script clearly in chat (keeping visual/SFX stage notes separate from publishable words — never put production notes inside captions or narration).
- **Stop for approval** before synthesizing audio or rendering.

### Gate 3 — Preview Approval
- Read `references/style-bible.md` and `references/timeline-schema.md`.
- Run `python <skill-dir>/scripts/doctor.py` once if environment readiness hasn't been checked yet.
- Author `<project>/episode.json` using real Natural Earth `ISO_A3` codes, expressive country states (`flag`, `flag_swap`, `annex_sweep`, `burn`, `scorched`, `transform`), flag-ring avatars, white-outlined vector props, cartoon `fx`, atmospheric `lighting` shifts (`day`/`night`), and timed `sfx` cues.
- **Zero copyrighted web scraping:** use bundled vector avatars/props/FX by default. Only reference external images if the user drops them into `<project>/memes/`.
- Build voiceover + SFX mix + fast draft preview (`540×960 @ 30fps`) in one command:
  ```bash
  python <skill-dir>/scripts/make_video.py <project>/episode.json --preview
  ```
- Visually inspect `<project>/preview_qa_sheet.png` (and key full frames if anything looks off): check text wrapping, caption highlight clarity, avatar/country overlaps, map framing, and lighting continuity. Fix layout/timing defects in `episode.json` and re-run `--preview` (cached voice reuses instantly!) before showing the user.
- Share `<project>/preview.mp4` duration/resolution and ask for approval.

### Final Render
- Only after preview approval, render the exact approved `episode.json` at full `1080×1920 @ 30fps`:
  ```bash
  python <skill-dir>/scripts/make_video.py <project>/episode.json --final
  ```
- Inspect `<project>/final_qa_sheet.png` and confirm `final_qa.json` reports `"ok": true`, clean decode, `-14 LUFS` loudness, and synced duration.
- Deliver concise summary: `final.mp4` path, resolution/fps/duration, measured loudness, and any unverified notes (e.g., if real-time playback wasn't watched in a player UI).

## Creative & Technical Guardrails
- **Local Kokoro first:** `scripts/voice.py` auto-detects `kokoro_onnx` (`~/.cache/kokoro-onnx/` or `KOKORO_ONNX_MODEL`/`KOKORO_ONNX_VOICES`), falls back to `kokoro` PyTorch or loopback HTTP (`127.0.0.1:8880`). Default voice: **`am_adam`** (crisp American male, speed `1.12`) with **dynamic comedic pitch modulation** (`rubberband`, `pitch_arc: "auto"`): setups jump `"high"` (`+3.2 st`), middle beats drop `"normal"`/`"down"` (`0` to `-2.0 st`), and punchlines/reveals plunge `"deep"` (`-4.2 st`) or `"ultra_deep"` (`-6.0 st`) — matching the measured `12.6–14.6 st` range in both `@whatifborders` reference videos! Run `python <skill-dir>/scripts/voice.py list-voices` or `sample` when choosing voices. Never fall back to paid/cloud TTS without consent.
- **Exact map aesthetics:** Web Mercator (`EPSG:3857`) projection over bundled Natural Earth shaded relief + crisp borders + solid national flags clipped to active polygons only. Inactive countries stay calm shaded green/sand relief.
- **Clean frame:** Top premise banner (`0–2.4s`, ALL CAPS white with heavy black outline) + bottom 1–3 word captions with active word highlighted yellow (`#FEE336`). Zero logos, watermarks, or subscribe CTAs unless requested.
- **Comedic pacing:** Maintain `0.35–0.55s` pauses between beats (`0.60–0.85s` after big reveals) with isolated procedural SFX — never drown the deadpan silence pockets under a loud music bed.
- **No silent fabrication:** If a country code fails lookup, check `python <skill-dir>/scripts/fetch_assets.py lookup "<name>"`. If flags cannot download offline, explain which PNG to cache in `assets/flags/`.

## Script Cheat-Sheet
- Environment audit: `python <skill-dir>/scripts/doctor.py`
- List / sample voices: `python <skill-dir>/scripts/voice.py list-voices` | `sample --voices am_onyx,am_adam,bm_george`
- Validate episode: `python <skill-dir>/scripts/validate_episode.py <project>/episode.json`
- Fetch flags only: `python <skill-dir>/scripts/fetch_assets.py episode <project>/episode.json`
- Synthesize voice only (optional Whisper alignment): `python <skill-dir>/scripts/voice.py synth <project>/episode.json <project>/narration.wav --align-words`
- Rebuild SFX pack: `python <skill-dir>/scripts/sfx_pack.py --force`
- Preview / Final build: `python <skill-dir>/scripts/make_video.py <project>/episode.json --preview` | `--final`
- Standalone export QA: `python <skill-dir>/scripts/check_export.py <video.mp4> --qa-sheet <sheet.png>`

## Reference Map (Load Only When Needed)
- `references/script-formula.md` — Writing structure, rhythm metrics, callbacks, brand-safe humor rules.
- `references/style-bible.md` — Exact palette, typography, safe zones, lighting states, stickers, SFX mix targets.
- `references/timeline-schema.md` — Complete `episode.json` field reference and state/animation options.
- `references/portability-setup.md` — Installing in Claude Code / Codex / OpenCode / Gemini CLI / Antigravity, Kokoro setup, custom `memes/` folder, troubleshooting.
