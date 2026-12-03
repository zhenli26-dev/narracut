# NarraCut

**Narrated short-form documentaries from a folder of raw footage.**

Point it at clips, choose the shots, write the facts, and get a finished film
with voice-over, burned-in captions, ducked music, and both landscape and
vertical versions from the same edit.

It is built for repeatable production — a batch of cities, a series of explainers,
a set of travel shorts — not for a single hand-crafted edit.

> **Human in the loop, by design.** The machine indexes material, times the
> narration, renders, and verifies. It does not decide whether a shot shows the
> right thing, or whether a stated fact is true. Those stay with you.

---

## What it does

- **Indexes** a folder of footage: duration, resolution, one entry per clip
- **Contact sheets** every candidate shot so you can choose by looking
- **Probes** a clip at 8 points so you can pick an in-point without scrubbing
- **Times narration** to the frame, with word-level captions when ASR is available
- **Ducks music** under speech automatically (sidechain compression)
- **Burns captions** with semantic line breaks, not arbitrary character counts
- **Renders** landscape and vertical from one plan — same audio, same captions
- **Verifies** the output: resolution, audio stream, per-shot frame sheet

## What it does not do

- It does not choose shots for you. You look at frames.
- It does not write true facts for you. You check them.
- It does not download or bundle footage. Bring your own.
- It does not replace an editor for creative structure.

---

## Quick start

```bash
git clone <this repo>
cd narracut
pip install pillow            # required for captions
pip install edge-tts          # optional: narration synthesis
pip install faster-whisper    # optional: word-level caption timing

# 1. Smoke test with synthetic clips (no footage needed)
python narracut.py demo ./my-demo
python narracut.py build  ./my-demo/project
python narracut.py render ./my-demo/project --orientation both

# 2. With your own footage
python narracut.py survey  /path/to/footage
python narracut.py sheet   /path/to/footage
#    ^ read review/sheet.jpg and pick clips

python narracut.py probe   /path/to/footage "<clip-key>" 8
#    ^ read review/probe.jpg and choose in-points

# write spec.json (see SKILL.md)
python narracut.py build   /path/to/footage
python narracut.py render  /path/to/footage --orientation both
python narracut.py qc      /path/to/footage
```

## Requirements

| | |
|---|---|
| Python | 3.10+ |
| ffmpeg / ffprobe | required |
| pillow | required for captions |
| edge-tts | optional, narration synthesis |
| faster-whisper | optional, word-level timing (~1.5 GB model) |
| PySceneDetect | optional, automatic shot detection |

`ffmpeg` is located from `PATH`, or set `NARRACUT_FFMPEG=/path/to/ffmpeg`.
Run `python narracut.py caps` to see what is available on your machine.

## Project layout

```
<project>/
  cand.json              indexed material
  spec.json              shots + narration (yours to edit)
  plan/edit_plan.json    resolved timeline
  plan/subs.json         caption cues
  work/                  segments, font, audio intermediates
  output/                rendered films
  review/                contact sheets, QC frames
```

## The plan format

One plan, two orientations. A shot is:

```json
{"clip": 1, "in": 3.2, "dur": 6.5, "media": "/abs/path/clip.mp4"}
```

`focus` (0–1) shifts the vertical crop horizontally; omit it for centre crop.
`pan_to` adds a slow drift across the shot.

## Licensing and assets

- Code: MIT (see `LICENSE`).
- Bundled font: SIL Open Font License — verify before redistributing.
- Demo clips: generated locally with ffmpeg; no third-party footage is included.
- **No sample footage or music is bundled.** Bring your own, or let the demo
  generator synthesize placeholder clips.

## Why the verification steps exist

Each gate in this pipeline was added after a specific failure produced a wrong
film with no error. `references/verification.md` lists them, and
`references/pitfalls.md` records every trap. If you fork this, keep the checks —
they are the part that saves the most time.

## 中文文档

[README.zh-CN.md](README.zh-CN.md)
