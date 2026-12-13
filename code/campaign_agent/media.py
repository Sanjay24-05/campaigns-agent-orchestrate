"""Media descriptions (SPEC §6). One cached JSON per media file in code/media_desc/.

Images are sent as-is; videos as keyframes at video_segment_metrics boundaries (ffmpeg), each labelled with its
timestamp from the start of the original video. Batched several assets per Gemini request (native API, JSON out)
because the free tier allows ~20 requests/day (decision 2026-12-13 MEDIA). Visible text is verbatim with a
vertical position so spatial clearance rules (e.g. "top 76% of the height") can be evaluated in code.

Run: python -m campaign_agent.media [--max-requests N]   (from code/)
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import CODE_DIR, load_keys
from .data import Dataset
from .llm import QUOTA, UA

OUT = CODE_DIR / "media_desc"
TRACE = CODE_DIR / "evaluation" / "traces" / "_media.jsonl"
MODEL = "gemini-4-hydrogen"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

PROMPT = """Describe each marketing creative below for an ad-review tool. Items are labelled ITEM <id>.
For video keyframes, the label includes the timestamp from the start of the video; describe each video as one item
with per-frame notes. Return JSON: {"items":[{"id":"<id>","summary":"<one sentence of what a viewer sees>",
"visible_text":[{"text":"<verbatim>","region":"top|middle|bottom","y_pct":[<start 0-100>,<end 0-100>],"at":"<mm:ss or null>"}],
"objects":["..."],"people":"<who, or none>","background":"...","product_shown":"...","address_or_place_names":["verbatim"],
"cta_shown":"<verbatim on-image CTA or null>","frames":[{"at":"mm:ss","scene":"..."}]}]}
Copy text exactly as it appears. Do not guess hidden text."""


def split_paths(media_path: str | None) -> list[str]:
    """Some ads list several assets in media_path, one per line."""
    return [x.strip() for x in (media_path or "").splitlines() if x.strip()]


def out_path(media_path: str) -> Path:
    return OUT / (media_path.replace("/", "__") + ".json")


def ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def keyframes(ds: Dataset, ad_ids: list[str], video: Path, tmp: Path) -> list[tuple[str, bytes]]:
    starts = {0}
    for d in ds.tables["delivery_report"]:
        if d["ad_id"] in ad_ids:
            for sg in ds.segments_by_delivery.get(d["delivery_id"], []):
                starts.add(sg["segment_start_ms"])
    frames = []
    for ms in sorted(starts)[:6]:
        f = tmp / f"{video.stem}_{ms}.jpg"
        subprocess.run([ffmpeg(), "-loglevel", "error", "-y", "-ss", f"{ms / 1000:.3f}", "-i", str(video),
                        "-frames:v", "1", "-vf", "scale=480:-2", str(f)], check=False)
        if f.exists():
            s = ms // 1000
            frames.append((f"{s // 60:02d}:{s % 60:02d}", f.read_bytes()))
    return frames


def gemini(parts: list[dict]) -> tuple[dict, int, int, int]:
    key = load_keys().get("gemini_api_key")
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                                 "maxOutputTokens": 8192}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": UA, "x-goog-api-key": key})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        resp = json.loads(r.read())
    lat = int((time.time() - t0) * 1000)
    text = resp["candidates"][0]["content"]["parts"][0]["text"]
    u = resp.get("usageMetadata", {})
    return json.loads(text), int(u.get("promptTokenCount", 0)), int(u.get("candidatesTokenCount", 0)), lat


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-requests", type=int, default=17)
    ap.add_argument("--images-per-call", type=int, default=6)
    ap.add_argument("--videos-per-call", type=int, default=5)
    ap.add_argument("--full-quota", action="store_true", help="use the provider's daily request limit without the safety margin")
    a = ap.parse_args()
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    OUT.mkdir(exist_ok=True)
    by_media: dict[str, list[str]] = {}
    for ad in ds.ads.values():
        for mp in split_paths(ad["media_path"]):
            by_media.setdefault(mp, []).append(ad["ad_id"])
    todo = [m for m in sorted(by_media) if not out_path(m).exists()]
    imgs = [m for m in todo if m.lower().endswith((".jpg", ".jpeg", ".png"))]
    vids = [m for m in todo if m.lower().endswith(".mp4")]
    # Priority: videos behind clearance cases, then credited-edit / A-B / peer-benchmark cases.
    prio_ads: dict[str, int] = {}
    try:
        clear = json.loads((CODE_DIR / "cache" / "clearance.json").read_text(encoding="utf-8"))
        for c in clear.values():
            for ad in c.get("ads", {}):
                prio_ads[ad] = 0
        slots = json.loads((CODE_DIR / "cache" / "slots.json").read_text(encoding="utf-8"))
        for cid, sl in slots.items():
            if sl.get("_family") in ("credited_edit_ab", "ab_report_review", "peer_benchmark", "split_draft_test"):
                for s_ in ds.scopes_by_case.get(cid, []):
                    for d in ds.deliveries_by_scope.get(s_["scope_id"], []):
                        prio_ads.setdefault(d["ad_id"], 1)
    except (OSError, ValueError):
        pass
    vids.sort(key=lambda m: (min((prio_ads.get(ad, 2) for ad in by_media[m]), default=2), m))
    batches = [imgs[i:i + a.images_per_call] for i in range(0, len(imgs), a.images_per_call)]
    if ffmpeg():
        batches += [vids[i:i + a.videos_per_call] for i in range(0, len(vids), a.videos_per_call)]
    done = 0
    with tempfile.TemporaryDirectory() as td:
        for batch in batches[:a.max_requests]:
            from .llm import LIMITS
            used = QUOTA._bucket("gemini", MODEL)["requests"]
            if (used >= LIMITS[("gemini", MODEL)]["rpd"]) if a.full_quota else not QUOTA.allows("gemini", MODEL, 20000):
                print("gemini daily quota guard reached", file=sys.stderr)
                break
            QUOTA.pace("gemini", MODEL, 20000)
            parts = [{"text": PROMPT}]
            for m in batch:
                f = CODE_DIR.parent / "dataset" / m
                if m.endswith(".mp4"):
                    for at, b in keyframes(ds, by_media[m], f, Path(td)):
                        parts += [{"text": f"ITEM {m} keyframe at {at}"},
                                  {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}}]
                else:
                    parts += [{"text": f"ITEM {m}"},
                              {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(f.read_bytes()).decode()}}]
            data = None
            for attempt in range(4):
                try:
                    data, tin, tout, lat = gemini(parts)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (500, 502, 503, 504):  # overloaded: retry with backoff
                        print(f"HTTP {e.code} (attempt {attempt + 1}); backing off", file=sys.stderr)
                        time.sleep(30 * (attempt + 1))
                        continue
                    QUOTA.record("gemini", MODEL, 0)  # reached the API and was refused: counts
                    print(f"batch failed: HTTP {e.code}: {e.read()[:200]!r}", file=sys.stderr)
                    break
                except json.JSONDecodeError as e:  # reached the API, malformed/truncated JSON: counts, retry once
                    QUOTA.record("gemini", MODEL, 0)
                    print(f"bad JSON from model (attempt {attempt + 1}): {str(e)[:100]}", file=sys.stderr)
                    if attempt >= 1:
                        break
                except Exception as e:  # noqa: BLE001  (DNS/network: request never reached the API)
                    print(f"network error (attempt {attempt + 1}): {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
                    time.sleep(5)
            if data is None:
                continue
            QUOTA.record("gemini", MODEL, tin + tout)
            items = {it.get("id", "").split(" keyframe")[0]: it for it in data.get("items", [])}
            for m in batch:
                it = items.get(m)
                if it:
                    it["media_path"] = m
                    it["ad_ids"] = by_media[m]
                    it["source"] = {"provider": "gemini", "model": MODEL, "batch": batch}
                    out_path(m).write_text(json.dumps(it, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
                    done += 1
            TRACE.parent.mkdir(parents=True, exist_ok=True)
            with open(TRACE, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"step": "media", "provider": "gemini", "model": MODEL, "assets": batch,
                                     "described": [m for m in batch if m in items], "tokens_in": tin,
                                     "tokens_out": tout, "latency_ms": lat,
                                     "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
            print(f"described {done}/{len(todo)} ({tin}/{tout} tokens, {lat} ms)", file=sys.stderr, flush=True)
    print(json.dumps({"described": done, "remaining": len(todo) - done}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
