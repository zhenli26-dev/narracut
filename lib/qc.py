# -*- coding: utf-8 -*-
"""Post-render visual check: one frame per shot, tiled into a single sheet.

This is the step that catches what specs cannot: wrong clip content,
burned-in watermarks, faces, black frames, duplicated shots.
"""
import json
import subprocess
from pathlib import Path

from .config import ffmpeg


def shot_sheet(project, video=None, out=None, cols=4):
    proj = Path(project)
    plan = json.loads((proj / "plan" / "edit_plan.json").read_text(encoding="utf-8"))

    if video is None:
        candidates = sorted((proj / "output").glob("*.mp4"))
        if not candidates:
            raise SystemExit("No rendered video in %s/output" % proj)
        video = candidates[-1]
    video = Path(video)

    tmp = proj / "_qc"
    tmp.mkdir(parents=True, exist_ok=True)

    # Tile canvas follows the output orientation, otherwise every frame is
    # letterboxed into a tall box and the sheet is mostly black.
    from .config import ffprobe
    r = subprocess.run([ffprobe(), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    try:
        vw, vh = [int(x) for x in r.stdout.strip().split(",")[:2]]
    except Exception:
        vw, vh = 1920, 1080
    tw, th = (360, 202) if vw >= vh else (202, 360)

    frames = []
    for sh in plan["shots"]:
        t = sh["at"] + sh["dur"] * 0.5
        jpg = tmp / ("q%03d.jpg" % sh["clip"])
        r = subprocess.run(
            [ffmpeg(), "-y", "-loglevel", "error", "-ss", "%.3f" % t, "-i", str(video),
             "-frames:v", "1",
             "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease,"
                    "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (tw, th, tw, th),
             "-q:v", "5", str(jpg)], capture_output=True)
        if r.returncode == 0 and jpg.exists():
            frames.append(jpg)

    if not frames:
        raise SystemExit("No frames extracted.")

    from PIL import Image

    ims = [Image.open(f) for f in frames]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w, rows * h), "black")
    for i, im in enumerate(ims):
        canvas.paste(im, ((i % cols) * w, (i // cols) * h))

    out_path = Path(out) if out else proj / "review" / "qc.jpg"
    if not out_path.is_absolute():
        out_path = proj / out_path          # relative paths resolve inside the project
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=85)

    lines = ["%s" % out_path, "%2s %7s %6s  %s" % ("#", "start", "dur", "source")]
    for sh in plan["shots"]:
        lines.append("%2d %7.1f %6.1f  %s" % (
            sh["clip"], sh["at"], sh["dur"], Path(sh["media"]).name))
    return "\n".join(lines)
