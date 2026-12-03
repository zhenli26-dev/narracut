# Writing the voice-over

The narration is what makes the film feel researched rather than generated.
One sentence per shot, factual, and short enough to breathe.

## Shape

- **One sentence per shot.** If a fact needs two sentences, give it two shots.
- **10–18 words.** Long enough to carry a fact, short enough to caption in two
  lines. Over 22 words the caption starts fighting the picture.
- **The place name appears in the first sentence.** Viewers should know where
  they are within five seconds.
- **Real numbers, dates, names.** "Three hundred square kilometres" beats
  "vast". "Built in 1415" beats "centuries old".
- **End on a fact, not a feeling.** No "a feast for the eyes", "hidden gem",
  "must-see", "that is X", "turns gold".

## What good looks like

> Huangguoshu is the largest waterfall in Asia: seventy-eight metres high,
> a hundred and one wide.

> In 1991, an avalanche killed seventeen climbers on the mountain.

> The Hani share the water by an old rule, cut as a notch into a wooden board.

Each is checkable. Each has a number or a date. None of them editorialises.

## What to avoid

| Bad | Why |
|---|---|
| "Nature's masterpiece takes your breath away" | no information |
| "A city where ancient meets modern" | true of every city |
| "You can feel the history in every stone" | unverifiable |
| "This hidden gem is a must-see" | travel-brochure register |

## Numbers and timing

Spelling a long number out in words breaks word-level caption timing:

```
"five thousand five hundred and ninety-six metres"
   -> ASR transcribes: "5" ",596" "meters."     (3 tokens for 8 words)
```

Caption cues are mapped proportionally onto ASR tokens, so a collapse like this
shifts every caption in that line. Prefer:

- a short spoken form: `fifty-five hundred metres`
- a round figure: `more than five thousand metres`
- a different fact altogether

Small numbers and years are safe: `in 1997`, `two hundred`.

## Pronunciation of non-English names

TTS voices misread Chinese, Japanese and Korean place names. Keep the correct
spelling in `vo` (that is what the caption shows) and put a phonetic respelling
in `tts` (that is what the voice says):

```json
"vo":  {"4": "The Naxi wrote with Dongba script."},
"tts": {"4": "The Nah-shee wrote with Dong-bah script."}
```

Rules that matter:

- **Keep the token count identical** between `vo` and `tts`. Caption timing is
  mapped by token position; adding or dropping a word desynchronises the line.
- **A leading `Shy-` is read as /ʃaɪ/** ("shy"), not /ʃj/. `Shyahng` becomes
  "Xi'an". Prefer a different spelling or rephrase.
- **Hyphens glue words together.** `Shee-ling` may be read as one word and
  swallowed. If a name disappears, remove the hyphen.
- **Verify by transcription.** Synthesise the line, transcribe it back with
  speech recognition, and read what it heard. If the recogniser returns a
  different name, the listener will hear a different name too.
- **If a name cannot be made to sound right, rewrite the sentence.** "In the
  west of Hunan province" is better than a mangled "Xiangxi".
