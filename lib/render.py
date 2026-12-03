# -*- coding: utf-8 -*-
"""Render a project from its plan.

Plan format (plan/edit_plan.json):
{
  "total": 93.0,
  "shots": [
    {"clip": 1, "in": 3.2, "dur": 6.5, "media": "/abs/path/clip.mp4",
     "focus": 0.5,            # optional, portrait only: 0=left 1=right
     "pan_to": 0.7}           # optional, slow horizontal drift
  ],
  "bgm": "/abs/path/bgm.mp3", # optional
  "bgm_start": 30.0,          # optional, skip a loud intro
  "vo": {"1": "/abs/path/p01.wav", ...},   # optional
  "vo_place": {"1": 0.35, ...},
  "vo_durs": {"1": 4.3, ...}
}

plan/subs.json:
[{"s": 0.35, "e": 3.4, "t": "First caption"}, ...]

Everything is optional except shots/total. Missing music or narration is a
supported state, not an error - the pipeline degrades instead of failing.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from .config import ensure_font, ensure_project, ffmpeg, ffprobe

FPS = 25
FADE_OUT = 1.2


def _run(cmd, cwd=None, quiet=True):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd)
    if r.returncode != 0:
        print("Command failed:", " ".join(str(c) for c in cmd)[:300], file=sys.stderr)
        print((r.stderr or r.stdout or "")[-2000:], file=sys.stderr)
        raise SystemExit(1)
    return r


def write_srt(cues, path):
    def ts(t):
        h, m = int(t // 3600), int(t % 3600 // 60)
        s, ms = int(t % 60), int(round((t - int(t)) * 1000))
        return "%02d:%02d:%02d,%03d" % (h, m, s, ms)

    with open(path, "w", encoding="utf-8") as f:
        for i, c in enumerate(cues, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, ts(c["s"]), ts(c["e"]), c["t"]))


def _dims(path):
    r = subprocess.run([ffprobe(), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        w, h = r.stdout.strip().split(",")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0


def render(project, width=None, landscape=True, crf=18, out=None,
           sub_pos=None, keep_segments=False, fade_in=False):
    paths = ensure_project(project)
    proj = paths["root"]
    plan = json.loads((paths["plan"] / "edit_plan.json").read_text(encoding="utf-8"))
    subs_path = paths["plan"] / "subs.json"
    subs = json.loads(subs_path.read_text(encoding="utf-8")) if subs_path.exists() else []

    shots = plan["shots"]
    total = float(plan["total"])
    n = len(shots)

    if width is None:
        width = 1920 if landscape else 1080
    out = Path(out) if out else paths["output"] / (
        "%s-%d.mp4" % ("landscape" if landscape else "vertical", width))

    # ---- 1) per-shot segments (content-addressed cache) -------------------
    segs = []
    for i, s in enumerate(shots):
        src = s.get("media")
        if not src or not Path(src).exists():
            raise SystemExit("Shot %s: media not found: %s" % (s.get("clip", i + 1), src))

        key = "%s|%s|%s|%s|%s|%s|%s|%s" % (
            src, s["in"], s["dur"], s.get("focus"), s.get("pan_to"),
            landscape, width, crf)
        h = hashlib.md5(key.encode("utf-8")).hexdigest()[:8]
        seg = paths["work"] / ("seg_%02d_%s.mp4" % (i, h))
        segs.append(seg)

        if seg.exists():
            continue

        # Fill the frame, then crop. Height is derived from the output width.
        oh = int(width * 9 / 16) if landscape else int(width * 16 / 9)
        crop = "crop=%d:%d" % (width, oh)

        # Portrait only: optional horizontal focus / slow pan.
        f0 = s.get("focus")
        if f0 is not None and not landscape:
            f0 = min(1.0, max(0.0, float(f0)))
            f1 = s.get("pan_to")
            if f1 is not None and abs(float(f1) - f0) > 0.02:
                expr = "(in_w-out_w)*(%.4f+(%.4f-%.4f)*min(t/%.3f\\,1))" % (
                    f0, float(f1), f0, max(0.1, float(s["dur"])))
                crop = "crop=%d:%d:x='%s':y=0" % (width, oh, expr)
            else:
                crop = "crop=%d:%d:x='(in_w-out_w)*%.4f':y=0" % (width, oh, f0)

        vf = ("fps=%d,scale=%d:%d:force_original_aspect_ratio=increase,"
              "%s,setsar=1,format=yuv420p" % (FPS, width, oh, crop))
        _run([ffmpeg(), "-v", "error", "-y", "-ss", str(s["in"]), "-i", src,
              "-t", str(s["dur"]), "-an", "-vf", vf,
              "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), str(seg)])
        print("  shot %d/%d -> %s (%.1fs)" % (i + 1, n, seg.name, s["dur"]))

    # ---- 2) hard-cut concat (+ optional fades) ----------------------------
    silent = paths["work"] / "silent.mp4"
    inputs = []
    for seg in segs:
        inputs += ["-i", str(seg)]
    chain = "".join("[%d:v]" % i for i in range(n)) + "concat=n=%d:v=1:a=0" % n
    fin = "fade=t=in:st=0:d=0.4," if fade_in else ""
    chain = "%s,format=yuv420p,%sfade=t=out:st=%.2f:d=%.2f[vout]" % (
        chain, fin, max(0.0, total - FADE_OUT), FADE_OUT)
    _run([ffmpeg(), "-v", "error", "-y"] + inputs +
         ["-filter_complex", chain, "-map", "[vout]", "-an",
          "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), str(silent)])
    print("  concat -> silent.mp4 (%.1fs)" % total)

    # ---- 3) audio graph ---------------------------------------------------
    bgm = plan.get("bgm")
    vo = plan.get("vo") or {}
    vo_place = plan.get("vo_place") or {}
    vo_ids = sorted(vo, key=lambda x: int(x))

    cmd = [ffmpeg(), "-v", "error", "-y", "-i", str(silent)]
    audio_parts = []
    idx = 1

    has_bgm = bool(bgm and Path(bgm).exists())
    if has_bgm:
        cmd += ["-i", bgm]
        bstart = float(plan.get("bgm_start", 0) or 0)
        audio_parts.append(
            "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            "volume=0.55,atrim=%.3f:%.3f,asetpts=N/SR/TB[bgm]" % (bstart, bstart + total))
        idx = 2

    vo_idx = []
    for vid in vo_ids:
        p = vo[vid]
        if not Path(p).exists():
            print("  warning: VO %s missing, skipped" % p, file=sys.stderr)
            continue
        cmd += ["-i", p]
        ms = int(float(vo_place.get(vid, 0)) * 1000)
        audio_parts.append(
            "[%d:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            "adelay=%d:all=1[vo%s]" % (idx, ms, vid))
        vo_idx.append(vid)
        idx += 1

    if vo_idx:
        audio_parts.append("".join("[vo%s]" % v for v in vo_idx) +
                           "amix=inputs=%d:normalize=0:duration=longest[voall]" % len(vo_idx))
        audio_parts.append("[voall]asplit=2[vos][vsc]")
        audio_parts.append("[vsc]apad,atrim=0:%.3f[vsc2]" % total)

    if has_bgm and vo_idx:
        # Duck the music under narration.
        audio_parts.append("[bgm][vsc2]sidechaincompress="
                           "threshold=0.015:ratio=8:attack=20:release=400[duck]")
        audio_parts.append("[duck][vos]amix=inputs=2:normalize=0:duration=longest,"
                           "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:%.3f,"
                           "afade=t=out:st=%.2f:d=1.5[outa]" % (total, max(0, total - 1.5)))
    elif has_bgm:
        audio_parts.append("[bgm]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:%.3f,"
                           "afade=t=out:st=%.2f:d=1.5[outa]" % (total, max(0, total - 1.5)))
    elif vo_idx:
        audio_parts.append("[voall]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:%.3f,"
                           "afade=t=out:st=%.2f:d=1.5[outa]" % (total, max(0, total - 1.5)))
    else:
        # No audio at all: generate silence so the file is still valid.
        cmd += ["-f", "lavfi", "-t", "%.3f" % total, "-i", "anullsrc=r=44100:cl=stereo"]
        audio_parts.append("[%d:a]atrim=0:%.3f[outa]" % (idx, total))

    # ---- 4) subtitles -----------------------------------------------------
    vparts = []
    if subs:
        srt = paths["work"] / "subs.srt"
        write_srt(subs, srt)
        vparts = _drawtext_chain(proj, paths, subs, landscape, sub_pos)

    filt = ";".join(audio_parts)
    if vparts:
        filt += ";[0:v]" + ",".join(vparts) + ",null[vout]"
    else:
        filt += ";[0:v]null[vout]"

    cmd += ["-filter_complex", filt, "-map", "[vout]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "fast", "-crf", str(crf),
            "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % total,
            "-movflags", "+faststart", str(out)]
    _run(cmd, cwd=str(proj))
    print("done -> %s" % out)
    w, h = _dims(out)
    print("  %dx%d  %.1fs" % (w, h, total))
    return str(out)


def _drawtext_chain(proj, paths, subs, landscape, sub_pos):
    """Build per-cue drawtext filters.

    Font is passed as a path relative to the project dir: some ffmpeg builds
    on Windows fail to parse a drive-letter colon inside a filter argument.
    """
    from PIL import ImageFont

    font = ensure_font(paths)
    font_rel = os.path.relpath(font, proj).replace("\\", "/")

    # Measure against the real output size, not the requested width.
    from .config import ffprobe as _ffprobe
    silent = paths["work"] / "silent.mp4"
    r = subprocess.run([_ffprobe(), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=p=0", str(silent)],
                       capture_output=True, text=True)
    try:
        wv, hv = [int(x) for x in r.stdout.strip().split(",")[:2]]
    except Exception:
        wv, hv = 1920, 1080

    if landscape:
        fs = max(17, int(wv * 0.042))
        max_w = int(wv * 0.86)
        pos = 0.88 if sub_pos is None else sub_pos
    else:
        fs = max(24, int(wv * 0.062))
        max_w = int(wv * 0.90)
        pos = 0.72 if sub_pos is None else sub_pos

    border = max(2, fs // 10)
    bottom = int(hv * pos)
    gap = max(6, fs // 5)
    pil = ImageFont.truetype(str(font), fs)

    parts = []
    for cue in subs:
        words = cue["t"].split(" ")
        lines, cur = [], ""
        for w in words:
            cand = (cur + " " + w).strip()
            if not cur or pil.getlength(cand) <= max_w:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)

        n = len(lines)
        for li, line in enumerate(lines):
            p = n - 1 - li                       # 0 = bottom line
            y = bottom - fs - p * (fs + gap)
            txt = (line.replace("\\", "\\\\").replace(":", "\\:")
                       .replace(",", "\\,").replace("'", "’").replace("%", "%%"))
            parts.append(
                "drawtext=fontfile=%s:text='%s':fontsize=%d:fontcolor=white:"
                "borderw=%d:bordercolor=black:shadowx=2:shadowy=2:"
                "shadowcolor=black@0.6:x=(w-text_w)/2:y=%d:enable='between(t,%f,%f)'"
                % (font_rel, txt, fs, border, y, cue["s"], cue["e"]))
    return parts


def verify(path):
    """Structural checks that catch silent output mistakes."""
    path = Path(path)
    if not path.exists():
        return {"ok": False, "error": "missing"}
    r = subprocess.run([ffprobe(), "-v", "error",
                        "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        d = json.loads(r.stdout or "{}")
    except Exception:
        return {"ok": False, "error": "unreadable"}

    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    dur = float(d.get("format", {}).get("duration", 0) or 0)
    ok = bool(w and h and a) and dur > 0
    return {"ok": ok, "width": w, "height": h, "duration": round(dur, 2),
            "audio": a is not None}
