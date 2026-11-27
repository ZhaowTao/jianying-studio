#!/usr/bin/env python3
"""剪辑计划编译器：把 plan.json 校验并执行成剪映草稿。

这一层是本项目对齐官方 Agent 的接口。上游模型只管产出计划，
执行仍然走确定性的草稿写入，所以同一份计划重放结果一致。

用法：
    python scripts/plan_builder.py validate --plan plan.json
    python scripts/plan_builder.py build --plan plan.json --dry-run
    python scripts/plan_builder.py build --plan plan.json

计划格式见 docs/PLAN_SPEC.md
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PLAN_VERSION = "0.1"
TRACK_TYPES = {"video", "audio", "text", "effect"}
FULL_TIME = re.compile(r"^(\d+):(\d{1,2}):(\d{1,2}(?:\.\d+)?)$")
SHORT_TIME = re.compile(r"^(\d+(?:\.\d+)?)s$")


def parse_time(value):
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    m = FULL_TIME.match(s)
    if m:
        h, mi, se = m.groups()
        return int(h) * 3600 + int(mi) * 60 + float(se)
    m = SHORT_TIME.match(s)
    if m:
        return float(m.group(1))
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s)
    raise ValueError(f"无法解析时间：{value!r}")


def fmt_time(sec):
    if abs(sec - round(sec)) < 1e-6:
        return f"{int(round(sec))}s"
    return f"{round(sec, 3):g}s"


def validate(plan):
    errors, warnings = [], []
    if plan.get("plan_version") != PLAN_VERSION:
        errors.append(f"plan_version 应为 {PLAN_VERSION}，实际 {plan.get('plan_version')}")

    project = plan.get("project") or {}
    if not project.get("name"):
        errors.append("project.name 缺失")

    tracks = plan.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        errors.append("tracks 必须是非空数组")
        return errors, warnings

    for ti, track in enumerate(tracks):
        ttype = track.get("type")
        if ttype not in TRACK_TYPES:
            errors.append(f"tracks[{ti}].type 非法：{ttype}")
            continue
        clips = track.get("clips")
        if not isinstance(clips, list) or not clips:
            errors.append(f"tracks[{ti}].clips 必须是非空数组")
            continue

        spans = []
        for ci, clip in enumerate(clips):
            where = f"tracks[{ti}].clips[{ci}]"
            try:
                at = parse_time(clip.get("at", 0))
                dur = parse_time(clip.get("duration", 0))
                if dur <= 0:
                    errors.append(f"{where}.duration 必须大于 0")
                spans.append((at, at + dur, where))
            except ValueError as e:
                errors.append(f"{where}: {e}")
                continue

            if ttype in ("video", "audio"):
                src = clip.get("src")
                if not src:
                    errors.append(f"{where}.src 缺失")
                elif not os.path.exists(os.path.expanduser(src)):
                    errors.append(f"{where}.src 不存在：{src}")
            elif ttype == "text":
                if not str(clip.get("text", "")).strip():
                    errors.append(f"{where}.text 为空")
            elif ttype == "effect":
                if not str(clip.get("effect", "")).strip():
                    errors.append(f"{where}.effect 为空")

        spans.sort()
        for (s1, e1, w1), (s2, e2, w2) in zip(spans, spans[1:]):
            if s2 < e1 - 1e-6:
                warnings.append(f"同轨重叠：{w1} 与 {w2}，后面的片段会覆盖前面的画面")

    return errors, warnings


def resolve(plan):
    """把计划展开成绝对时间轴，不触碰剪映。"""
    out = {"project": plan["project"], "timeline": []}
    for track in plan["tracks"]:
        name = track.get("name") or f"{track['type'].title()}Track"
        for clip in track["clips"]:
            item = {
                "track": name,
                "type": track["type"],
                "at": fmt_time(parse_time(clip.get("at", 0))),
                "duration": fmt_time(parse_time(clip["duration"])),
            }
            if track["type"] in ("video", "audio"):
                item["src"] = os.path.expanduser(clip["src"])
                item["source_in"] = fmt_time(parse_time(clip.get("source_in", 0)))
            elif track["type"] == "text":
                item["text"] = clip["text"]
                if clip.get("anim_in"):
                    item["anim_in"] = clip["anim_in"]
            else:
                item["effect"] = clip["effect"]
            out["timeline"].append(item)
    return out


def stage_materials(draft_path):
    """把草稿里指向外部的素材拷进 materials/，让草稿自包含。

    pyJianYingDraft 对视频会拷进草稿，对音频只写原始绝对路径。
    音频一旦挪位置或改名，草稿打开就是哑的，所以这里统一补一遍。
    """
    import hashlib
    import shutil

    if not draft_path:
        return []
    info_path = os.path.join(draft_path, "draft_info.json")
    if not os.path.isfile(info_path):
        return []

    with open(info_path, encoding="utf-8") as f:
        data = json.load(f)

    draft_root = os.path.realpath(draft_path)
    materials_dir = os.path.join(draft_root, "materials")
    staged = []

    for bucket in ("audios", "videos"):
        for m in data.get("materials", {}).get(bucket, []):
            raw = m.get("path") or ""
            if not raw:
                continue
            src = os.path.realpath(os.path.expanduser(raw))
            if not os.path.isfile(src) or src.startswith(draft_root + os.sep):
                continue
            digest = hashlib.sha1()
            with open(src, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            name = f"{digest.hexdigest()}{os.path.splitext(src)[1]}"
            target = os.path.join(materials_dir, name)
            os.makedirs(materials_dir, exist_ok=True)
            if not os.path.exists(target):
                shutil.copy2(src, target)
            m["path"] = target
            m["name"] = name
            staged.append({"track": bucket, "from": src, "to": target})

    if staged:
        with open(info_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    return staged


def _prestage_sources(plan):
    """把位于任意剪映草稿目录内的素材先拷到临时区再构建。

    覆盖重建同名项目时，剪映草稿目录会先被清空，素材跟着消失。
    回读出来的 plan 正好指向旧草稿内，不先挪出来就会自吞，而且不报错。
    """
    import copy
    import hashlib
    import shutil

    plan2 = copy.deepcopy(plan)
    name = plan.get("project", {}).get("name", "draft")
    stage_dir = os.path.join(ROOT, "work", name, "_instage")
    moved, missing = [], []

    for track in plan2["tracks"]:
        for clip in track.get("clips", []):
            src = clip.get("src")
            if not src:
                continue
            ap = os.path.realpath(os.path.expanduser(src))
            if "com.lveditor.draft" not in ap:
                continue
            if not os.path.isfile(ap):
                missing.append(src)
                continue
            os.makedirs(stage_dir, exist_ok=True)
            digest = hashlib.sha1(ap.encode("utf-8")).hexdigest()[:16]
            target = os.path.join(stage_dir, f"{digest}{os.path.splitext(ap)[1]}")
            if not os.path.exists(target):
                shutil.copy2(ap, target)
            clip["src"] = target
            moved.append({"from": ap, "to": target})

    return plan2, moved, missing


def build(plan):
    from jy_wrapper import JyProject  # 延迟导入，dry-run 不需要重依赖

    plan, moved, missing = _prestage_sources(plan)

    project = plan["project"]
    jy = JyProject(
        project["name"],
        width=int(project.get("width", 1920)),
        height=int(project.get("height", 1080)),
        overwrite=bool(project.get("overwrite", True)),
    )

    for track in plan["tracks"]:
        ttype = track["type"]
        track_name = track.get("name") or f"{ttype.title()}Track"
        for clip in track["clips"]:
            at = fmt_time(parse_time(clip.get("at", 0)))
            dur = fmt_time(parse_time(clip["duration"]))

            if ttype == "video":
                jy.add_media_safe(
                    os.path.expanduser(clip["src"]), at, dur, track_name,
                    source_start=fmt_time(parse_time(clip.get("source_in", 0))),
                )
            elif ttype == "audio":
                # 走上游的 add_media_safe，它会把素材暂存进草稿目录，草稿自包含
                jy.add_media_safe(os.path.expanduser(clip["src"]), at, dur, track_name)
            elif ttype == "text":
                jy.add_text_simple(clip["text"], at, dur, track_name,
                                        anim_in=clip.get("anim_in"))
            elif ttype == "effect":
                jy.add_effect_simple(clip["effect"], at, dur, track_name)

    result = jy.save()

    # 素材自包含：把外部引用的音频补拷进草稿
    staged = stage_materials(result.get("draft_path"))
    if staged:
        map_dir = os.path.join(ROOT, "work", project["name"])
        os.makedirs(map_dir, exist_ok=True)
        map_path = os.path.join(map_dir, "materials_map.json")
        with open(map_path, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {
                        "素材": os.path.basename(s["from"]),
                        "原路径": s["from"],
                        "草稿内": os.path.basename(s["to"]),
                    }
                    for s in staged
                ],
                f, ensure_ascii=False, indent=2,
            )
        result["staged_materials"] = map_path

    export_hint = plan.get("export")
    if export_hint:
        hint_dir = os.path.join(ROOT, "work", project["name"])
        os.makedirs(hint_dir, exist_ok=True)
        hint_path = os.path.join(hint_dir, "export_hint.json")
        with open(hint_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "note": "macOS 不支持自动导出，请在剪映界面按下列参数导出",
                    "target_path": export_hint.get("path"),
                    "resolution": export_hint.get("resolution", "1080p"),
                    "fps": export_hint.get("fps", 30),
                    "format": export_hint.get("format", "mp4"),
                },
                f, ensure_ascii=False, indent=2,
            )
        result["export_hint"] = hint_path

    # 构建结果核对：素材没落进草稿就不许报成功
    draft_dir = result.get("draft_path") or ""
    materials_dir = os.path.join(draft_dir, "materials")
    expected = [c["src"] for t in plan["tracks"] for c in t["clips"] if c.get("src")]
    unfilled = [s for s in expected if not os.path.isfile(os.path.expanduser(s))]
    unfilled.extend(missing)
    landed = os.listdir(materials_dir) if os.path.isdir(materials_dir) else []
    if unfilled or (expected and not landed):
        result["status"] = "FAILED"
        result["errors"] = {
            "missing_sources": unfilled,
            "materials_in_draft": landed,
            "hint": "素材没进草稿，先确认路径存在；源在旧草稿目录里时请先回读再构建",
        }

    # 审片卡：人必须过一遍成片，这里先替他找出该看的地方
    try:
        from preflight import build_review  # 延迟导入，避免循环引用
        md, info = build_review(plan, draft_path=result.get("draft_path"))
        review_path = os.path.join(ROOT, "work", project["name"], "review.md")
        os.makedirs(os.path.dirname(review_path), exist_ok=True)
        with open(review_path, "w", encoding="utf-8") as f:
            f.write(md)
        result["review"] = review_path
        result["review_risks"] = len(info["risks"])
    except Exception as e:
        result["review_error"] = f"{type(e).__name__}: {e}"

    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["validate", "build"])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(os.path.expanduser(args.plan), encoding="utf-8") as f:
        plan = json.load(f)

    errors, warnings = validate(plan)
    for w in warnings:
        print(f"[warn] {w}", file=sys.stderr)

    if errors:
        print(json.dumps({"status": "invalid", "errors": errors}, ensure_ascii=False, indent=2))
        return 1

    if args.action == "validate":
        print(json.dumps({"status": "valid", "warnings": warnings}, ensure_ascii=False, indent=2))
        return 0

    if args.dry_run:
        print(json.dumps({"status": "resolved", **resolve(plan)}, ensure_ascii=False, indent=2))
        return 0

    result = build(plan)
    print(json.dumps({"status": "built", **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
