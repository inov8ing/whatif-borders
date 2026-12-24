# Style Bible — `@whatifborders` Visual & Audio Standard

Exact reverse-engineered visual, typographic, motion, and audio specification derived from frame-by-frame inspection of both sample videos (`1080×1920`, `30 fps`, `~37–38s`).

## 1. Canvas, Safe Zones & Framing
- **Resolution & FPS:** `1080×1920` (9:16 vertical), `30 fps` exact, progressive `yuv420p`.
- **Preview draft:** `540×960`, `30 fps` (same timing, framing, and audio — faster render for approval).
- **Zero clutter:** No channel logos, watermarks, subscribe CTAs, progress bars, headers/footers, or end cards unless explicitly requested.
- **Safe zones:**
  - **Top premise banner (`0.0s` – `~2.5s`):** centered at `y = 220–440 px` (11%–23% from top), max width `88%` (`950 px`). Wraps cleanly into 2–3 tight lines.
  - **Active action stage:** `y = 400–1320 px` (`x = 70–990 px`, slight extra right margin for TikTok/Reels icons).
  - **Word-highlighted captions:** centered at `y = 1360 px` (~71% down the frame), max width `86%` (`930 px`). Clears automatically during silent visual gag beats.

## 2. Color Palette & Basemap Treatment
- **Projection:** Web Mercator (`EPSG:3857`), latitude clamped to `[-82°, +82°]`, ensuring pixel-exact alignment between the relief raster and Natural Earth country polygons.
- **Illustrated Physical Relief Basemap (Natural Earth II / Shaded Relief):**
  - Muted sage lowland terrain: `#9DB989` (soft hillshading preserves mountains/valleys)
  - Pale warm desert/arid terrain: `#F9F7C8`
  - Saturated teal-blue ocean: `#2A96B4` with a subtle pale-cyan coastal bathymetry halo (`~10–18 px` soft outer glow around land polygons)
  - Inactive country borders: crisp charcoal-olive `#3F4A3C` (`1.6–2.4 px` at 1080p)
  - Active highlighted country border: crisp near-black `#15181B` (`2.5–3.5 px`)
- **Mood / Lighting Tints (scene-level atmosphere shifts):**
  - `day` (default): crisp bright physical map (`brightness 1.0`, zero overlay)
  - `night`: deep slate-navy tint (`rgba(16, 36, 72, 0.44)` multiply/blend) for *"one night"* / *"lights out"* scenes — snap cleanly back to `day` for *"the sun comes up"*!
  - `tension`: subtle desaturated vignette (`rgba(15, 22, 34, 0.30)`)
  - `chaos`: slight warm tint (`rgba(90, 24, 12, 0.14)`) with subtle camera shake

## 3. Dynamic Country States (Core Storytelling Device)
Only countries involved in the active gag display solid crisp flags; all bystanders remain calm shaded relief. Every country can transition per beat/event:
- `flag`: full national flag clipped cleanly to the real GeoJSON multipolygon (slightly enriched saturation, 92–100% opacity so colors pop against the calm relief map; tiny islands preserved).
- `flag_swap`: morph/cross-fade or wipe a country's territory into **another** country's flag (annexation / identity gag — e.g., Poland turns into the German flag).
- `solid`: flat fill color (e.g., `#FFD426` flash warning, `#FFFFFF` shock flash, `#D93829` alert).
- `burn`: radial/noise-modulated orange-yellow-red fire glow across the polygon (`#FFDE4D` → `#FF6B1A` → `#CC1800`) paired with smoke particles.
- `scorched`: charred matte charcoal `#242426` after an explosion or fire (*"nothing to take"*, *"exploded"*).
- `annex_sweep`: left-to-right or radial expansion of one country's flag advancing across a neighbor's polygon (conquest gag).
- `transform`: live **translate + rotate + scale + bounce** of a detached country polygon (e.g., Germany tipping sideways onto Austria, flying across the ocean, shrinking, or jittering when scared/angry!).

## 4. Hybrid Sticker Layer (4× Supersampled Clean Edges)
Every floating overlay has crisp anti-aliased vector edges and an optional white sticker outline (`6–10 px` equivalent at 1080p) so it separates cleanly from flags and borders.
- **Flag-ring circular avatars (`avatar`):** thick dark outer ring (`4 px`) + real country flag clipped into a concentric ring + expressive flat cartoon emoji face in the center (eyes, brows, mouth, sweat drop, blush, or shades).
  - Built-in expressions: `neutral`, `angry`, `furious`, `scared`, `shocked`, `happy`, `smug`, `sad`, `crying`, `suspicious`, `sweat`, `grit`, `dizzy`, `sleepy`, `cool`, `love`.
  - Animations: `pop` (overshoot back-out), `bounce`, `shake`, `wobble`, `slide`, `fly`, `spin`, `pulse`, `fade`.
  - Tiny expressive props attached to avatar head: `mustache`, `sunglasses`, `crown`, `siren_hat`, `bandage`, `hair_tuft`, `tears`.
- **Vector props (`prop`):** clean white-outlined flat stickers (~`140–240 px`):
  - `siren`, `police_car`, `house`, `door`, `boots`, `soccer_ball`, `money_bag`, `sun`, `moon`, `crown`, `mustache`, `hair`, `bandage`, `trophy`, `megaphone`, `warning`, `stop_sign`, `lock`, `key`, `rocket`, `plane`, `ship`, `shield`, `sword`, `foam_bat`, `arrow`, `thumbs_down`, `thumbs_up`, `question`, `exclamation`, `explosion_star`, `fire_icon`, `heart`, `skull_cartoon`, `coffee`, `pizza`, `phone`, `calendar`, `clock`, `peanuts`, `flag_pole`, `glasses`, `chef_hat`.
