# Verification

Every gate here exists because something slipped through without it.
Verification is the part of this pipeline that is actually hard to replace.

## The gates

| Gate | Catches | How |
|---|---|---|
| Frame sheet (`sheet`) | wrong material, title cards, watermarks | look at one frame per clip before choosing |
| Probe (`probe`) | bad in-points, burned-in subtitles, faces | 8 frames across one clip |
| Build output | token-count mismatch, narration overrun | read the per-line output |
| QC (`qc`) | shot/line mismatch, duplicated shots, black frames | one frame per shot from the **rendered file** |
| Verify (`verify`) | wrong resolution, missing audio, zero duration | ffprobe the output |
| Timing check | captions that do not match the audio | transcribe the rendered audio, compare per cue |

## Why timing is checked against the render, not the plan

A plan can be perfectly timed and the file still be wrong. The failure we hit:

> Narration text for shot 8 and shot 9 was swapped in `spec.json`.
> The audio files were **not** regenerated because they already existed.
> The result: shot 8 plays the old line 9 audio under the new line 8 caption.
> The plan was internally consistent. Only the rendered audio disagreed.

The fix is both a rule and a check:

- **Rule:** a narration file is regenerated when its text changes, not merely
  when it is missing. `build.py` compares the text it is about to speak against
  a sidecar `.txt` next to the WAV.
- **Check:** transcribe the rendered audio with word timestamps and confirm each
  caption's opening word appears within ~1 second of the cue start.

Anything flagged beyond that window is either a desync or a mis-transcription;
inspect both before changing the timing.

## Why resolution is checked before delivery

`--width` is the output **width**. Height is derived from orientation:

- landscape: `height = width × 9/16`
- vertical: `height = width × 16/9`

Passing `--width 1080 --landscape` produces **1080×606**, not 1080×1920.
Nothing errors. The file plays. It is simply the wrong size.

`narracut verify` reports width, height, duration and whether an audio stream is
present. Run it on every delivered file, in a loop if there are many.

## Why the QC sheet is not optional

Automated checks can confirm the file is well-formed. They cannot confirm that
the picture matches the words. Real examples from production:

- A line about a cable car was cut against a shot of a stone monument. The
  timing was perfect; the image was wrong.
- Two adjacent shots came from the same camera move and read as a repeated shot.
- A clip carried a burned-in copyright mark in the bottom third — invisible at
  the thumbnail size, obvious in the QC frame.

Read the sheet with the shot's line in mind. Ask: if I only saw this frame,
would I believe the sentence?

## The delivery checklist

Before handing over a film:

1. `narracut verify` — correct width × height, audio present, duration plausible.
2. QC sheet read, every cell matches its line.
3. Caption check: no page ends on a word like "the", "and", "of".
4. Narration check: place name in the first line, no clichés, numbers correct.
5. If vertical: check that the crop did not cut the subject. Centre crop is the
   default; adjust `focus` per shot only if a subject is clearly off-centre.
6. Filename and numbering match the project's convention.
