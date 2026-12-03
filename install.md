# Installation

Setup is four steps. Steps 3 and 4 are optional — the pipeline works without
them, with reduced automation.

---

## 1. ffmpeg (required)

| Platform | Command |
|---|---|
| macOS | `brew install ffmpeg` |
| Ubuntu / Debian | `sudo apt update && sudo apt install ffmpeg` |
| Windows | `winget install ffmpeg` (or download a build and add its `bin` to PATH) |

Verify:

```bash
ffmpeg -version
ffprobe -version
```

If ffmpeg is not on `PATH`, point the tool at it:

```bash
export NARRACUT_FFMPEG=/path/to/ffmpeg
export NARRACUT_FFPROBE=/path/to/ffprobe
```

On Windows (PowerShell):

```powershell
$env:NARRACUT_FFMPEG = "C:\ffmpeg\bin\ffmpeg.exe"
$env:NARRACUT_FFPROBE = "C:\ffmpeg\bin\ffprobe.exe"
```

## 2. Python dependencies

```bash
python -m pip install pillow
```

`pillow` is required: captions are laid out with it and burned in with
ffmpeg's `drawtext`.

Check what the machine can do:

```bash
python narracut.py caps
```

You should see `[x] ffmpeg`, `[x] ffprobe`, `[x] pillow`.

## 3. Narration synthesis (optional)

```bash
python -m pip install edge-tts
```

No API key is needed; edge-tts uses Microsoft's public speech service and
requires network access.

Without it, supply your own narration WAVs through `spec.vo_files`.

## 4. Word-level caption timing (optional)

```bash
python -m pip install faster-whisper
```

On first use it downloads a model. The default is `medium`, about 1.5 GB:

```bash
# This is the step that downloads the model. Run it deliberately.
python -c "from faster_whisper import WhisperModel; WhisperModel('medium')"
```

To use a smaller model or a different cache directory:

```bash
export NARRACUT_WHISPER_MODEL=small
export NARRACUT_MODEL_DIR=/path/to/models
```

Without it, caption timing falls back to proportional word distribution.
That is fine for evenly paced narration and drifts on uneven lines.

## 5. Shot detection (optional)

```bash
python -m pip install scenedetect
```

Used only when you want automatic shot boundaries. Manual in-points work
without it.

---

## Smoke test

No footage required — the demo generates its own clips:

```bash
python narracut.py demo ./demo
python narracut.py build  ./demo/project
python narracut.py render ./demo/project --orientation both
python narracut.py qc     ./demo/project
```

Expected:

- `plan: 4 shots, ~24.9s`
- `landscape-1920.mp4` at 1920×1080
- `vertical-1080.mp4` at 1080×1920
- `review/qc.jpg` showing four frames with captions burned in

If all four exist, the installation is complete.

---

## Registering as a skill (Claude Code)

Copy or symlink this directory into your skills folder:

```bash
# user-level
ln -s "$(pwd)" ~/.claude/skills/narracut

# or project-level
mkdir -p .claude/skills
ln -s "$(pwd)" .claude/skills/narracut
```

On Windows, copy the folder to `%USERPROFILE%\.claude\skills\narracut`.

The agent reads `SKILL.md` for the workflow and `references/` for the details.

---

## Troubleshooting

**`ffmpeg not found`** — install it or set `NARRACUT_FFMPEG`.

**Nothing is written to `output/`** — check the command output; ffmpeg errors are
printed with the failing command. Re-run with a smaller `--width` to iterate faster.

**Captions are missing** — `pillow` is not installed, or the font is missing.
The bundled font is copied into `<project>/work/fonts/` automatically.

**Narration sounds wrong for non-English names** — see
`references/narration.md`, section "Pronunciation of non-English names".

**A short preview looks soft in the master** — clear `work/seg_*` and re-render.
Segments are cached per output width, so this should not happen; if it does,
the cache key was modified.