- **Procedural particle FX (`fx`):**
  - `smoke`: expanding cluster of overlapping flat grey/silver circles with crisp dark outlines (`#7B7E82`, `#9CA0A4`, `#585C60`) rising & fading — iconic `@whatifborders` signature look!
  - `explosion`: flash star + expanding dark-outlined smoke puff ring + flying colorful polygon confetti/debris shards with gravity!
  - `fire`: fluttering layered red/orange/yellow cartoon flames + rising smoke dots.
  - `confetti`: colorful rotating rectangle/diamond shards bursting upward with gravity.
  - `shockwave`: rapid expanding crisp ring ripple.
  - `sparkles`: twinkling 4-point star bursts.
  - `dust`: tiny beige puffs behind sliding/falling countries or cars.
  - `lightning`: jagged yellow-white flash bolt across target country.
  - `speed_lines`: short radial comic motion lines on fast impacts/kicks.
- **Optional Meme Cards (`image`):** Load any user-supplied PNG/JPG from `<project>/memes/` (zero copyright risk). Renders either as a dark rounded-rect reaction card (`radius 22px`, `6px #1A1D22` border, subtle drop shadow) or as a transparent sticker cutout with crisp white outline.

## 5. Typography & Word-Highlight Captions
- **Font:** Bundled `Montserrat-Black.ttf` (primary — bold geometric heavy-outlined look matching both samples; SIL OFL). Also supports any custom `.ttf` placed in `assets/fonts/`.
- **Top Premise Hook (`0.0s` – `~2.5s`):**
  - Size `68–76 px` (auto-fits width cleanly), ALL CAPS, centered, tight line spacing (`1.06×`).
  - Pure white `#FFFFFF` fill + thick black stroke (`11–13 px` outer round join) + soft drop shadow.
  - Slight pop-in (`0.90 → 1.04 → 1.00` over `0.18s`), exits cleanly once beat 2 starts.
- **Bottom Captions:**
  - Size `64–70 px`, ALL CAPS, **1–4 words per chunk** (prefer `2–3` words; break cleanly on clause/beat edges).
  - Inactive words: `#FFFFFF`.
  - **Active spoken word:** `#FEE336` (exact measured bright yellow from sample 2!).
  - Heavy black stroke (`10–12 px`, round join) + subtle vertical shadow so legibility is 100% over light desert AND dark blue ocean.
  - Clears smoothly during silent visual reaction pauses so the gag breathes.

## 6. Motion, Camera & Transitions
- **Camera (`lat`, `lon`, `span_lon`):** Web Mercator framing centered on focal country/region.
  - Fast punchy **hard cuts** when jumping between continents (Europe ↔ Americas ↔ Asia), matching V1/V2 (`7–8` major cuts per ~38s video).
  - Smooth `ease_in_out_cubic` pans/zooms within the same continent (`0.25–0.65s`).
  - Subtle micro-zoom drift (`2–4%`) or `shake` on impact/explosion frames so scenes feel alive (aim for low static frame share — lively, never frozen!).
- **Anticipation & Punch:** Actions fire **on or 0.05s before** the keyword in narration, landing inside the comedic silence pocket right after the line.

## 7. Audio Mix Targets
- **Narrator:** Local `kokoro_onnx` (**`am_adam`** default, speed `1.10–1.16`, baseline median `~126 Hz`), trimmed leading/trailing dead air inside each beat.
- **Dynamic Comedic Pitch Staircase (measured from both reference videos: `12.6–14.6 st` total range):**
  - Both `@whatifborders` samples shift pitch dramatically per beat (`HIGH → mid → DEEP` inside each 2–3 beat mini-arc, never flat monotone!).
  - **`high` (`+3.2 st`, formants preserved):** new mini-arc setup / sudden absurd twist (*"Finland loses its map!"*, *"Poland takes Berlin!"*).
  - **`up` (`+1.8 st`, formants preserved):** rising action / panicked beat.
  - **`normal` (`0.0 st`):** opening premise question / neutral transition.
  - **`down` (`-2.0 st`, formants preserved):** dry deadpan follow-up (*"Nobody checks on Finland."*, *"It throws them back."*).
  - **`deep` (`-4.2 st`, subtle chest shift):** punchline reveal / menacing reaction (*"Then it drizzles again."*, *"Portugal owns France now."*).
  - **`ultra_deep` (`-6.0 st`, subtle chest shift):** final deadpan button (*"For some reason."*, *"Run."*).
  - Driven via FFmpeg `rubberband` (with automatic `asetrate+atempo` fallback); configurable per beat (`pitch` / `pitch_st`) or automatic via `voice.pitch_arc: "auto"` (`"flat"` disables).
- **Comedic Beat Pacing:** Target **`0.35–0.55s`** pause between micro-beats (longer `0.60–0.85s` right before a punchline or after an absurd reveal!).
- **SFX:** Punchy isolated procedural cues from `assets/sfx/` timed to events (`pop`, `whoosh`, `boom`, `mega_boom`, `bonk`, `thud`, `slide`, `siren`, `ding`, `buzzer`, `fire_crackle`, `cash`, `stomp`, `scratch`, `sparkle`, `alarm`, `cricket`, `victory`, `riser`, `splat`). Mixed `−8 dB` to `−3 dB` relative to voice peaks; never muddy the spoken words.
- **Master Loudness:** Two-pass FFmpeg `loudnorm` targeting **`-14.0 LUFS`** integrated (punchy YouTube Shorts / Reels / TikTok standard, close to samples' `-12.7` / `-13.1 LUFS`), true peak **`-1.0 dBTP`**, AAC LC `48000 Hz` stereo `192 kbps`.
- **Silence Policy:** True quiet pockets between narration & SFX (no heavy constant music bed washing out the deadpan timing).
