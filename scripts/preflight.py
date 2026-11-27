#!/usr/bin/env python3
"""审片卡：把剪辑计划翻译成一张人工核对清单。

人必须过一遍成片，这一步删不掉。既然如此，工具该做的是把核对成本压到最低，
而不是假装可以无人化。本模块输出中文审片卡，供打开剪映前逐项对照。

用法：
    python scripts/preflight.py --plan examples/plan_demo.json
    python scripts/preflight.py --plan examples/plan_demo.json --draft <草稿目录>
    python scripts/preflight.py --plan examples/plan_v2.json --out work/review.md
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from plan_builder import fmt_time, parse_time, validate  # noqa: E402

DURATION_CACHE = {}


def tc(sec):
    """秒转时间码，形如 01:23.400。"""
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:06.3f}"


def probe_duration(path):
    """用 ffprobe 取素材时长，失败返回 None。"""
    if path in DURATION_CACHE:
        return DURATION_CACHE[path]
    dur = None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, timeout=20,
        )
        if out.returncode == 0 and out.stdout.strip():
            dur = float(out.stdout.strip())
    except Exception:
        dur = None
    DURATION_CACHE[path] = dur
    return dur


def flatten(plan):
    """把计划展开成按轨道分组的片段列表。"""
    rows = []
    for track in plan.get("tracks", []):
        ttype = track.get("type")
        tname = track.get("name") or f"{ttype.title()}Track"
        for idx, clip in enumerate(track.get("clips", [])):
            at = parse_time(clip.get("at", 0))
            dur = parse_time(clip.get("duration", 0))
            rows.append({
                "track": tname,
                "type": ttype,
                "index": idx,
                "start": at,
                "end": at + dur,
                "duration": dur,
                "src": clip.get("src"),
                "source_in": parse_time(clip.get("source_in", 0)) if clip.get("src") else 0,
                "text": clip.get("text"),
                "effect": clip.get("effect"),
                "anim_in": clip.get("anim_in"),
            })
    return rows


def build_review(plan, draft_path=None):
    errors, warnings = validate(plan)
    rows = flatten(plan)
    project = plan.get("project", {})
    name = project.get("name", "未命名")

    by_track = {}
    for r in rows:
        by_track.setdefault(r["track"], []).append(r)

    risks = list(errors)
    verified = []

    if not errors:
        verified.append("计划结构、字段与时间写法全部通过校验")

    # 轨道层面的检查
    video_tracks = [t for t in by_track.values() if t and t[0]["type"] == "video"]
    if not video_tracks:
        risks.append("没有视频轨，打开剪映会是空时间线")
    main_end = max((r["end"] for r in rows if r["type"] == "video"), default=0)

    for tname, items in by_track.items():
        items_sorted = sorted(items, key=lambda x: x["start"])
        for a, b in zip(items_sorted, items_sorted[1:]):
            if b["start"] < a["end"] - 1e-6:
                risks.append(
                    f"同轨重叠：{tname} 第 {a['index'] + 1} 段与第 {b['index'] + 1} 段，"
                    f"后者会覆盖前者"
                )
        if items[0]["type"] in ("audio", "text") and main_end:
            last_end = max(i["end"] for i in items)
            if last_end > main_end + 0.05:
                risks.append(
                    f"{tname} 超出主视频轨 {tc(last_end - main_end)}，"
                    f"结尾那段会落在画面之外"
                )

    # 素材时长是否够用
    for r in rows:
        if r["type"] not in ("video", "audio") or not r["src"]:
            continue
        path = os.path.expanduser(r["src"])
        if not os.path.exists(path):
            continue
        media_dur = probe_duration(path)
        if media_dur is None:
            continue
        if r["source_in"] + r["duration"] > media_dur + 0.05:
            risks.append(
                f"{os.path.basename(path)} 素材只有 {media_dur:.2f}s，"
                f"但需要 {r['source_in'] + r['duration']:.2f}s，尾部会定格或黑帧"
            )

    # 字幕可读性
    for r in rows:
        if r["type"] != "text":
            continue
        text = str(r["text"] or "")
        if len(text) > 22:
            risks.append(f"字幕 {tc(r['start'])} 共 {len(text)} 字，一行放不下，建议拆分")
        if r["duration"] < 0.6:
            risks.append(f"字幕 {tc(r['start'])} 只停留 {r['duration']:.2f}s，人眼来不及读")

    # 素材落盘检查
    if draft_path and os.path.isdir(draft_path):
        mat_dir = os.path.join(draft_path, "materials")
        need = len({os.path.basename(os.path.expanduser(r["src"]))
                    for r in rows if r["src"]})
        have = 0
        if os.path.isdir(mat_dir):
            have = sum(1 for f in os.listdir(mat_dir) if os.path.isfile(os.path.join(mat_dir, f)))
        if need and have < need:
            risks.append(
                f"草稿内素材 {have} 个，计划引用 {need} 个，可能有素材没被拷进草稿目录"
            )
        else:
            verified.append(f"草稿内已落盘素材 {have} 个，覆盖计划引用的 {need} 个")
        verified.append(f"草稿目录存在：{draft_path}")

    # 生成 markdown
    total = max((r["end"] for r in rows), default=0)
    lines = []
    lines.append(f"# 审片卡 {name}")
    lines.append("")
    lines.append(f"生成时间 {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append(f"- 画布 {project.get('width', 1920)}x{project.get('height', 1080)}")
    lines.append(f"- 总时长 {tc(total)}，共 {len(by_track)} 条轨道、{len(rows)} 个片段")
    if draft_path:
        lines.append(f"- 草稿位置 {draft_path}")
    lines.append("")

    lines.append("## 时间轴")
    lines.append("")
    lines.append("| 轨道 | 类型 | 序号 | 起 | 止 | 时长 | 内容 |")
    lines.append("|---|---|---|---|---|---|---|")
    for tname, items in by_track.items():
        for r in sorted(items, key=lambda x: x["start"]):
            if r["type"] == "text":
                content = str(r["text"])[:24]
                if r.get("anim_in"):
                    content += f"（花字：{r['anim_in']}）"
            elif r["type"] == "effect":
                content = r["effect"]
            else:
                content = os.path.basename(os.path.expanduser(r["src"]))
                if r["source_in"] > 0:
                    content += f" 入点 {tc(r['source_in'])}"
            lines.append(
                f"| {tname} | {r['type']} | {r['index'] + 1} | {tc(r['start'])} | "
                f"{tc(r['end'])} | {r['duration']:.2f}s | {content} |"
            )
    lines.append("")

    text_rows = [r for r in rows if r["type"] == "text"]
    if text_rows:
        lines.append("## 字幕全文")
        lines.append("")
        lines.append("| 序号 | 起 | 时长 | 字数 | 文本 |")
        lines.append("|---|---|---|---|---|")
        for n, r in enumerate(sorted(text_rows, key=lambda x: x["start"]), 1):
            lines.append(
                f"| {n} | {tc(r['start'])} | {r['duration']:.2f}s | "
                f"{len(str(r['text'] or ''))} | {r['text']} |"
            )
        lines.append("")

    lines.append("## 机器已验")
    lines.append("")
    if verified:
        for v in verified:
            lines.append(f"- {v}")
    else:
        lines.append("- 无可确认项")
    lines.append("")

    lines.append("## 需要你确认")
    lines.append("")
    if risks:
        for risk in risks:
            lines.append(f"- {risk}")
    else:
        lines.append("- 未发现结构性问题，仍需人工看一遍画面与声音")
    lines.append("")

    lines.append("## 人工核对清单")
    lines.append("")
    for item in [
        "视频轨首尾没有黑帧或冻帧",
        "每条字幕与配音或口播的实际发音对得上",
        "花字没有压住人脸或关键画面",
        "字幕单行不超两行，字号在手机竖屏也能读",
        "音轨结尾没有被截断，也没有突然静音",
        "转场与特效不抢节奏，重点句前有留白",
        "整体时长与发布平台要求一致",
    ]:
        lines.append(f"- [ ] {item}")
    lines.append("")

    md = "\n".join(lines)
    info = {
        "project": name,
        "total_seconds": round(total, 3),
        "tracks": len(by_track),
        "clips": len(rows),
        "errors": errors,
        "risks": risks,
        "verified": verified,
    }
    return md, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--draft", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    with open(os.path.expanduser(args.plan), encoding="utf-8") as f:
        plan = json.load(f)

    md, info = build_review(plan, draft_path=args.draft or None)

    if args.out:
        path = os.path.expanduser(args.out)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(md)
        print(json.dumps({"status": "ok", "review": path, **info}, ensure_ascii=False, indent=2))
    else:
        print(md)
        print(json.dumps(info, ensure_ascii=False, indent=2), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
