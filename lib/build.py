# -*- coding: utf-8 -*-
"""Build a render plan from a human-authored spec.

spec.json (authored by you / the agent):
{
  "title": "Optional working title",
  "bgm": "/path/music.mp3",              # optional
  "bgm_start": 20.0,                     # optional
  "tail": 2.5,                           # seconds of breathing room at the end
  "voice": "en-US-ChristopherNeural",    # optional, TTS voice
  "shots": [
    {"key": "clip-stem-in-cand.json", "vo": 1, "in": 3.0, "dur": 7.0},
    {"key": "another-clip", "vo": 2}     # in/dur auto-computed
  ],
  "vo":      {"1": "The line you hear.", "2": "..."},
  "tts":     {"4": "respell-ing for TTS only"},   # optional
  "vo_files": {"5": "/path/to/p05.wav"}           # optional, bypass TTS
}

`shots[].vo` may be null for silent B-roll.

Outputs: plan/edit_plan.json + plan/subs.json
"""
import json
import subprocess
from pathlib import Path

from . import align, tts
from .config import ensure_project, ffprobe
from .subs import clauses, cues_from_words, make_cues


def _duration(path) -> float:
    r = subprocess.run([ffprobe(), "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def build(project):
    paths = ensure_project(project)
    proj = paths["root"]
    spec_path = proj / "spec.json"
    if not spec_path.exists():
        raise SystemExit("No spec.json in %s" % proj)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    cand_path = proj / "cand.json"
    cand = json.loads(cand_path.read_text(encoding="utf-8")) if cand_path.exists() else {}

    VO = spec.get("vo") or {}
    TTS = spec.get("tts") or {}
    VO_FILES = spec.get("vo_files") or {}
    voice = spec.get("voice", "en-US-ChristopherNeural")

    missing = [s["key"] for s in spec["shots"] if s["key"] not in cand]
    if missing:
        raise SystemExit("Unknown clip key(s): %s\nRun `narracut survey` or check cand.json."
                         % ", ".join(missing))

    # ---- 1) narration audio + word timings --------------------------------
    vo_dur, vo_words, vo_path = {}, {}, {}
    for k in sorted(VO, key=lambda x: int(x)):
        text = TTS.get(k, VO[k])
        wav = Path(VO_FILES[k]) if k in VO_FILES else paths["plan"] / ("p%02d.wav" % int(k))

        if not wav.exists():
            if not tts.available():
                raise SystemExit(
                    "Narration for line %s is missing and edge-tts is not installed.\n"
                    "  Either: pip install edge-tts\n"
                    "  Or:     add spec.vo_files[\"%s\"] pointing at your own WAV." % (k, k))
            if not tts.synth(text, wav, voice):
                raise SystemExit("TTS failed for line %s" % k)

        d = _duration(wav)
        if d <= 0:
            raise SystemExit("Unreadable narration file: %s" % wav)
        vo_path[k] = str(wav)
        vo_dur[k] = round(d, 2)

        words = align.words_of(str(wav))
        vo_words[k] = words
        print("  line %-3s %5.2fs  %s" % (
            k, d, "word timing" if words else "proportional (no ASR)"))

    # ---- 2) shot durations ------------------------------------------------
    clips, at = [], 0.0
    for s in spec["shots"]:
        src = cand[s["key"]]
        src_dur = float(src["duration"])
        e0 = max(1.0, src_dur - 0.3)
        avail = e0 - 0.5

        vo_key = s.get("vo")
        if vo_key is None:
            d = float(s.get("dur") or 4.0)
        else:
            vo_key = str(vo_key)
            d = float(s.get("dur") or 0)
            if not d:
                d = vo_dur[vo_key] + 1.7
            d = max(min(d, 7.0), 3.0)
        d = max(min(d, avail, 12.0), 1.2)

        inat = s.get("in")
        inat = (e0 - d) * 0.4 if inat is None else float(inat)
        if inat + d > e0:
            print("  warning: shot %s starts past the clip end; clamped" % s["key"])
        inat = max(0.0, min(inat, e0 - d))

        clips.append({"at": at, "in": inat, "dur": d,
                      "vo": vo_key, "fname": src["path"], "avail": avail})
        at += d

    # ---- 3) place narration ----------------------------------------------
    def place_all():
        place, prev = {}, -9e9
        for c in clips:
            k = c["vo"]
            if k is None:
                continue
            st = max(c["at"] + 0.35, prev + 0.7)
            place[k] = round(st, 2)
            prev = st + vo_dur[k]
        return place

    place = place_all()
    tail = float(spec.get("tail", 2.0))

    # Extend the last shot if the final line runs past the end.
    for _ in range(5):
        total = round(sum(c["dur"] for c in clips), 2)
        last = clips[-1]
        if last["vo"] is None:
            break
        need = place[last["vo"]] + vo_dur[last["vo"]] + tail - total
        if need > 0.05 and last["avail"] - last["dur"] >= need:
            last["dur"] = round(min(last["dur"] + need, last["avail"]), 2)
            place = place_all()
        else:
            break
    total = round(sum(c["dur"] for c in clips), 2)

    # ---- 4) subtitles -----------------------------------------------------
    subs = []
    for k in sorted(place, key=place.get):
        text = VO[k]
        pieces = clauses(text)
        cues = cues_from_words(pieces, vo_words.get(k))
        if cues is None:
            cues = make_cues(text, place[k], vo_dur[k])
        else:
            for c in cues:
                c["s"] = round(c["s"] + place[k], 2)
                c["e"] = round(c["e"] + place[k], 2)
        subs.extend(cues)

    # ---- 5) write ---------------------------------------------------------
    plan = {
        "total": total,
        "n_shots": len(clips),
        "shots": [{"clip": i + 1, "in": round(c["in"], 2), "dur": round(c["dur"], 2),
                   "at": round(c["at"], 2), "media": c["fname"], "vo": c["vo"]}
                  for i, c in enumerate(clips)],
        "bgm": spec.get("bgm"),
        "vo": vo_path,
        "vo_place": {k: v for k, v in place.items()},
        "vo_durs": vo_dur,
        "vo_text": VO,
    }
    if spec.get("bgm_start"):
        plan["bgm_start"] = float(spec["bgm_start"])

    (paths["plan"] / "edit_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    (paths["plan"] / "subs.json").write_text(
        json.dumps(subs, ensure_ascii=False, indent=1), encoding="utf-8")

    over = [k for k in place if place[k] + vo_dur[k] > total - 0.1]
    if over:
        print("  warning: narration runs past the end for line(s) %s" % over)
    print("plan: %d shots, %.1fs, %d captions" % (len(clips), total, len(subs)))
    return plan
