# Portability & Setup Guide (Claude Code, Codex, OpenCode, Gemini CLI, Antigravity)

This skill is pure **Agent Skills format** (`SKILL.md` + relative-path `scripts/`, `assets/`, `references/`, `schemas/`). Zero vendor-locked MCP tools, zero API keys, zero Node/browser headless stack required.

## Installing in Any Coding Agent

Clone or copy the entire `whatif-borders/` folder (the folder containing `SKILL.md`, not just `SKILL.md`) into one of these locations:

| Agent | Global (all projects) | Project |
| --- | --- | --- |
| **Claude Code** | `~/.claude/skills/whatif-borders/` | `<project>/.claude/skills/whatif-borders/` |
| **OpenAI Codex** | `~/.agents/skills/whatif-borders/` (documented; legacy `~/.codex/skills/` is still read) | `<project>/.agents/skills/whatif-borders/` |
| **OpenCode** | `~/.config/opencode/skills/whatif-borders/` | `<project>/.opencode/skills/whatif-borders/` |
| **Gemini CLI** | `~/.gemini/skills/whatif-borders/` | `<project>/.gemini/skills/whatif-borders/` |
| **Google Antigravity** (App / CLI / IDE) | `~/.gemini/config/skills/whatif-borders/` | `<project>/.agents/skills/whatif-borders/` |

Notes:
- **Shared install:** Codex, OpenCode, Gemini CLI and Antigravity (App/CLI) all read `~/.agents/skills/`. Put one copy in `~/.agents/skills/whatif-borders/` and those agents share it.
- **OpenCode** also scans `~/.claude/skills/` and `~/.agents/skills/` automatically.
- **Gemini CLI** also reads `~/.agents/skills/`; workspace skills (`.gemini/skills/` or `.agents/skills/`) load only when the workspace is trusted. `gemini skills install https://github.com/inov8ing/whatif-borders` can install from Git.
- **Antigravity** App, CLI and IDE share `~/.gemini/config/skills/`. Its CLI additionally reads `~/.gemini/skills/` and `~/.gemini/antigravity-cli/skills/`, which the App does not read.
- **Claude Code** reads `~/.claude/skills/` and `<project>/.claude/skills/`. Copy the folder there or link it to the shared `~/.agents/skills/` copy (symlink, or a directory junction on Windows).
- **Other agents:** Place anywhere readable by the agent and point the prompt at `whatif-borders/SKILL.md`.

All paths inside scripts resolve relative to `Path(__file__).resolve().parent.parent`, so the skill works regardless of OS or install folder.

## Requirements

- **Python 3.10+** with:
  ```bash
  pip install -r requirements.txt
  ```
  Packages: `numpy`, `pillow`, `opencv-python`, `shapely`, `scipy`, `requests`, `soundfile`, `jsonschema`
- **FFmpeg & ffprobe** on `PATH`
- **Local Kokoro TTS** (any one of these auto-detected by `scripts/voice.py`):
  1. **`kokoro_onnx`** (recommended, fastest CPU setup): `pip install kokoro-onnx`. Automatically checks `KOKORO_ONNX_MODEL` / `KOKORO_ONNX_VOICES` env vars, `~/.cache/kokoro-onnx/`, `~/.local/share/kokoro-onnx/`, and `~/kokoro/`. Place `kokoro-v1.0.onnx` and `voices-v1.0.bin` in `~/.cache/kokoro-onnx/`.
  2. **`kokoro` PyTorch package** (`KPipeline`) — fallback if installed instead of `kokoro_onnx`.
  3. **Localhost Kokoro HTTP server** (OpenAI-compatible `http://127.0.0.1:8880/v1/audio/speech` or `KOKORO_ENDPOINT`) — loopback only for security.
  - Also supports `--supplied audio.wav` if the user provides their own voiceover recording.

Minimal install on a new machine:

```bash
pip install -r requirements.txt
pip install kokoro-onnx        # only needed for the built-in local voice
```

## Quick Environment Check

```bash
python scripts/doctor.py
```

Reports PASS/WARN/MISSING for Python packages, FFmpeg, bundled fonts, bundled relief map & GeoJSON, SFX pack, and detected Kokoro backend + available voices.

## Voice Selection & Sampling

List installed voices:

```bash
python scripts/voice.py list-voices
```

Recommended narrators in Kokoro v1.0:
- `am_adam` — crisp American male (**default**; pairs cleanly with `rubberband` dynamic pitch jumps!)
- `am_onyx` — deeper, calmer deadpan American male
- `bm_george` — dry British documentary deadpan
- `bm_daniel` — clean British storyteller
- `am_michael` — clear neutral American male
- `af_heart` — natural expressive American female

Quickly generate 3-second audition clips:

```bash
python scripts/voice.py sample --voices am_adam,am_onyx,bm_george --out-dir ./voice_samples
```

## Flag Caching & Offline Use

`scripts/fetch_assets.py` downloads only the crisp national flag PNGs referenced by an episode (`flagcdn.com/w640/{iso2}.png`, Public Domain flag artwork) and caches them in `<skill-dir>/assets/flags/` (or `--cache-dir <project>/cache/flags`) so repeated videos render 100% offline. The repo ships a handful of cached flags used by the starter evals; new countries are fetched on demand.

## Optional Custom Memes Folder

To include user-supplied reaction meme cutouts without scraping copyrighted images from the web, ask the user to drop PNG/JPG files into `<project>/memes/` and reference them in `episode.json` under `"images"`.

## Troubleshooting

- **Missing `ne_relief_world.jpg` or `ne_50m_countries.geojson`:** Verify you copied the complete `assets/` folder, not just `SKILL.md`.
- **First render seems busy:** The first map render writes a Web Mercator relief cache (`assets/maps/ne_relief_merc_4096.jpg`, ignored by git) from `ne_relief_world.jpg`; later renders reuse it.
- **Voice sounds slightly fast or flat:** Adjust `voice.speed` (`0.98–1.10`) or increase `pause_after` (`0.45–0.70`) on punchline beats.
- **Word-level caption timing:** `voice.py` measures exact beat durations directly from synthesized audio and distributes active-word highlight spans proportionally by syllable/character weight (plus punctuation pauses). If `faster-whisper` is installed and `--align-words` is passed, it refines word highlights using real forced alignment!
- **Windows PowerShell note:** Use `python` (not `python3` if it hits the Store alias) and wrap file paths with spaces in double quotes.
