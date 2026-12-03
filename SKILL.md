---
name: narracut
description: Produce narrated short-form documentaries from a folder of raw footage — shot selection, narration, burned-in captions, music ducking, landscape and vertical versions from one edit. Use when the user has footage and wants a finished narrated short film, or wants a repeatable batch pipeline rather than a one-off edit. Human reviews the shots and the facts; the machine does timing, rendering and verification.
---

# NarraCut

Turn raw clips into a narrated short film, in landscape and vertical, with
captions burned in and music that gets out of the way when someone speaks.

**This is a human-in-the-loop production tool, not a one-click generator.**
The machine cannot tell you whether a shot is the right temple, or whether a
stated fact is true. Those decisions stay with the user — the skill exists to
remove the tedious, error-prone parts around them.

---

## Principle

1. **Frames over filenames.** Filenames lie. A clip named `航拍古城日出` may be a
   title card. Always look at frames before choosing a shot.
2. **The plan is the artifact.** Creative decisions live in `spec.json`; the
   render is reproducible from it. Never hand-tweak an output you cannot
   regenerate.
3. **Verify before showing.** Every render gets a structural check and a
   per-shot frame sheet. If it would not ship, do not present it.
4. **Degrade, don't crash.** TTS, ASR, scene detection and LLM features are
   optional. Missing capability produces a clear message and a working fallback,
   never a stack trace.
5. **The human decides; the machine measures.** Never invent facts, never claim
   a shot matches content you have not looked at.

---

## Workflow

```
1. survey    index the folder                    [machine]
2. sheet     contact sheet of everything          [machine]
   ── USER LOOKS. picks candidate shots ──        [human]
3. probe     frames across each chosen clip       [machine]
   ── USER CONFIRMS in-points / rejects ──        [human]
4. spec      write shot list + narration          [machine drafts, human edits]
   ── USER APPROVES facts and wording ──          [human]
5. build     narration, timing, captions          [machine]
6. render    landscape and/or vertical            [machine]
7. qc        one frame per shot                   [machine]
   ── USER REVIEWS the film ──                    [human]
```

### 1. Index the material

```bash
python narracut.py survey /path/to/footage
```

Writes `cand.json`: every clip with duration and pixel size. Same basename in
`.mov` and `.mp4` counts once. Files under 3 s or 64 KB are skipped.

### 2. See everything at once

```bash
python narracut.py sheet /path/to/project
```

Writes `review/sheet.jpg` plus `review/index.txt` (numbered list matching tile
order). **Read the image.** Pick clips by what they show, not by their names.

For a clip whose name is uninformative:

```bash
python narracut.py probe /path/to/project "<clip-key>" 8
```

One strip of 8 frames across the clip, with the sample times printed.

### 3. Write the spec

Create `spec.json` in the project:

```json
{
  "bgm": "/path/to/music.mp3",
  "bgm_start": 20.0,
  "tail": 2.5,
  "shots": [
    {"key": "clip-a", "vo": 1, "in": 3.0},
    {"key": "clip-b", "vo": 2},
    {"key": "clip-c", "vo": null, "dur": 4.0}
  ],
  "vo": {
    "1": "One factual sentence per shot.",
    "2": "Numbers and dates welcome. Clichés are not."
  }
}
```

- `key` is a key from `cand.json` (filename without extension).
- `in` is the start offset inside the clip. Omit it to take 40% in.
- `dur` is the shot length. Omit it to size the shot to its narration.
- `vo: null` makes a silent B-roll shot.
- `tts` overrides text for speech synthesis only; captions keep the real spelling.

**Narration rules (see `references/narration.md`):**
one sentence per shot · 10–18 words · factual, with real numbers, dates and
names · the place name appears in the first line · no travel-brochure endings ·
do not spell out long numbers word by word (see Hard Rules).

### 4. Build the timeline

```bash
python narracut.py build /path/to/project
```

- Synthesises narration if `edge-tts` is installed, otherwise uses `vo_files`.
- Gets word-level timings if `faster-whisper` is installed, otherwise falls
  back to proportional timing (works, but drifts on uneven lines).
- Writes `plan/edit_plan.json` and `plan/subs.json`.

Watch the output: every line prints its duration and whether word timing was
available.

### 5. Render

```bash
python narracut.py render /path/to/project --orientation both
```

Landscape is `--width 1920`, vertical `--width 1080`. One plan produces both:
the vertical version is a centre crop of the same edit, so narration, captions
and music are identical.

### 6. Review the result

```bash
python narracut.py qc /path/to/project
```

One frame per shot, tiled. **Read it and check every cell:** does the picture
match the line? Any burned-in watermark, subtitle, face, black frame, repeated
shot? Structural checks come from `narracut verify <file>`.

---

## Hard rules

These produce silent failures when broken. They are not style preferences.

1. **Never trust a filename.** Confirm with frames.
2. **Never bundle or redistribute the user's footage.** Index it where it lives.
3. **Never invent facts.** If a number, date or name is not known, leave it out.
4. **Do not write long numbers as words in narration.** `five thousand five
   hundred` is transcribed by ASR as `5 ,596`, which breaks word-level caption
   timing. Use a short form (`fifty-five hundred`) or rephrase.
5. **A caption must not end on a function word**, and must not split a proper
   noun or an adjective from its noun. `subs.py` enforces this; do not bypass it.
6. **Fonts must be passed to `drawtext` as a path relative to the project
   directory.** Some ffmpeg builds fail to parse a drive-letter colon.
7. **The segment cache key includes media, in-point, duration, orientation and
   output width.** Never reuse segments across widths — the result is a soft
   render with no error.
8. **Check the output resolution before delivering.** `--width` is the *output
   width*; height is derived. Passing 1080 with `--landscape` yields 1080×606.
9. **Verify timing against the rendered audio, not against the plan.** A caption
   can be correctly timed in the plan and wrong in the file.

---

## Optional capabilities

Run `python narracut.py caps` to see what is available.

| Capability | Install | Without it |
|---|---|---|
| `edge-tts` | `pip install edge-tts` | provide `vo_files` with your own WAVs |
| `faster-whisper` | `pip install faster-whisper` | proportional caption timing |
| `scenedetect` | `pip install scenedetect` | choose in-points manually |
| `pillow` | `pip install pillow` | captions cannot be laid out |

`faster-whisper` downloads a model (~1.5 GB for `medium`) on first use. Treat
that as an explicit choice by the user, not an automatic download.

---

## Files the skill writes

```
<project>/
  cand.json              material index
  spec.json              your creative decisions
  plan/edit_plan.json    resolved timeline
  plan/subs.json         caption cues
  work/                  segments, fonts, intermediate audio
  output/                rendered films
  review/                contact sheets and QC images
```

---

## Further reading

- `references/narration.md` — how to write the voice-over
- `references/verification.md` — the checks, and what each one catches
- `references/pitfalls.md` — every failure this pipeline was built to avoid
