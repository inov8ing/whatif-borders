# Episode Timeline Schema (`episode.json`)

Every `whatif-borders` video is driven by a single declarative `episode.json` file. After Kokoro generates the voiceover (`narration.wav` + `narration.timing.json`), **beat timings auto-sync** to real measured speech durations — you never guess timestamps!

## Top-Level Structure

```json
{
  "title": "What if every country swapped flags with its neighbor?",
  "hook_text": "WHAT IF EVERY COUNTRY SWAPPED FLAGS?",
  "hook_duration": 2.4,
  "output": {
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "font": "Montserrat-Black.ttf"
  },
  "voice": {
    "name": "am_adam",
    "speed": 1.12,
    "lang": "en-us",
    "pitch_arc": "auto"
  },
  "defaults": {
    "pause_after": 0.44,
    "lighting": "day",
    "caption_highlight": "#FEE336"
  },
  "beats": [ ... ]
}
```

## Beat Object
Each beat is one short spoken line (`3–6 words` ideal) with its exact visual scene state and event list.

| Field | Required | Notes |
| :--- | :---: | :--- |
| `id` | Yes | Unique ID (`b01`, `b02`, ...). Matched with `narration.timing.json`. |
| `text` | Yes | Exact spoken words (also used for word-highlighted captions). |
| `caption` | No | Optional override text for captions (e.g., cleaner spelling/punctuation). Set `""` to hide caption on a beat. |
| `show_caption` | No | Boolean (default `true`). |
| `pause_after` | No | Seconds of comedic silence after spoken line (`0.25–0.90`). |
| `pitch` | No | Per-beat comedic pitch preset: `"high"` (`+3.2 st`), `"up"` (`+1.8 st`), `"normal"` (`0.0 st`), `"down"` (`-2.0 st`), `"deep"` (`-4.2 st`), `"ultra_deep"` (`-6.0 st`). Defaults to `voice.pitch_arc` (`"auto"` staircase). |
| `pitch_st` | No | Exact numeric semitone shift (`-8.0..+5.5`), overrides `pitch`. |
| `cut` | No | `true` for instant hard cut (continent jump), `false` (default) to ease camera from previous shot. |
| `camera` | Yes* | `{ "lat": 50.0, "lon": 10.0, "span_lon": 36.0, "ease": "ease_in_out", "drift": 0.03, "shake": 0.0 }` (`*` optional if continuing prior beat's camera). |
| `lighting` | No | `"day"` (default), `"night"`, `"tension"`, `"chaos"`. Transitions smoothly or cuts on `cut: true`. |
| `countries` | No | List of active country visual directives (persists? No — **stateful** if `persist: true` at episode level, or explicitly declared per beat; see below). |
| `avatars` | No | List of flag-ring emoji-ball character stickers. |
| `props` | No | List of vector icon/prop stickers. |
| `fx` | No | List of procedural particle bursts (`smoke`, `explosion`, `fire`, `confetti`, `shockwave`, `sparkles`, `dust`, `lightning`, `speed_lines`). |
| `images` | No | Optional user-provided reaction meme PNGs from `<project>/memes/`. |
| `sfx` | No | List of `{ "sound": "boom", "at": 0.15, "gain_db": -4.0 }` (names match `assets/sfx/<sound>.wav`). |

> **Important State Rule:** `countries` can either be declared fresh per beat (clearest and safest — zero accidental leftover states!) OR carry `"inherit_countries": true` on a beat to keep the previous beat's country flags/states and override only what changed!

## Country Directive
Countries match Natural Earth `ISO_A3` (recommended, e.g., `"DEU"`, `"FRA"`, `"POL"`, `"GBR"`, `"USA"`, `"ARG"`, `"FIN"`, `"JPN"`), `ISO_A2` (`"DE"`, `"FR"`), or exact English `NAME` (`"Germany"`, `"United Kingdom"`).

```json
{
  "code": "FRA",
  "mode": "flag",
  "flag": "FRA",
  "opacity": 1.0,
  "border_width": 3.0,
  "border_color": "#15181B",
  "transform": {
    "dx": 0, "dy": 0, "scale": 1.0, "rotate": 0,
    "to_dx": 140, "to_dy": 45, "to_scale": 1.05, "to_rotate": -22,
    "start": 0.1, "duration": 0.45, "ease": "ease_out_back"
  }
}
```
Supported `mode` values:
- `"flag"` — solid national flag clipped to country polygon (`flag` defaults to `code`).
- `"flag_swap"` — wipes/blends from `from_flag` (default `code`) to `flag` over `[start, start+duration]`.
- `"annex_sweep"` — sweeps `flag` across `code`'s polygon from `direction` (`"left"`, `"right"`, `"top"`, `"bottom"`, `"center"`).
- `"solid"` — solid flat color (`color`: `"#FFD426"`).
- `"burn"` — animated orange-red fire glow across the polygon.
- `"scorched"` — charred dark charcoal `#242426`.
- `"hide"` — temporarily hides the country's flag highlight (useful with `inherit_countries: true`).

Coordinates for `transform.dx/dy`: **pixels on the `1080×1920` reference canvas** (renderer auto-scales down proportionally in `540×960` preview mode!).

## Avatar Directive (`avatars`)
Positions use **either** geographic anchor (`lat`, `lon` — locks tightly onto the map as the camera pans!) **or** screen anchor (`x`, `y` normalized `0..1` of canvas width/height).

```json
{
  "country": "POL",
  "expression": "angry",
  "lat": 52.1, "lon": 19.4,
  "size": 190,
  "at": 0.0,
  "duration": null,
  "motion": "pop",
  "to_lat": 52.5, "to_lon": 13.4,
  "hat": "crown",
  "shake": 0.0
}
```
- Expressions: `neutral`, `angry`, `furious`, `scared`, `shocked`, `happy`, `smug`, `sad`, `crying`, `suspicious`, `sweat`, `grit`, `dizzy`, `sleepy`, `cool`, `love`.
- Accessories (`hat`): `mustache`, `sunglasses`, `crown`, `siren_hat`, `bandage`, `hair_tuft`, `chef_hat`.
- Motions: `pop`, `bounce`, `shake`, `wobble`, `slide`, `fly`, `spin`, `pulse`, `fade`, `static`.
- Optional `to_lat`/`to_lon` (or `to_x`/`to_y`) smoothly moves the avatar across the beat!

## Prop Directive (`props`)
```json
{
  "name": "police_car",
  "lat": 39.5, "lon": -98.0,
  "to_lat": 37.5, "to_lon": -72.0,
  "size": 165,
  "at": 0.0,
  "motion": "slide",
  "rotate": 0,
  "flip_x": false
}
```
Built-in props: `siren`, `police_car`, `house`, `door`, `boots`, `soccer_ball`, `money_bag`, `sun`, `moon`, `crown`, `mustache`, `hair`, `bandage`, `trophy`, `megaphone`, `warning`, `stop_sign`, `lock`, `key`, `rocket`, `plane`, `ship`, `shield`, `sword`, `foam_bat`, `arrow`, `thumbs_down`, `thumbs_up`, `question`, `exclamation`, `explosion_star`, `fire_icon`, `heart`, `skull_cartoon`, `coffee`, `pizza`, `phone`, `calendar`, `clock`, `peanuts`, `flag_pole`, `glasses`, `chef_hat`.

## FX Directive (`fx`)
```json
{
  "type": "explosion",
  "lat": 62.5, "lon": 25.5,
  "size": 300,
  "at": 0.08,
  "duration": 1.1,
  "seed": 42
}
```
Types: `smoke`, `explosion`, `fire`, `confetti`, `shockwave`, `sparkles`, `dust`, `lightning`, `speed_lines`.

## Image / User Meme Card Directive (`images`)
Only references local files placed in `<project>/memes/`.
```json
{
  "path": "memes/surprised_cat.png",
  "lat": 63.0, "lon": 26.0,
  "size": 270,
  "style": "card",
  "at": 0.1,
  "motion": "pop"
}
```
`style`: `"card"` (rounded dark-framed meme card) or `"cutout"` (transparent PNG with white sticker outline).

## SFX Event (`sfx`)
`at` is seconds relative to **beat start** (negative values allowed slightly up to `-0.1s` for impact anticipation, or `>= beat_speech_duration` to punch inside the silence gap!).
```json
{ "sound": "boom", "at": 0.05, "gain_db": -3.0 }
```
Built-in sounds in `assets/sfx/`:
`pop`, `whoosh`, `boom`, `mega_boom`, `thud`, `bonk`, `slide`, `siren`, `ding`, `buzzer`, `fire_crackle`, `cash`, `stomp`, `scratch`, `sparkle`, `alarm`, `cricket`, `victory`, `riser`, `splat`.
