"""On-screen text of every video by OCR (decision OCR, 2026-12-13). Local CPU, no quota.

Frames: one per second plus every video_segment_metrics boundary. Each line of text is kept verbatim with its
timestamp and vertical position, deduplicated across frames (first and last time seen). One cached JSON per video
in code/media_ocr/; writer.media_desc merges it with the VLM description, tagging each line source=ocr|vlm, so the
clearance quote check can match text from either.

Run: python -m campaign_agent.ocr   (from code/; needs ffmpeg and `pip install rapidocr-onnxruntime`)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .config import CODE_DIR
from .data import Dataset
from .media import ffmpeg, split_paths

OUT = CODE_DIR / "media_ocr"
TRACE = CODE_DIR / "evaluation" / "traces" / "_media.jsonl"
MIN_SCORE = 0.6


def out_path(media_path: str) -> Path:
    return OUT / (media_path.replace("/", "__") + ".json")


def mmss(ms: int) -> str:
    s = ms // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def frame_times(ds: Dataset, ad_ids: list[str], video: Path) -> list[int]:
    probe = str(Path(ffmpeg()).with_name(Path(ffmpeg()).name.replace("ffmpeg", "ffprobe")))
    dur = subprocess.run([probe,
                          "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True).stdout.strip()
    total = int(float(dur) * 1000) if dur else 0
    ts = set(range(0, max(total, 1), 1000))
    for d in ds.tables["delivery_report"]:
        if d["ad_id"] in ad_ids:
            for sg in ds.segments_by_delivery.get(d["delivery_id"], []):
                if sg["segment_start_ms"] < total or not total:
                    ts.add(int(sg["segment_start_ms"]))
    return sorted(ts)


def main() -> int:
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR()
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    OUT.mkdir(exist_ok=True)
    by_media: dict[str, list[str]] = {}
    for ad in ds.ads.values():
        for mp in split_paths(ad["media_path"]):
            by_media.setdefault(mp, []).append(ad["ad_id"])
    from .media import out_path as vlm_path
    vids = [m for m in sorted(by_media) if m.lower().endswith(".mp4") and not out_path(m).exists()]
    vids.sort(key=lambda m: (vlm_path(m).exists(), m))  # videos without a VLM description first
    if "--reverse" in sys.argv:  # a second process can work from the other end
        vids.reverse()
    with tempfile.TemporaryDirectory() as td:
        for k, m in enumerate(vids):
            if out_path(m).exists():  # done by another process meanwhile
                continue
            t0 = time.time()
            video = CODE_DIR.parent / "dataset" / m
            frames = []
            for ms in frame_times(ds, by_media[m], video):
                f = Path(td) / f"f_{ms}.jpg"
                subprocess.run([ffmpeg(), "-loglevel", "error", "-y", "-ss", f"{ms / 1000:.3f}", "-i", str(video),
                                "-frames:v", "1", "-vf", "scale=960:-2", str(f)], check=False)
                if not f.exists():
                    continue
                import cv2
                h = cv2.imread(str(f)).shape[0]
                res, _ = engine(str(f))
                lines = []
                for box, text, score in res or []:
                    if float(score) < MIN_SCORE or not text.strip():
                        continue
                    ys = [p[1] for p in box]
                    lines.append({"text": text.strip(), "score": round(float(score), 3),
                                  "y_pct": [round(100 * min(ys) / h), round(100 * max(ys) / h)]})
                frames.append({"at": mmss(ms), "t_ms": ms, "text": lines})
                f.unlink()
            seen: dict[str, dict] = {}
            for fr in frames:
                for ln in fr["text"]:
                    key = re.sub(r"\s+", " ", ln["text"].lower())
                    if key not in seen:
                        seen[key] = {"text": ln["text"], "at": fr["at"], "last_at": fr["at"], "y_pct": ln["y_pct"],
                                     "source": "ocr"}
                    else:
                        seen[key]["last_at"] = fr["at"]
            doc = {"media_path": m, "ad_ids": by_media[m], "source": "ocr",
                   "engine": "rapidocr-onnxruntime", "min_score": MIN_SCORE,
                   "visible_text": list(seen.values()), "frames": frames}
            out_path(m).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
            with open(TRACE, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"step": "ocr", "engine": "rapidocr-onnxruntime", "asset": m,
                                     "frames": len(frames), "lines": len(seen),
                                     "latency_ms": int((time.time() - t0) * 1000),
                                     "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
            print(f"{k + 1}/{len(vids)} {m}: {len(frames)} frames, {len(seen)} lines, {time.time() - t0:.0f}s",
                  file=sys.stderr, flush=True)
    print(json.dumps({"videos": len(vids)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
