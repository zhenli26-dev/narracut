# -*- coding: utf-8 -*-
"""Subtitle paging.

Splits a narration line into caption-sized pages at *semantic* boundaries
rather than on a fixed character count. This is what keeps one-line
subtitles readable instead of arbitrarily chopping mid-phrase.

Rules (learned the hard way):
  1. Split first on punctuation: , ; : -- and sentence enders.
  2. Split long clauses only *before* a noun-phrase or clause start
     (preposition / conjunction / determiner / sentence starter).
  3. Never split adjective|noun  ("new|ideas" is wrong).
  4. Never split a proper noun ("Ping|An" is wrong).
  5. A page must not end on a function word.
  6. Never split verb + particle ("went|up" stays together).
  7. If no legal boundary exists and the sentence is short enough, keep it whole.
"""
import math
import re

MAXLEN = 36        # target characters per page
MINWORDS = 3       # never leave fewer words than this on a page
HARD_LEN = 60      # only above this do we force an even split as a last resort

SAFE_BEFORE = {
    # conjunctions / relatives / clause openers
    "and", "but", "or", "so", "yet", "nor", "because", "while", "when", "as", "if",
    "that", "which", "who", "whom", "whose", "where", "after", "before", "until",
    "since", "though", "although", "however", "then", "than",
    # prepositions
    "of", "in", "on", "at", "to", "with", "from", "by", "into", "over", "under",
    "across", "around", "near", "between", "through", "about", "along", "during",
    "without", "within", "against", "toward", "towards", "inside", "outside",
    "behind", "beyond", "like",
}
PARTICLE = {"up", "out", "off", "back", "down", "away", "on", "in"}
PREPS = {"of", "in", "on", "at", "to", "with", "from", "by", "into", "over", "under",
         "across", "around", "near", "between", "through", "about", "along", "during"}
DET = {"the", "a", "an", "its", "their", "our", "your", "his", "her", "this", "that",
       "these", "those", "some", "any", "every", "each", "another", "other", "both", "all"}
STARTER = {"this", "that", "it", "there", "these", "those", "now", "here", "they", "we",
           "you", "he", "she"}
BAD_END = {
    "a", "an", "the", "this", "that", "these", "those", "his", "her", "its", "their",
    "our", "your", "my", "and", "or", "but", "so", "yet", "nor", "of", "to", "in", "on",
    "at", "for", "with", "from", "by", "as", "if", "when", "while", "because", "than",
    "which", "who", "whom", "whose", "where", "is", "are", "was", "were", "be", "been",
    "being", "am", "has", "have", "had", "will", "would", "shall", "should", "can",
    "could", "may", "might", "must", "do", "does", "did", "not", "very", "more", "most",
}


def _w(tok):
    return tok.strip(".,;:—–!?").lower()


def _is_func(tok):
    """Function-word test. Only all-lowercase tokens count, so the proper noun
    'An' or 'Ping' is not mistaken for an article."""
    s = tok.strip(".,;:—–!?")
    return s.islower() and s in BAD_END


