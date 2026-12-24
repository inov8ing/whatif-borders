# whatif-borders — Agent Skill

An open **Agent Skill** for making 30–45 second vertical **“What If” geopolitical border-comedy shorts**: shaded-relief maps, flags clipped to real borders, annexation and explosion physics, flag-ring emoji avatars, word-highlighted captions, procedural sound effects, and local Kokoro voiceover.

Works with **Claude Code, OpenAI Codex, OpenCode, Gemini CLI, and Google Antigravity** (App, CLI and IDE). Inspired by the format of [@whatifborders on TikTok](https://www.tiktok.com/@whatifborders) and [YouTube](https://www.youtube.com/@whatifborders); independent and not affiliated with that channel.

## Proof the format works

![TikTok profile of @whatifborders showing 32.2K followers, 1.3M likes, and recent videos at 2.2M, 1.6M, 591.2K, 359.3K, 296.4K, 266.9K and 81.3K views](docs/inspiration-whatifborders-tiktok.png)

The original [@whatifborders on TikTok](https://www.tiktok.com/@whatifborders) (screenshot, December 2026) has **32.2K followers** and **1.3M likes**, with recent videos at **2.2M**, **1.6M**, **591.2K**, **359.3K**, **296.4K**, **266.9K** and **81.3K** views.

Those videos are the original creator’s work, not output of this skill — they are proof that the deadpan “What If” map-comedy format travels. This repository is the open toolchain for making your own original episodes in that format.

## What it makes

- **1080×1920 @ 30 fps** masters (preview at 540×960), H.264/AAC, **-14 LUFS**, true peak -1 dBTP
- **Real geography:** Natural Earth 1:50m shaded relief in Web Mercator, country flags clipped to real polygons, crisp borders
- **Country physics:** flag swaps, annexation sweeps, burning, scorched earth, moving/tipping/shrinking countries
- **Cartoon layer:** flag-ring emoji avatars, 40+ vector sticker props, and procedural smoke, explosions, fire, confetti, shockwaves and more
- **Deadpan presentation:** ALL-CAPS premise banner, 1–4 word captions with active-word yellow highlight (`#FEE336`), punchy hard cuts
- **Local voice, no API keys:** Kokoro ONNX narration with a configurable comedic pitch arc, or bring your own supplied WAV
- **Original procedural SFX:** 20 synthesized cues mixed under the narration with quiet comedic pockets
- **Review gates:** topic → script → preview → final, plus export QA (`final_qa.json`, contact sheet)

### What one episode produces

Every approved episode is a self-contained project folder:

| File | What it is |
| --- | --- |
| `episode.json` | Declarative scene: spoken beats, map camera, country flag states, avatars, props, FX and SFX cues |
| `narration.wav` + `narration.timing.json` | Local Kokoro voiceover plus beat-exact timings and word-level caption spans |
| `master_audio.wav` | Narration + procedural SFX, two-pass mastered to **-14 LUFS** / -1 dBTP |
| `preview.mp4` + `preview_qa_sheet.png` + `preview_qa.json` | 540×960 draft, 20-frame contact sheet for visual review, technical QA report |
| `final.mp4` + `final_qa_sheet.png` + `final_qa.json` | 1080×1920 @ 30 fps H.264/AAC master and its verified export QA report |

## Install

Clone or copy this repository (the folder containing `SKILL.md`) into your agent’s skills directory.

| Agent | Global install (all projects) | Project install |
| --- | --- | --- |
| **Claude Code** | `~/.claude/skills/whatif-borders/` | `.claude/skills/whatif-borders/` |
| **OpenAI Codex** | `~/.agents/skills/whatif-borders/` (legacy `~/.codex/skills/` is still read) | `.agents/skills/whatif-borders/` |
| **OpenCode** | `~/.config/opencode/skills/whatif-borders/` | `.opencode/skills/whatif-borders/` |
| **Gemini CLI** | `~/.gemini/skills/whatif-borders/` | `.gemini/skills/whatif-borders/` |
| **Google Antigravity** (App / CLI / IDE) | `~/.gemini/config/skills/whatif-borders/` | `.agents/skills/whatif-borders/` |

### One shared install for four of the five

Codex, OpenCode, Gemini CLI and Antigravity (App/CLI) all read `~/.agents/skills/`:

```bash
git clone https://github.com/inov8ing/whatif-borders.git ~/.agents/skills/whatif-borders
```

- **OpenCode** also reads `~/.claude/skills/` and `~/.agents/skills/` on its own.
- **Gemini CLI** also reads `~/.agents/skills/`; it can install straight from Git with `gemini skills install https://github.com/inov8ing/whatif-borders`.
- **Antigravity** uses `~/.gemini/config/skills/` for one folder shared by the App, CLI and IDE, or `.agents/skills/` inside a workspace.
- **Claude Code** reads `~/.claude/skills/`; copy the folder there too, or symlink/junction it to the shared copy.

More detail, including Windows notes: [`references/portability-setup.md`](references/portability-setup.md).

## Requirements

- **Python 3.10+**
- **FFmpeg and ffprobe** on `PATH`
- Python packages: `pip install -r requirements.txt`
- **Local voice (recommended):** `pip install kokoro-onnx`, then place `kokoro-v1.0.onnx` and `voices-v1.0.bin` in `~/.cache/kokoro-onnx/` (or set `KOKORO_ONNX_MODEL` and `KOKORO_ONNX_VOICES`). A supplied WAV or a loopback Kokoro server also works.

Check your setup:

```bash
python scripts/doctor.py
```

On Windows, use `python` (not `python3` if that hits the Microsoft Store alias) and wrap paths with spaces in double quotes.

## Quick start

Open your agent in a project folder and ask:

> Use the `whatif-borders` skill. Pitch me 4 absurd “What if...” map shorts. After I pick one, write the script and show it to me. Then build the preview, show me the QA sheet, and wait for my approval before the final render.

The skill follows three creative gates with the default voice:

1. **Topic** — pitches 3–5 ranked original premises, each with a hook line, running callback gag, featured countries and map-physics ideas.
2. **Script** — writes an 85–115 word, 18–24 beat deadpan script with one absurd running gag and a twist ending; no audio or rendering until you approve it.
3. **Preview** — authors `episode.json`, synthesizes the local voice and SFX mix, renders `preview.mp4` (540×960) and inspects `preview_qa_sheet.png`. After approval it renders `final.mp4` (1080×1920 @ 30 fps) and checks decode, loudness and sync.

### Manual commands

Use `<project>` for the folder holding your `episode.json` (for example `./rain-borders`).

```bash
# Environment check
python scripts/doctor.py

# List local voices / make audition clips
python scripts/voice.py list-voices
python scripts/voice.py sample --voices am_adam,am_onyx,bm_george --out-dir ./voice_samples

# Resolve a country name or code against bundled Natural Earth borders
python scripts/fetch_assets.py lookup "Poland"

# Validate an episode before spending render time
python scripts/validate_episode.py <project>/episode.json

# Build fast draft preview (voice + SFX + 540x960 video + QA sheet)
python scripts/make_video.py <project>/episode.json --preview

# After approval: render 1080x1920 final master (voice + SFX + QA sheet)
python scripts/make_video.py <project>/episode.json --final

# Re-run export QA on any video
python scripts/check_export.py <project>/final.mp4 --qa-sheet <project>/final_qa_sheet.png

# Regenerate the procedural SFX pack (optional)
python scripts/sfx_pack.py --force
```

## Repository layout

```text
whatif-borders/
├── SKILL.md                     # Agent entry point: gates, guardrails, cheat sheet
├── README.md
├── LICENSE                      # MIT (code and docs)
├── requirements.txt
├── docs/
│   └── inspiration-whatifborders-tiktok.png  # Screenshot of the original profile (inspiration proof)
├── scripts/
│   ├── doctor.py                # Environment readiness audit
│   ├── validate_episode.py      # Schema + borders + SFX + pacing checks
│   ├── fetch_assets.py          # Country lookup + flag cache
│   ├── voice.py                 # Local Kokoro voiceover, timing, pitch arc
│   ├── sfx_pack.py              # Original procedural SFX generator
│   ├── mix_audio.py             # Voice + SFX mix, -14 LUFS loudnorm
│   ├── render_map.py            # Web Mercator map + video renderer
│   ├── stickers.py              # Avatars, vector props, procedural FX
│   ├── check_export.py          # Decode, loudness, sync + QA sheet
│   └── make_video.py            # End-to-end orchestrator
├── references/
│   ├── script-formula.md        # 5-act micro-beat script formula
│   ├── style-bible.md           # Visual, motion, typography and audio spec
│   ├── timeline-schema.md       # episode.json field reference
│   └── portability-setup.md     # Per-agent install + troubleshooting
├── schemas/episode.schema.json  # JSON Schema for episode.json
├── evals/evals.json             # Starter evaluation prompts
└── assets/
    ├── maps/                    # Natural Earth GeoJSON + shaded relief (Public Domain)
    ├── fonts/                   # Montserrat-Black.ttf + OFL license
    ├── flags/                   # Cached national flag PNGs (Public Domain designs)
    └── sfx/                     # 20 original procedural WAV cues (CC0)
```

## Bundled assets and licenses

- **Code and documentation:** MIT — see [`LICENSE`](LICENSE).
- **Maps:** Natural Earth 1:50m Admin-0 countries and Shaded Relief raster — Public Domain.
- **Font:** Montserrat Black — SIL Open Font License 1.1 (`assets/fonts/OFL-Montserrat.txt`).
- **SFX:** Original procedural waveforms generated by `scripts/sfx_pack.py` — CC0.
- **Flags:** Public-domain national flag designs, cached on demand from `flagcdn.com`.

Full details are in [`assets/maps/ATTRIBUTION.md`](assets/maps/ATTRIBUTION.md).

## Credits and disclaimer

Built as an original Agent Skill inspired by the **@whatifborders** “What If” border-comedy format. It is not affiliated with, sponsored by or endorsed by @whatifborders. No videos, audio, voices, scripts or other media from that channel are bundled or downloaded by this repository; the only reference is the screenshot of the public profile in `docs/`, and the look and sound are recreated procedurally from public-domain assets and original code.

Humor guardrails live in [`references/script-formula.md`](references/script-formula.md): the format targets clever, absurd, brand-safe geography jokes and rules out slurs, hateful caricatures, real-world tragedies, graphic violence and extremist imagery.

## Contributing

Issues and pull requests are welcome. Please run `python scripts/doctor.py` and a preview build before opening a PR that touches rendering, voice or audio code, and keep bundled assets public-domain, OFL or original.
