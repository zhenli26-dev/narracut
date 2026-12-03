# Pitfalls

Every item here produced a wrong or broken output at least once.

## Rendering

**Segment cache ignoring output width.**
The cache key must include media, in-point, duration, orientation, width and
CRF. If width is omitted, a 540 px preview segment is reused in a 1080 px
master. The film plays, but it is soft, and nothing warns you.

**`--width` is width, not the long edge.**
Landscape 1080 width is 1080×606. For a 1920×1080 master pass `--width 1920`;
for 1080×1920 pass `--width 1080` with vertical orientation.

**Font path with a drive letter.**
Some Windows ffmpeg builds cannot parse `C:/...` inside a filter argument. Copy
the font into `<project>/work/fonts/` and pass a path relative to the project,
running ffmpeg with the project as its working directory.

**In-point past the end of a clip.**
Clamping silently lands on the clip's end card or a black frame. Check
`in + dur` against the source duration before rendering.

**Reusing a stale segment after an edit.**
Content-addressed keys solve this, but only if every input that affects pixels
is in the key. When in doubt, clear `work/seg_*`.

## Narration and captions

**Changed text, unchanged audio.**
A WAV that already exists is not regenerated. Keep a sidecar with the exact
text and regenerate when it differs.

**Spelled-out long numbers.**
`five thousand five hundred` becomes three ASR tokens, which shifts the whole
line's caption timing. Use short forms or rephrase.

**Phonetic respelling changing the token count.**
Captions and speech must have the same number of tokens; timing is mapped by
position. If the respelling adds a syllable as a separate word, the line drifts.

**Hyphenated respellings merging into one token.**
`Shee-ling` may be read as a single swallowed word. Remove the hyphen or
rephrase.

**A caption ending on a function word.**
"The river runs through the / town" is hard to read. The pager enforces this;
do not hand-write cues that break it.

## Material handling

**Filenames are not evidence.**
A clip named after a place may be a title card, a different location, or a
watermarked copy. Look at frames.

**Long clips carry burned-in subtitles and watermarks.**
Clips over ~2 minutes are far more likely to be documentary excerpts with
hard-coded subs. Probe several points, not just one.

**Static test sources compress to almost nothing.**
A contact sheet built from `smptebars` looks like black frames. Use moving
sources for demos, and keep the minimum file size low enough that short real
clips are not filtered out.

## Process

**Batching by loop without counting successes.**
A shell loop that prints progress can look healthy while every item failed.
Count successes and failures explicitly, and print failures.

**Reading only the tail of a long log.**
One failure at the end tells you nothing about 55 failures above it.

**A trailing line without a newline is skipped by `while read`.**
Files written without a final newline silently lose their last entry. Ensure
the list ends with a newline, or iterate another way.

**Assuming a regenerated image is fresh.**
Re-reading a file at the same path can return a cached copy. Write QC and probe
outputs to new filenames each run.