def _punct_clauses(text):
    parts = re.split(r"(?<=[,;:—–])\s+|(?<=[.!?])\s+(?=[A-Z])", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def _balanced(text, max_len=MAXLEN):
    words = text.split()
    if len(text) <= max_len or len(words) <= 1:
        return [text]
    k = max(2, math.ceil(len(text) / max_len))
    target = len(text) / k
    cuts = []
    for i in range(1, k):
        bi = next((wi for wi in range(len(words))
                   if len(" ".join(words[:wi + 1])) >= target * i), len(words) - 1)
        if bi not in cuts:
            cuts.append(bi)
    pieces, start = [], 0
    for bi in sorted(cuts) + [len(words) - 1]:
        bi = max(bi, start)
        pieces.append(" ".join(words[start:bi + 1]))
        start = bi + 1
    pieces = [p for p in pieces if p]
    while (len(pieces) > 1 and len(pieces[-1].split()) < MINWORDS
           and len(pieces[-2].split()) > MINWORDS):
        prev = pieces[-2].split()
        pieces[-2] = " ".join(prev[:-1])
        pieces[-1] = prev[-1] + " " + pieces[-1]
    return pieces


def _semantic_split(text, max_len=MAXLEN):
    words = text.split()
    if len(text) <= max_len or len(words) <= 1:
        return [text]

    cands = []
    for i in range(MINWORDS, len(words) - MINWORDS + 1):
        prev, nxt = words[i - 1], words[i]
        pl, nl = _w(prev), _w(nxt)
        particle_ok = pl in PARTICLE and nl in PREPS
        if _is_func(prev) and not particle_ok:          # page must not end on a function word
            continue
        if not particle_ok and nl not in SAFE_BEFORE and nl not in DET:
            continue                                   # only split at a phrase start
        if prev[:1].isupper() and nxt[:1].isupper() and nl not in SAFE_BEFORE and nl not in DET:
            continue                                   # keep proper nouns intact
        if len(prev) <= 4 and pl not in SAFE_BEFORE and len(nxt) >= 5 and nl not in BAD_END:
            continue                                   # keep adjective + noun together
        cands.append(i)

    if not cands:
        return _balanced(text, max_len) if len(text) > HARD_LEN else [text]

    ideal = len(text) / 2
    best = min(cands, key=lambda i: abs(len(" ".join(words[:i])) - ideal))
    left, right = " ".join(words[:best]), " ".join(words[best:])
    return _semantic_split(left, max_len) + _semantic_split(right, max_len)


def _merge_short(cls):
    out = []
    for c in cls:
        if out and len(c.split()) < MINWORDS:
            out[-1] = out[-1] + " " + c
        else:
            out.append(c)
    return out


def _fix_bad_ends(pieces):
    for i in range(len(pieces) - 1):
        w = pieces[i].split()
        while len(w) > MINWORDS and _is_func(w[-1]):
            moved = w.pop()
            pieces[i] = " ".join(w)
            pieces[i + 1] = moved + " " + pieces[i + 1]
    return pieces


def clauses(text, max_len=MAXLEN):
    """Split one narration line into caption pages."""
    cls = _merge_short(_punct_clauses(text))
    out = []
    for c in cls:
        out.extend([c] if len(c) <= max_len else _semantic_split(c, max_len))
    out = _fix_bad_ends(out)
    if len(out) > 1 and len(out[-1].split()) < MINWORDS:
        out = out[:-2] + _semantic_split(out[-2] + " " + out[-1], max_len)
    return out


def _clean(p):
    return p.rstrip(" ,;:—–").strip()


def cues_from_words(pieces, words, tail=0.12):
    """Time each page from real word timestamps.

    words: [{"w","s","e"}, ...] covering the same text.
    Proportional mapping is used because TTS and ASR token counts can differ
    slightly; each page still gets a real start/end from the audio.
    """
    if not words:
        return None
    total = sum(len(p.split()) for p in pieces) or 1
    n_w = len(words)
    cues, cum = [], 0
    for i, p in enumerate(pieces):
        i0 = min(round(cum * n_w / total), n_w - 1)
        cum += len(p.split())
        i1 = min(max(round(cum * n_w / total), i0 + 1), n_w)
        seg = words[i0:i1]
        s = seg[0]["s"]
        e = seg[-1]["e"] + tail
        if i1 < n_w:
            e = min(e, words[i1]["s"])          # never overlap the next page
        cues.append({"s": round(s, 2), "e": round(max(e, s + 0.4), 2), "t": _clean(p)})
    return cues


def make_cues(text, start, dur, max_len=MAXLEN):
    """Fallback timing when word timestamps are unavailable: split the
    duration proportionally to word count."""
    cls = clauses(text, max_len)
    if not cls:
        return []
    total = sum(len(c.split()) for c in cls) or 1
    t, cues = start, []
    for i, c in enumerate(cls):
        d = dur * len(c.split()) / total
        s = round(t, 2)
        e = round(start + dur, 2) if i == len(cls) - 1 else round(t + d, 2)
        cues.append({"s": s, "e": e, "t": _clean(c)})
        t += d
    return cues
