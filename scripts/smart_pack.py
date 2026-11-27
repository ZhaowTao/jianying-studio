#!/usr/bin/env python3
"""本地版智能包装：从字幕里挑重点句，配花字动画与音效建议。

官方智能包装靠 Agent 理解语义。这里用可解释的打分规则近似：
数字、疑问、否定、长度、关键词命中加分，语气词与口水话减分。
输出既有人看的榜单，也有 plan_builder 能直接执行的片段。

用法：
    python scripts/smart_pack.py --srt demo.srt --top 5 --keywords 星布谷地,公测
    python scripts/smart_pack.py --srt demo.srt --out work/pack.json
"""
import argparse
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

FILLER = ["嗯", "啊", "呃", "那个", "就是说", "然后呢", "反正", "你知道吗"]
QUESTION = ["为什么", "怎么", "如何", "是否", "能不能", "吗", "?", "？"]
NEGATION = ["不", "没", "别", "避免", "千万别", "注意"]
STOPWORDS = set("的了是在我们你们他们这个那个一下就有和与也很都还你他她它把被让给对从到说着过个些啥")

TIME_LINE = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{3})")


def parse_srt(path):
    with open(os.path.expanduser(path), encoding="utf-8", errors="replace") as f:
        raw = f.read()
    cues = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [x.strip() for x in block.splitlines() if x.strip()]
        if not lines:
            continue
        idx = 0
        if lines[0].isdigit():
            idx = 1
        if idx >= len(lines):
            continue
        m = TIME_LINE.search(lines[idx])
        if not m:
            continue
        text = " ".join(lines[idx + 1:]).strip()
        if not text:
            continue
        start = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
        end = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000
        cues.append({"text": text, "start": round(start, 2), "end": round(end, 2)})
    return cues


def load_ids(name):
    path = os.path.join(DATA, name)
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = next(csv.reader([line]))
            if parts and parts[0].lower() in ("identifier", "effect_id"):
                continue
            if len(parts) >= 2 and parts[0]:
                rows.append(parts[0])
    return rows


def extract_keyword(text, keywords):
    for kw in keywords:
        if kw and kw in text:
            return kw
    cleaned = text
    for f in FILLER:
        cleaned = cleaned.replace(f, "")
    cleaned = re.sub(r"[\s，。！？、,.!?：:；;]+", "", cleaned)
    cleaned = "".join(ch for ch in cleaned if ch not in STOPWORDS)
    return cleaned[:8] if cleaned else text[:8]


def score_cue(text, keywords):
    reasons, score = [], 0.0
    if any(q in text for q in QUESTION):
        score += 0.9
        reasons.append("疑问句，容易钩住注意力")
    if re.search(r"\d", text):
        score += 0.7
        reasons.append("含具体数字")
    if any(n in text for n in NEGATION):
        score += 0.6
        reasons.append("含否定或警示")
    hit = [k for k in keywords if k and k in text]
    if hit:
        score += 1.2
        reasons.append("命中关键词：" + "、".join(hit))
    core = "".join(ch for ch in text if ch not in STOPWORDS)
    if 8 <= len(core) <= 24:
        score += 0.5
        reasons.append("长度适中，适合上花字")
    filler_count = sum(text.count(f) for f in FILLER)
    if filler_count >= 2:
        score -= 0.9
        reasons.append("语气词偏多")
    if len(text) < 5:
        score -= 0.5
    return round(score, 2), reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--srt", required=True)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--project", default="PackOverlay")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    cues = parse_srt(args.srt)
    if not cues:
        print("没有解析到字幕，检查 SRT 格式", file=sys.stderr)
        return 1

    scored = []
    for i, cue in enumerate(cues):
        s, reasons = score_cue(cue["text"], keywords)
        scored.append({**cue, "index": i, "score": s, "reasons": reasons})

    picked, used = [], set()
    for item in sorted(scored, key=lambda x: x["score"], reverse=True):
        if item["score"] <= 0:
            continue
        if item["index"] in used or item["index"] - 1 in used or item["index"] + 1 in used:
            continue
        picked.append(item)
        used.add(item["index"])
        if len(picked) >= args.top:
            break

    anims = load_ids("text_animations.csv")
    sounds = load_ids("cloud_sound_effects.csv")

    highlights, clips, sound_list = [], [], []
    for n, item in enumerate(picked):
        kw = extract_keyword(item["text"], keywords)
        anim = anims[n % len(anims)] if anims else None
        sound = sounds[n % len(sounds)] if sounds else None
        highlights.append({
            "time": f"{item['start']}s -> {item['end']}s",
            "text": item["text"],
            "keyword": kw,
            "score": item["score"],
            "reasons": item["reasons"],
            "anim": anim,
        })
        clips.append({
            "text": kw,
            "at": f"{item['start']}s",
            "duration": f"{max(1.0, round(item['end'] - item['start'], 2))}s",
            "anim_in": anim,
        })
        if sound:
            sound_list.append({"at": f"{item['start']}s", "effect_id": sound})

    clips.sort(key=lambda c: float(c["at"].rstrip("s")))
    sound_list.sort(key=lambda s: float(s["at"].rstrip("s")))

    result = {
        "source": args.srt,
        "cue_count": len(cues),
        "highlights": highlights,
        "plan_fragment": {
            "plan_version": "0.1",
            "project": {"name": args.project},
            "tracks": [{"type": "text", "name": "PackTrack", "clips": clips}],
        },
        "sound_suggestions": sound_list,
        "note": "花字已生成可执行片段，音效只给建议，需在剪映素材库确认后再加。",
    }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        path = os.path.expanduser(args.out)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"已写入 {path}")
        for h in highlights:
            print(f"  [{h['score']}] {h['time']}  {h['text'][:30]}  ->  {h['keyword']}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
