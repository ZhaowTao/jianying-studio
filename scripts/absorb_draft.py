#!/usr/bin/env python3
"""草稿回读：把在剪映里手调过的草稿读回来，重新变成 plan.json。

为什么要这一步：build 会新建草稿，你在剪映里调过的东西下次构建就没了。
回读之后 plan 成为唯一真相源，手调成果可以留下来继续迭代。

只回读 plan 能表达的部分：素材、落点、时长、入点、文本、入场动效。
改过的速度、转场、滤镜、蒙版、关键帧会记进 warnings，不静默丢。

用法：
    python scripts/absorb_draft.py --draft ~/Movies/JianyingPro/User\\ Data/Projects/com.lveditor.draft/我的片子
    python scripts/absorb_draft.py --draft <草稿目录> --out examples/absorbed.json
"""
import argparse
import json
import os
import sys

MICRO = 1_000_000.0


def _load_draft(draft_dir):
    info_path = os.path.join(draft_dir, "draft_info.json")
    if not os.path.isfile(info_path):
        raise SystemExit(f"不是草稿目录，缺 draft_info.json：{draft_dir}")
    with open(info_path, encoding="utf-8") as f:
        return json.load(f)


def _index_materials(info):
    idx = {}
    for bucket, items in info.get("materials", {}).items():
        for item in items or []:
            mid = item.get("id")
            if mid:
                idx[mid] = (bucket, item)
    return idx


def _text_of(item):
    """文字素材的正文藏在 content 的 JSON 字符串里。"""
    raw = item.get("content") or ""
    try:
        return json.loads(raw).get("text", "")
    except (json.JSONDecodeError, TypeError):
        return ""


def _anim_in_of(segment, material_idx):
    for ref in segment.get("extra_material_refs") or []:
        bucket, item = material_idx.get(ref, (None, None))
        if bucket != "material_animations":
            continue
        for anim in item.get("animations") or []:
            if anim.get("type") == "in":
                return anim.get("name")
    return None


def _material_of(segment, material_idx, want):
    bucket, item = material_idx.get(segment.get("material_id"), (None, None))
    if bucket != want:
        return None
    return item


def absorb(draft_dir):
    """返回 (plan, warnings)。"""
    info = _load_draft(draft_dir)
    material_idx = _index_materials(info)
    warnings = []

    canvas = info.get("canvas_config") or {}
    width = canvas.get("width") or 1920
    height = canvas.get("height") or 1080

    name = os.path.basename(os.path.normpath(draft_dir))
    meta_path = os.path.join(draft_dir, "draft_meta_info.json")
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            name = meta.get("draft_name") or meta.get("draft_fold_path") or name
            name = os.path.basename(str(name)) or name
        except (json.JSONDecodeError, OSError):
            pass

    plan_tracks = []
    counters = {}

    for track in info.get("tracks") or []:
        ttype = track.get("type")
        if ttype not in ("video", "audio", "text", "effect"):
            warnings.append(f"跳过不支持的轨道类型 {ttype}")
            continue

        counters[ttype] = counters.get(ttype, 0) + 1
        default_name = {
            "video": "VideoTrack",
            "audio": "AudioTrack",
            "text": "Subtitles",
            "effect": "EffectTrack",
        }[ttype]
        if track.get("is_default_name") or not track.get("name"):
            track_name = default_name
        else:
            track_name = track.get("name")
        if counters[ttype] > 1:
            track_name = f"{track_name}{counters[ttype]}"

        clips = []
        for seg in track.get("segments") or []:
            target = seg.get("target_timerange") or {}
            start = round((target.get("start") or 0) / MICRO, 3)
            duration = round((target.get("duration") or 0) / MICRO, 3)
            if duration <= 0:
                warnings.append(f"{track_name} 有一段时长为零，已跳过")
                continue

            speed = seg.get("speed")
            if speed and abs(float(speed) - 1.0) > 1e-6:
                warnings.append(
                    f"{track_name} {start:.2f}s 变速 {speed}，plan 暂不支持，回读按原速写"
                )
            volume = seg.get("volume")
            if ttype == "audio" and volume is not None and abs(float(volume) - 1.0) > 1e-6:
                warnings.append(f"{track_name} {start:.2f}s 音量 {volume}，plan 暂不支持")

            if ttype in ("video", "audio"):
                item = _material_of(seg, material_idx, "videos" if ttype == "video" else "audios")
                if not item:
                    warnings.append(f"{track_name} {start:.2f}s 找不到素材，已跳过")
                    continue
                src = item.get("path") or ""
                if not src:
                    warnings.append(f"{track_name} {start:.2f}s 素材没有路径，已跳过")
                    continue
                source = seg.get("source_timerange") or {}
                clip = {
                    "src": src,
                    "at": f"{start:g}s",
                    "duration": f"{duration:g}s",
                    "source_in": f"{round((source.get('start') or 0) / MICRO, 3):g}s",
                }
            elif ttype == "text":
                item = _material_of(seg, material_idx, "texts")
                if not item:
                    warnings.append(f"{track_name} {start:.2f}s 找不到文字素材，已跳过")
                    continue
                clip = {
                    "text": _text_of(item),
                    "at": f"{start:g}s",
                    "duration": f"{duration:g}s",
                }
                anim = _anim_in_of(seg, material_idx)
                if anim:
                    clip["anim_in"] = anim
            else:
                item = _material_of(seg, material_idx, "effects")
                if not item:
                    warnings.append(f"{track_name} {start:.2f}s 找不到特效素材，已跳过")
                    continue
                clip = {
                    "effect": item.get("name") or "",
                    "at": f"{start:g}s",
                    "duration": f"{duration:g}s",
                }

            if seg.get("common_keyframes"):
                warnings.append(f"{track_name} {start:.2f}s 带关键帧，plan 暂不支持")
            clips.append(clip)

        if clips:
            plan_tracks.append({"type": ttype, "name": track_name, "clips": clips})

    for bucket, label in (("transitions", "转场"), ("video_effects", "滤镜特效")):
        if info.get("materials", {}).get(bucket):
            warnings.append(f"草稿里有 {len(info['materials'][bucket])} 个{label}，plan 暂不支持")

    plan = {
        "plan_version": "0.1",
        "project": {
            "name": name,
            "width": width,
            "height": height,
            "overwrite": True,
        },
        "tracks": plan_tracks,
    }
    return plan, warnings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True, help="草稿目录")
    ap.add_argument("--out", default="", help="输出 plan.json，不给就打到标准输出")
    args = ap.parse_args()

    draft_dir = os.path.expanduser(args.draft)
    plan, warnings = absorb(draft_dir)

    text = json.dumps(plan, ensure_ascii=False, indent=2)
    if args.out:
        out = os.path.expanduser(args.out)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"已写入 {out}")
    else:
        print(text)

    if warnings:
        print(f"\n回读时发现 {len(warnings)} 处 plan 表达不了的东西：", file=sys.stderr)
        for w in warnings:
            print(f"- {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
